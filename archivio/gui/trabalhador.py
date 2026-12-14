"""Roda o Telethon numa thread própria (com seu loop asyncio) para a janela nunca travar.

A janela manda comandos com `pedir(...)` e lê `eventos` (uma queue.Queue) com after().
Comandos: ("conectar",) ("analisar", link, extras) ("baixar", escolhidos, destino, paralelo) ("pausar",)
          ("reconectar",) ("sair_da_conta",) ("encerrar",)
Eventos:  ("precisa_login", "telefone"|"codigo"|"senha") ("conectado", nome) ("lendo", n)
          ("analise", Analise, [Curso]) ("baixando",) ("progresso", Progresso) ("arquivo", Alvo, erro|None)
          ("fim", falhas, faltando, avisos) ("pausado",) ("desconectado",) ("erro", chave_i18n, valores)
"""
import asyncio
import errno
import queue
import threading
from pathlib import Path

from telethon import TelegramClient
from telethon.errors import (ApiIdInvalidError, ChannelInvalidError, ChannelPrivateError, FloodWaitError, PasswordHashInvalidError, PhoneCodeExpiredError,
                             PhoneCodeInvalidError, PhoneNumberInvalidError, SessionPasswordNeededError)

from .. import config, nucleo


class _Cancelado(Exception):
    """A pessoa fechou a janela de login."""


def erro_para_chave(e: BaseException) -> tuple[str, dict]:
    if isinstance(e, nucleo.ErroArchivio):
        return f"erro.{e.codigo}", {}
    if isinstance(e, FloodWaitError):
        return "erro.espere", {"segundos": e.seconds}
    simples = [(PhoneCodeInvalidError, "erro.codigo_invalido"), (PhoneCodeExpiredError, "erro.codigo_expirado"),
               (PhoneNumberInvalidError, "erro.telefone_invalido"), (PasswordHashInvalidError, "erro.senha_invalida"),
               (ApiIdInvalidError, "erro.chave_invalida"),
               (ChannelPrivateError, "erro.sem_acesso"), (ChannelInvalidError, "erro.sem_acesso"), (PermissionError, "erro.sem_permissao"),
               (OSError, "erro.sem_internet")]  # ConnectionError é OSError
    if isinstance(e, OSError) and e.errno == errno.ENOSPC:
        return "erro.disco_cheio", {}
    for tipo, chave in simples:
        if isinstance(e, tipo):
            return chave, {}
    return "erro.desconhecido", {"detalhe": f"{type(e).__name__}: {e}"}


def _cliente_padrao():
    c = config.carregar()
    if not (c.api_id and c.api_hash):
        raise nucleo.ErroArchivio("sem_credenciais")
    config.garantir_pasta()
    return TelegramClient(str(config.caminho_sessao()), c.api_id, c.api_hash)


class Trabalhador(threading.Thread):
    def __init__(self, fabrica_cliente=None, analisar=None, baixar=None):
        super().__init__(daemon=True, name="telegram")
        self.eventos: queue.Queue = queue.Queue()
        self._respostas: queue.Queue = queue.Queue()
        self._fabrica = fabrica_cliente or _cliente_padrao
        self._analisar = analisar or nucleo.analisar
        self._baixar = baixar or nucleo.baixar
        self._pronto = threading.Event()
        self._loop = None
        self._cliente = None
        self._trava = asyncio.Lock()  # um cliente só: duas conexões na mesma sessão podem derrubar o login
        self._analise = None
        self._download = None

    # --- lado da janela ---
    def pedir(self, comando: tuple) -> None:
        self._pronto.wait()
        if comando[0] == "pausar":
            self._loop.call_soon_threadsafe(self._pausar)
        else:
            asyncio.run_coroutine_threadsafe(self._tratar(comando), self._loop)

    def responder_login(self, valor: str | None) -> None:
        """None = a pessoa cancelou o login."""
        self._respostas.put(valor)

    # --- lado da thread ---
    def run(self):
        self._loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self._loop)
        self._pronto.set()
        self._loop.run_forever()
        self._loop.close()

    def _emitir(self, *evento):
        self.eventos.put(evento)

    async def _perguntar(self, etapa):
        self._emitir("precisa_login", etapa)
        valor = await asyncio.to_thread(self._respostas.get)
        if valor is None:
            raise _Cancelado
        return valor.strip()

    async def _conectado(self):
        async with self._trava:
            if self._cliente is None:
                cliente = self._fabrica()
                await cliente.connect()
                self._cliente = cliente
            if not await self._cliente.is_user_authorized():
                await self._entrar(self._cliente)
        eu = await self._cliente.get_me()
        nome = " ".join(p for p in (eu.first_name, eu.last_name) if p) or eu.username or ""
        self._emitir("conectado", nome)
        return self._cliente

    async def _entrar(self, cliente):
        while True:  # telefone
            telefone = await self._perguntar("telefone")
            try:
                await cliente.send_code_request(telefone)
                break
            except (PhoneNumberInvalidError, FloodWaitError) as e:
                self._emitir("erro", *erro_para_chave(e))
        while True:  # código
            codigo = await self._perguntar("codigo")
            try:
                await cliente.sign_in(telefone, codigo)
                return
            except SessionPasswordNeededError:
                break
            except (PhoneCodeInvalidError, FloodWaitError) as e:
                self._emitir("erro", *erro_para_chave(e))
            except PhoneCodeExpiredError as e:  # manda outro código e continua no login
                self._emitir("erro", *erro_para_chave(e))
                await cliente.send_code_request(telefone)
        while True:  # senha de duas etapas
            senha = await self._perguntar("senha")
            try:
                await cliente.sign_in(password=senha)
                return
            except (PasswordHashInvalidError, FloodWaitError) as e:
                self._emitir("erro", *erro_para_chave(e))

    async def _tratar(self, comando):
        tipo = comando[0]
        try:
            if tipo == "conectar":
                await self._conectado()
            elif tipo == "analisar":
                _, link, extras = comando
                cliente = await self._conectado()
                self._analise = await self._analisar(cliente, link, extras, ao_ler=lambda n: self._emitir("lendo", n))
                self._emitir("analise", self._analise, nucleo.cursos(self._analise.alvos))
            elif tipo == "baixar":
                _, escolhidos, destino, paralelo = comando
                self._download = asyncio.current_task()
                self._emitir("baixando")
                a = self._analise
                falhas = await self._baixar(await self._conectado(), a, nucleo.filtrar(a.alvos, escolhidos),
                                            Path(destino) / a.nome_chat, paralelo,
                                            lambda p: self._emitir("progresso", p),
                                            lambda alvo, erro: self._emitir("arquivo", alvo, erro))
                self._emitir("fim", falhas, a.faltando, a.avisos)
            elif tipo == "reconectar":  # a chave de API mudou: o próximo pedido cria o cliente com ela
                if self._cliente is not None:
                    await self._cliente.disconnect()
                    self._cliente = None
            elif tipo == "sair_da_conta":
                await self._sair_da_conta()
                self._emitir("desconectado")
            elif tipo == "encerrar":
                self._pausar()
                if self._cliente is not None:
                    await self._cliente.disconnect()
                self._loop.stop()
        except asyncio.CancelledError:
            self._emitir("pausado")
        except _Cancelado:
            self._emitir("desconectado")
        except Exception as e:  # tudo vira mensagem traduzida para a janela, nunca traceback
            self._emitir("erro", *erro_para_chave(e))
        finally:
            if tipo == "baixar":
                self._download = None

    async def _sair_da_conta(self):
        async with self._trava:
            try:
                if self._cliente is None:  # ex.: depois de trocar a chave; a sessão continua no disco
                    self._cliente = self._fabrica()
                    await self._cliente.connect()
                await self._cliente.log_out()
            except Exception:  # sem internet ou sem chave: ao menos apaga o login deste computador
                if self._cliente is not None:
                    await self._cliente.disconnect()
                config.caminho_sessao().unlink(missing_ok=True)
            finally:
                self._cliente = None

    def _pausar(self):
        if self._download is not None:
            self._download.cancel()
