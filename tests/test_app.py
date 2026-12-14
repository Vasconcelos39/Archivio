"""Testes de fumaça da janela: monta, reage aos eventos do trabalhador e troca de idioma sem erro."""
import os
import queue
from pathlib import PurePath

import pytest

from archivio import config
from archivio.indice import Alvo
from archivio.nucleo import Analise, Progresso, cursos

ctk = pytest.importorskip("customtkinter")


class TrabalhadorFalso:
    def __init__(self):
        self.eventos = queue.Queue()
        self.pedidos = []

    def start(self): pass
    def is_alive(self): return False
    def join(self, t=None): pass
    def pedir(self, c): self.pedidos.append(c)
    def responder_login(self, v): self.pedidos.append(("login", v))


ALVOS = [Alvo(1, PurePath("01 - A/01 - x.mp4"), 2**30), Alvo(2, PurePath("02 - B/01 - y.mp4"), 2**29)]


@pytest.fixture(scope="module")
def _janela(tmp_path_factory):
    # uma janela só para o módulo: no Windows, criar e destruir vários Tk seguidos falha às vezes ("tk.tcl")
    pasta = tmp_path_factory.mktemp("cfg")
    antigos = {k: os.environ.get(k) for k in ("APPDATA", "XDG_CONFIG_HOME")}
    os.environ["APPDATA"] = os.environ["XDG_CONFIG_HOME"] = str(pasta)
    from archivio.gui.app import App
    try:
        a = App(config=config.Config(api_id=1, api_hash="a" * 32, idioma="pt", destino=str(pasta)),
                trabalhador=TrabalhadorFalso(), abrir_tutorial=False, buscar_versao=False)
    except Exception as e:  # sem display (CI Linux sem X)
        if "display" in str(e).lower():
            pytest.skip("sem display")
        raise
    a.withdraw()
    yield a
    a.destroy()
    for k, v in antigos.items():
        if v is None:
            os.environ.pop(k, None)
        else:
            os.environ[k] = v


@pytest.fixture
def app(_janela):
    a = _janela
    a.trabalhador.pedidos.clear()
    a.analise, a.cursos, a.marcados, a.modo, a.progresso = None, [], {}, "baixar", None
    a.config_app.versao_disponivel = a.config_app.versao_ignorada = ""
    a.aplicar_preferencias(idioma="pt", tema="sistema")
    return a


def entregar(app, *evento):
    app.trabalhador.eventos.put(evento)
    app.ler_eventos(reagendar=False)


def test_ver_curso_pede_analise(app):
    app.campo_link.insert(0, "https://t.me/c/1/2")
    app.ver_curso()
    assert ("analisar", "https://t.me/c/1/2", False) in app.trabalhador.pedidos


def test_analise_preenche_lista_e_libera_baixar(app):
    assert app.botao_principal.cget("state") == "disabled"
    entregar(app, "analise", Analise("Chat", ALVOS, [], [], {}), cursos(ALVOS))
    assert len(app.linhas) == 2
    assert app.botao_principal.cget("state") == "normal"


def test_desmarcar_tudo_bloqueia_baixar(app):
    entregar(app, "analise", Analise("Chat", ALVOS, [], [], {}), cursos(ALVOS))
    app.marcar_todos(False)
    assert app.botao_principal.cget("state") == "disabled"


def test_baixar_manda_so_os_marcados_e_vira_pausar(app):
    entregar(app, "analise", Analise("Chat", ALVOS, [], [], {}), cursos(ALVOS))
    app.linhas[1].var.set(False)
    app.acao_principal()
    pedido = app.trabalhador.pedidos[-1]
    assert pedido[0] == "baixar" and pedido[1] == {"01 - A"}
    entregar(app, "baixando")
    assert app.botao_principal.cget("text") == "Pausar"
    entregar(app, "progresso", Progresso(0, 1, 2**29, 2**30, 2**20, None))
    assert 0.4 < app.barra.get() < 0.6
    entregar(app, "pausado")
    assert app.botao_principal.cget("text") == "Continuar"


def test_trocar_idioma_recria_textos(app):
    entregar(app, "analise", Analise("Chat", ALVOS, [], [], {}), cursos(ALVOS))
    app.aplicar_preferencias(idioma="en", tema="claro")
    assert app.botao_principal.cget("text") == "Download"
    assert len(app.linhas) == 2  # a lista sobrevive à troca


def test_erro_vira_mensagem(app, monkeypatch):
    mostrados = []
    monkeypatch.setattr("archivio.gui.dialogos.erro", lambda janela, texto: mostrados.append(texto))
    entregar(app, "erro", "erro.sem_indice", {})
    assert mostrados and "índice" in mostrados[0]


# --- tutorial ---

def test_tutorial_passo1_recusa_chave_invalida_e_salva_a_valida(app):
    from archivio.gui.tutorial import Tutorial
    tut = Tutorial(app, app.config_app, passo=1, modal=False)
    tut.campo_id.insert(0, "abc")
    tut.proximo()
    assert tut.passo == 1 and tut.rotulo_erro.cget("text")
    tut.campo_id.delete(0, "end"); tut.campo_id.insert(0, "7654321")
    tut.campo_hash.delete(0, "end"); tut.campo_hash.insert(0, "f" * 32)
    tut.proximo()
    assert tut.passo == 2
    assert (app.config_app.api_id, app.config_app.api_hash) == (7654321, "f" * 32)
    assert ("reconectar",) in app.trabalhador.pedidos
    tut.campo_link.delete(0, "end"); tut.campo_link.insert(0, "https://t.me/c/9/9")
    tut.proximo()
    assert tut.passo == 3 and app.campo_link.get() == "https://t.me/c/9/9"
    tut.proximo()
    assert not tut.winfo_exists()


def test_resumo_mostra_o_motivo_da_falha(app, monkeypatch):
    from pathlib import Path
    from types import SimpleNamespace
    vistos = []
    monkeypatch.setattr("archivio.gui.dialogos.resumo", lambda *a, **k: vistos.append(k.get("motivo")))
    entregar(app, "arquivo", SimpleNamespace(caminho=Path("01 - A/x.mp4")), PermissionError("negado"))
    entregar(app, "fim", 1, [], [])
    assert vistos and "permissão" in vistos[0]


def test_trocar_chave_ou_sair_durante_download_nao_derruba(app, monkeypatch):
    avisos = []
    monkeypatch.setattr("archivio.gui.dialogos.erro", lambda janela, texto: avisos.append(texto))
    monkeypatch.setattr("archivio.gui.dialogos.confirmar", lambda janela, texto: True)
    abertos = []
    monkeypatch.setattr(app, "abrir_tutorial", lambda passo=1: abertos.append(passo))
    app.modo = "pausar"
    app.sair_da_conta()
    app.trocar_chave()
    assert ("sair_da_conta",) not in app.trabalhador.pedidos and abertos == []
    assert len(avisos) == 2
    app.modo = "baixar"
    app.trocar_chave()
    assert abertos == [1]


def test_destino_vazio_usa_downloads(app):
    from pathlib import Path
    entregar(app, "analise", Analise("Chat", ALVOS, [], [], {}), cursos(ALVOS))
    app.campo_destino.delete(0, "end")
    app.acao_principal()
    assert app.trabalhador.pedidos[-1][2] == str(Path.home() / "Downloads")


def test_abrir_pasta_que_nao_existe_abre_o_destino(app, monkeypatch, tmp_path):
    abertas = []
    monkeypatch.setattr(app, "_abrir_no_sistema", abertas.append)
    entregar(app, "analise", Analise("Chat", ALVOS, [], [], {}), cursos(ALVOS))
    app.campo_destino.delete(0, "end"); app.campo_destino.insert(0, str(tmp_path))
    app.abrir_pasta()  # tmp_path/Chat não existe (tudo falhou)
    assert abertas == [tmp_path]


def test_animacao_segue_o_relogio(app):
    from archivio.gui.tutorial import _Animacao, arquivo_animacao
    agora = [0.0]
    anim = _Animacao(app, arquivo_animacao(1, "pt", "Light"), "#FFFFFF", 1.0, relogio=lambda: agora[0])
    assert anim.quadro == 0 and anim.duracao_ms > 0  # a duração vem do arquivo, não de um chute
    agora[0] = 1.0  # a janela travou 1 s: pula direto para o quadro de 1 s, sem "câmera lenta"
    anim._tocar()
    assert anim.instante_ms <= 1000 < anim.instante_ms + anim.duracao_ms
    anim.destroy()


def test_tutorial_passo1_my_telegram_org_e_link(app, monkeypatch):
    from archivio.gui.tutorial import Tutorial
    abertos = []
    monkeypatch.setattr("webbrowser.open", abertos.append)
    tut = Tutorial(app, app.config_app, passo=1, modal=False)
    assert tut.texto.get("link.first", "link.last") == "my.telegram.org"
    tut.abrir_site()
    assert abertos == ["https://my.telegram.org"]
    tut.destroy()


def test_versao_nova_mostra_faixa_e_x_esconde(app):
    entregar(app, "versao", "9.9.0")
    assert app.config_app.ultima_busca > 0
    assert "9.9.0" in app.rotulo_faixa.cget("text")
    app.ignorar_versao()
    assert app.config_app.versao_ignorada == "9.9.0" and app.faixa is None
    app.montar()  # redesenhar (trocar tema) não traz o aviso de volta
    assert app.faixa is None


def test_sem_versao_nova_nao_tem_faixa(app):
    entregar(app, "versao", None)
    assert app.faixa is None


def test_guia_de_atualizacao(app, monkeypatch):
    from archivio import atualizacao
    from archivio.gui.tutorial import GuiaAtualizacao
    abertos = []
    monkeypatch.setattr("webbrowser.open", abertos.append)
    guia = GuiaAtualizacao(app, app.config_app, "9.9.0", modal=False)
    guia.abrir_pagina()
    assert abertos == [atualizacao.PAGINA]
    guia.proximo(); guia.proximo()
    assert guia.passo == 3
    guia.proximo()
    assert not guia.winfo_exists()
