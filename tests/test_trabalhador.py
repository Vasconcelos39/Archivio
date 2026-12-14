import asyncio
import json
import queue
from pathlib import Path
from types import SimpleNamespace

import pytest
from telethon.errors import (FloodWaitError, PasswordHashInvalidError, PhoneCodeExpiredError, PhoneCodeInvalidError,
                             PhoneNumberInvalidError, SessionPasswordNeededError)

from archivio import i18n
from archivio.gui.trabalhador import Trabalhador, erro_para_chave
from archivio.nucleo import Analise, ErroArchivio

PT = json.loads((Path(i18n.__file__).parent / "locales" / "pt.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("erro, chave", [
    (PhoneCodeInvalidError(request=None), "erro.codigo_invalido"),
    (PhoneCodeExpiredError(request=None), "erro.codigo_expirado"),
    (PhoneNumberInvalidError(request=None), "erro.telefone_invalido"),
    (PasswordHashInvalidError(request=None), "erro.senha_invalida"),
    (ErroArchivio("sem_indice"), "erro.sem_indice"),
    (ConnectionError("x"), "erro.sem_internet"),
    (RuntimeError("boom"), "erro.desconhecido"),
])
def test_erro_para_chave(erro, chave):
    obtida, valores = erro_para_chave(erro)
    assert obtida == chave and chave in PT
    PT[chave].format(**valores)  # todos os campos do texto foram preenchidos


def test_flood_wait_informa_os_segundos():
    assert erro_para_chave(FloodWaitError(request=None, capture=30)) == ("erro.espere", {"segundos": 30})


class Cliente:
    def __init__(self, autorizado=True, pede_senha=False):
        self.autorizado, self.pede_senha, self.entrou = autorizado, pede_senha, []

    async def connect(self): pass
    async def disconnect(self): pass
    async def is_user_authorized(self): return self.autorizado
    async def get_me(self): return SimpleNamespace(first_name="Pedro", last_name=None, username=None)
    async def send_code_request(self, telefone): self.entrou.append(("telefone", telefone))

    async def sign_in(self, telefone=None, codigo=None, password=None):
        if password is not None:
            self.entrou.append(("senha", password))
            return
        if codigo == "00000":
            raise PhoneCodeInvalidError(request=None)
        self.entrou.append(("codigo", codigo))
        if self.pede_senha:
            raise SessionPasswordNeededError(request=None)


def proximo(t, tipo, tempo=5):
    while True:
        ev = t.eventos.get(timeout=tempo)
        if ev[0] == tipo:
            return ev


def iniciar(cliente, analisar=None, baixar=None):
    t = Trabalhador(fabrica_cliente=lambda: cliente, analisar=analisar, baixar=baixar)
    t.start()
    return t


def test_login_com_codigo_errado_e_senha():
    cliente = Cliente(autorizado=False, pede_senha=True)
    t = iniciar(cliente)
    t.pedir(("conectar",))
    assert proximo(t, "precisa_login") == ("precisa_login", "telefone")
    t.responder_login("+5511999999999")
    assert proximo(t, "precisa_login") == ("precisa_login", "codigo")
    t.responder_login("00000")
    assert proximo(t, "erro")[1] == "erro.codigo_invalido"
    assert proximo(t, "precisa_login") == ("precisa_login", "codigo")
    t.responder_login("12345")
    assert proximo(t, "precisa_login") == ("precisa_login", "senha")
    t.responder_login("segredo")
    assert proximo(t, "conectado") == ("conectado", "Pedro")
    assert cliente.entrou == [("telefone", "+5511999999999"), ("codigo", "12345"), ("senha", "segredo")]
    t.pedir(("encerrar",))
    t.join(5)
    assert not t.is_alive()


def test_analisar_devolve_analise_e_cursos():
    async def analisar(client, link, extras, ao_ler=None):
        assert link == "https://t.me/c/1/2" and extras is False
        return Analise("Chat", [], [], [], {})

    t = iniciar(Cliente(), analisar=analisar)
    t.pedir(("analisar", "https://t.me/c/1/2", False))
    ev = proximo(t, "analise")
    assert ev[1].nome_chat == "Chat" and ev[2] == []
    t.pedir(("encerrar",))


def test_erro_na_analise_vira_evento_traduzivel():
    async def analisar(client, link, extras, ao_ler=None):
        raise ErroArchivio("sem_acesso")

    t = iniciar(Cliente(), analisar=analisar)
    t.pedir(("analisar", "x", False))
    assert proximo(t, "erro")[1] == "erro.sem_acesso"
    t.pedir(("encerrar",))


def test_pausar_cancela_o_download():

    async def analisar(client, link, extras, ao_ler=None):
        return Analise("Chat", [], [], [], {})

    estado = {}

    async def baixar(client, analise, alvos, raiz, paralelo, ao_progresso, ao_arquivo):
        try:
            await asyncio.sleep(60)
        except asyncio.CancelledError:
            estado["cancelado"] = True
            raise

    t = iniciar(Cliente(), analisar=analisar, baixar=baixar)
    t.pedir(("analisar", "x", False))
    proximo(t, "analise")
    t.pedir(("baixar", set(), "dest", 3))
    proximo(t, "baixando")
    t.pedir(("pausar",))
    proximo(t, "pausado")
    assert estado == {"cancelado": True}
    t.pedir(("encerrar",))


def test_reconectar_cria_cliente_novo_com_a_chave_nova():
    criados = []

    def fabrica():
        criados.append(Cliente())
        return criados[-1]

    t = Trabalhador(fabrica_cliente=fabrica)
    t.start()
    t.pedir(("conectar",))
    proximo(t, "conectado")
    t.pedir(("reconectar",))  # só larga o cliente velho; o login fica para quando precisar
    t.pedir(("conectar",))
    proximo(t, "conectado")
    assert len(criados) == 2
    t.pedir(("encerrar",))


def test_dois_pedidos_juntos_abrem_um_cliente_so():
    criados = []

    class Lento(Cliente):
        async def connect(self):
            await asyncio.sleep(0.3)

    def fabrica():
        criados.append(Lento())
        return criados[-1]

    t = Trabalhador(fabrica_cliente=fabrica)
    t.start()
    t.pedir(("conectar",))
    t.pedir(("conectar",))
    proximo(t, "conectado")
    proximo(t, "conectado")
    assert len(criados) == 1  # duas conexões na mesma sessão podem derrubar o login
    t.pedir(("encerrar",))


def test_sair_da_conta_sem_cliente_ainda_sai():
    saiu = []

    class ComSaida(Cliente):
        async def log_out(self):
            saiu.append(True)

    t = Trabalhador(fabrica_cliente=ComSaida)
    t.start()
    t.pedir(("sair_da_conta",))  # ex.: logo depois de trocar a chave, sem cliente aberto
    proximo(t, "desconectado")
    assert saiu == [True]
    t.pedir(("encerrar",))


@pytest.mark.parametrize("erro, chave", [
    (PermissionError("x"), "erro.sem_permissao"),
    (OSError(28, "No space left on device"), "erro.disco_cheio"),
])
def test_erros_de_disco_tem_mensagem_propria(erro, chave):
    assert erro_para_chave(erro)[0] == chave and chave in PT


def test_canal_sem_acesso_vira_mensagem_de_acesso():
    from telethon.errors import ChannelInvalidError, ChannelPrivateError
    assert erro_para_chave(ChannelPrivateError(request=None))[0] == "erro.sem_acesso"
    assert erro_para_chave(ChannelInvalidError(request=None))[0] == "erro.sem_acesso"


def test_codigo_expirado_manda_um_codigo_novo():
    class Expira(Cliente):
        async def sign_in(self, telefone=None, codigo=None, password=None):
            if codigo == "11111":
                raise PhoneCodeExpiredError(request=None)
            self.entrou.append(("codigo", codigo))

    cliente = Expira(autorizado=False)
    t = iniciar(cliente)
    t.pedir(("conectar",))
    proximo(t, "precisa_login")
    t.responder_login("+5511999999999")
    proximo(t, "precisa_login")
    t.responder_login("11111")
    assert proximo(t, "erro")[1] == "erro.codigo_expirado"
    assert proximo(t, "precisa_login") == ("precisa_login", "codigo")  # continua no login, com código novo
    t.responder_login("22222")
    proximo(t, "conectado")
    assert [e for e in cliente.entrou if e[0] == "telefone"] == [("telefone", "+5511999999999")] * 2
    t.pedir(("encerrar",))
