"""O que a linha de comando e a janela compartilham: analisar o curso e baixar."""
import asyncio
import os
import shutil
import tempfile
import time
from collections import deque
from dataclasses import dataclass
from itertools import groupby
from pathlib import Path
from typing import Callable

from telethon import utils
from telethon.tl.types import MessageMediaWebPage

from .indice import Alvo, Msg, eh_linha_de_indice, limpar_nome, montar_plano, parse_indice, parse_link


class ErroArchivio(Exception):
    """Erro que o usuário entende; `codigo` vira texto traduzido (link_invalido, sem_indice, sem_acesso, sem_credenciais)."""

    def __init__(self, codigo: str):
        super().__init__(codigo)
        self.codigo = codigo


@dataclass
class Curso:
    nome: str
    aulas: int
    tamanho: int


@dataclass
class Analise:
    nome_chat: str
    alvos: list
    faltando: list
    avisos: list
    originais: dict


@dataclass
class Progresso:
    feitos: int
    total: int
    bytes: int
    bytes_total: int
    velocidade: float  # bytes/s, média dos últimos 5 s
    atual: str | None = None


def precisa_baixar(final: Path, tamanho: int) -> bool:
    return not (final.exists() and final.stat().st_size == tamanho)


def caminho_longo(p: Path) -> Path:
    """No Windows, o prefixo \\\\?\\ libera caminhos acima de 260 caracteres; pasta de rede (\\\\servidor\\...) usa \\\\?\\UNC\\."""
    if os.name != "nt":
        return p
    s = str(p.resolve())  # drive mapeado (Z:) vira \\servidor\pasta aqui
    return Path("\\\\?\\UNC\\" + s[2:] if s.startswith("\\\\") else "\\\\?\\" + s)


def cursos(alvos) -> list[Curso]:
    """Uma entrada por pasta de 1º nível (o que a lista da janela mostra com caixinha), na ordem dos alvos."""
    return [Curso(nome, len(g := list(itens)), sum(a.tamanho for a in g))
            for nome, itens in groupby(alvos, key=lambda a: a.caminho.parts[0])]


def filtrar(alvos, escolhidos: set[str]) -> list:
    return [a for a in alvos if a.caminho.parts[0] in escolhidos]


async def _ler_indice(client, chat, link):
    """O índice pode ter sido cortado pelo limite do Telegram: junta as mensagens seguintes do mesmo autor que continuam o formato."""
    primeira = await client.get_messages(chat, ids=link.msg_id)
    if not primeira or not primeira.message:
        raise ErroArchivio("sem_indice")
    texto, ids = [primeira.message], {primeira.id}
    async for m in client.iter_messages(chat, min_id=link.msg_id, reverse=True, limit=5, reply_to=link.topico):
        if m.sender_id != primeira.sender_id or not any(map(eh_linha_de_indice, (m.message or "").splitlines())):
            break
        texto.append(m.message)
        ids.add(m.id)
    return "\n".join(texto), ids


async def analisar(client, link: str, extras: bool, ao_ler: Callable[[int], None] | None = None) -> Analise:
    try:
        link = parse_link(link)
    except ValueError:
        raise ErroArchivio("link_invalido") from None
    try:
        try:
            chat = await client.get_entity(link.chat)
        except ValueError:  # chat privado ainda fora do cache da sessão
            await client.get_dialogs()
            chat = await client.get_entity(link.chat)
    except (ValueError, TypeError):
        raise ErroArchivio("sem_acesso") from None
    texto, ids_indice = await _ler_indice(client, chat, link)
    mapa = parse_indice(texto)
    if not mapa:
        raise ErroArchivio("sem_indice")

    msgs, originais = [], {}
    async for m in client.iter_messages(chat, reply_to=link.topico):
        # o índice pode ser legenda de uma capa/PDF: ele tem todas as tags e roubaria a #F01
        if m.file is None or isinstance(m.media, MessageMediaWebPage) or m.id in ids_indice:
            continue
        originais[m.id] = m
        # File.ext olha o mime antes do nome: application/octet-stream viraria .bin
        ext = os.path.splitext(m.file.name or "")[1] or m.file.ext or ""
        msgs.append(Msg(m.id, m.message or "", True, m.grouped_id, ext, m.file.name, m.file.size or 0))
        if ao_ler and len(msgs) % 50 == 0:
            ao_ler(len(msgs))
    alvos, faltando, avisos = montar_plano(msgs, mapa, extras)
    return Analise(limpar_nome(utils.get_display_name(chat)) or "chat", alvos, faltando, avisos, originais)


async def baixar(client, analise: Analise, alvos, raiz: Path, paralelo: int,
                 ao_progresso: Callable[[Progresso], None], ao_arquivo: Callable[[Alvo, Exception | None], None],
                 temp: Path | None = None) -> int:
    """Baixa os alvos que faltam; devolve quantos falharam. Cancelar a tarefa (pausar) não deixa arquivo final incompleto."""
    raiz = caminho_longo(raiz)
    pendentes = [a for a in alvos if precisa_baixar(raiz / a.caminho, a.tamanho)]
    total = sum(a.tamanho for a in pendentes)
    progresso: dict[int, int] = {}
    amostras: deque = deque()
    estado = {"feitos": 0, "falhas": 0, "ultimo": 0.0}
    sem = asyncio.Semaphore(paralelo)

    def avisar(forcar=False, atual=None):
        agora = time.monotonic()
        if not forcar and agora - estado["ultimo"] < 0.25:
            return
        estado["ultimo"] = agora
        feito = sum(progresso.values())
        amostras.append((agora, feito))
        while amostras and agora - amostras[0][0] > 5:
            amostras.popleft()
        dt = agora - amostras[0][0]
        vel = (feito - amostras[0][1]) / dt if dt > 0 else 0.0
        ao_progresso(Progresso(estado["feitos"], len(pendentes), feito, total, vel, atual))

    # O Telethon grava cada pedaço dentro do loop do asyncio: numa pasta de rede cada gravação trava
    # todos os downloads. Então baixa para uma pasta local e copia o arquivo pronto numa thread.
    temp = temp or Path(tempfile.gettempdir()) / "archivio"
    temp.mkdir(parents=True, exist_ok=True)

    async def um(a):
        final = raiz / a.caminho
        part = final.with_name(final.name + ".part")
        local = temp / f"{a.msg_id}.part"
        try:
            async with sem:
                with open(local, "wb") as f:
                    await client.download_media(analise.originais[a.msg_id], file=f,
                                                progress_callback=lambda c, _t: (progresso.__setitem__(a.msg_id, c), avisar(atual=str(a.caminho))))
            await asyncio.to_thread(final.parent.mkdir, parents=True, exist_ok=True)
            await asyncio.to_thread(shutil.copyfile, local, part)
            os.replace(part, final)
            local.unlink()
            progresso[a.msg_id] = a.tamanho
            estado["feitos"] += 1
            ao_arquivo(a, None)
        except Exception as e:  # um arquivo ruim não derruba o resto; o .part fica e é refeito na próxima
            estado["falhas"] += 1
            ao_arquivo(a, e)
        finally:  # pausou ou falhou: o pedaço local só ocupa o disco do sistema
            local.unlink(missing_ok=True)
        avisar(forcar=True)

    avisar(forcar=True)
    await asyncio.gather(*(um(a) for a in pendentes))
    return estado["falhas"]
