"""Archivio: baixa um curso do Telegram organizado pela mensagem de índice."""
import argparse
import asyncio
import os
import shutil
import sys
import tempfile
import time
from itertools import groupby
from pathlib import Path

from dotenv import load_dotenv
from telethon import TelegramClient, utils
from telethon.tl.types import MessageMediaWebPage

from .indice import Msg, eh_linha_de_indice, limpar_nome, montar_plano, parse_indice, parse_link

PROJETO = Path(__file__).resolve().parent.parent


def precisa_baixar(final: Path, tamanho: int) -> bool:
    return not (final.exists() and final.stat().st_size == tamanho)


def caminho_longo(p: Path) -> Path:
    """No Windows, o prefixo \\\\?\\ libera caminhos acima de 260 caracteres; pasta de rede (\\\\servidor\\...) usa \\\\?\\UNC\\."""
    if os.name != "nt":
        return p
    s = str(p.resolve())  # drive mapeado (Z:) vira \\servidor\pasta aqui
    return Path("\\\\?\\UNC\\" + s[2:] if s.startswith("\\\\") else "\\\\?\\" + s)


def mb(n: int) -> str:
    return f"{n / 1_048_576:,.0f} MB"


async def ler_indice(client, chat, link):
    """O índice pode ter sido cortado pelo limite do Telegram: junta as mensagens seguintes do mesmo autor que continuam o formato."""
    primeira = await client.get_messages(chat, ids=link.msg_id)
    if not primeira or not primeira.message:
        sys.exit("Não achei a mensagem de índice nesse link (ou ela não tem texto).")
    texto, ids = [primeira.message], {primeira.id}
    async for m in client.iter_messages(chat, min_id=link.msg_id, reverse=True, limit=5, reply_to=link.topico):
        if m.sender_id != primeira.sender_id or not any(map(eh_linha_de_indice, (m.message or "").splitlines())):
            break
        texto.append(m.message)
        ids.add(m.id)
    if len(texto) > 1:
        print(f"Índice continua em mais {len(texto) - 1} mensagem(ns); juntei tudo.")
    return "\n".join(texto), ids


async def principal(args):
    load_dotenv(PROJETO / ".env")
    load_dotenv()
    api_id, api_hash = os.getenv("TG_API_ID"), os.getenv("TG_API_HASH")
    if not (api_id and api_hash):
        sys.exit("Faltam TG_API_ID e TG_API_HASH (no ambiente ou no arquivo .env). Veja o README.")
    try:
        import cryptg  # noqa: F401
    except ImportError:
        print("Aviso: cryptg não instalado; downloads ficam bem mais lentos (py -m pip install cryptg).")

    link = parse_link(args.link)
    async with TelegramClient(str(PROJETO / "archivio"), int(api_id), api_hash) as client:
        try:
            chat = await client.get_entity(link.chat)
        except ValueError:  # chat privado ainda fora do cache da sessão
            await client.get_dialogs()
            chat = await client.get_entity(link.chat)
        nome_chat = limpar_nome(utils.get_display_name(chat)) or "chat"
        texto, ids_indice = await ler_indice(client, chat, link)
        mapa = parse_indice(texto)
        if not mapa:
            sys.exit("Não achei nenhuma aula com #tag nessa mensagem. É mesmo a mensagem de índice?")
        print(f"{nome_chat}: {len(mapa)} tags no índice. Lendo as mensagens do chat...")

        msgs, originais = [], {}
        async for m in client.iter_messages(chat, reply_to=link.topico):
            # o índice pode ser legenda de uma capa/PDF: ele tem todas as tags e roubaria a #F01
            if m.file is None or isinstance(m.media, MessageMediaWebPage) or m.id in ids_indice:
                continue
            originais[m.id] = m
            # File.ext olha o mime antes do nome: application/octet-stream viraria .bin
            ext = os.path.splitext(m.file.name or "")[1] or m.file.ext or ""
            msgs.append(Msg(m.id, m.message or "", True, m.grouped_id, ext, m.file.name, m.file.size or 0))
            if len(msgs) % 200 == 0:
                print(f"\r  {len(msgs)} mídias vistas...", end="", flush=True)
        print(f"\r  {len(msgs)} mídias vistas.     ")

        alvos, faltando, avisos = montar_plano(msgs, mapa, args.extras)
        raiz = Path(args.destino) / nome_chat
        total = sum(a.tamanho for a in alvos)

        if args.simular:
            print(f"\n{raiz}{os.sep}")
            for pasta, itens in groupby(alvos, key=lambda a: a.caminho.parent):
                print(f"  {pasta}{os.sep}")
                for a in itens:
                    print(f"    {a.caminho.name}  ({mb(a.tamanho)})")
            print(f"\n{len(alvos)} arquivos, {mb(total)}. Nada foi baixado (--simular).")
        else:
            falhas = await baixar(client, originais, alvos, raiz, args.paralelo)
            if falhas:
                print(f"\n{falhas} arquivo(s) falharam; rode de novo para tentar só eles.")

        for a in avisos:
            print("Aviso:", a)
        if faltando:
            print(f"\nTags do índice que não achei no chat ({len(faltando)}): " + " ".join("#" + t for t in faltando))


async def baixar(client, originais, alvos, raiz, paralelo):
    raiz = caminho_longo(raiz)
    pendentes = [a for a in alvos if precisa_baixar(raiz / a.caminho, a.tamanho)]
    print(f"\n{len(alvos) - len(pendentes)} já baixados, {len(pendentes)} para baixar "
          f"({mb(sum(a.tamanho for a in pendentes))}), {paralelo} por vez.\n")
    total = sum(a.tamanho for a in pendentes)
    progresso: dict[int, int] = {}
    feitos, falhas, ultimo = 0, 0, 0.0
    sem = asyncio.Semaphore(paralelo)

    def status(forcar=False):
        nonlocal ultimo
        if forcar or time.monotonic() - ultimo > 0.5:
            ultimo = time.monotonic()
            print(f"\r  [{feitos}/{len(pendentes)}] {mb(sum(progresso.values()))} de {mb(total)}   ", end="", flush=True)

    # O Telethon grava cada pedaço dentro do loop do asyncio: numa pasta de rede cada gravação trava
    # todos os downloads. Então baixa para uma pasta local e copia o arquivo pronto numa thread.
    temp = Path(tempfile.gettempdir()) / "archivio"
    temp.mkdir(exist_ok=True)

    async def um(a):
        nonlocal feitos, falhas
        final = raiz / a.caminho
        part = final.with_name(final.name + ".part")
        local = temp / f"{a.msg_id}.part"
        try:
            async with sem:
                with open(local, "wb") as f:
                    await client.download_media(originais[a.msg_id], file=f,
                                                progress_callback=lambda c, _t: (progresso.__setitem__(a.msg_id, c), status()))
            await asyncio.to_thread(final.parent.mkdir, parents=True, exist_ok=True)
            await asyncio.to_thread(shutil.copyfile, local, part)
            os.replace(part, final)
            local.unlink()
            feitos += 1
            print(f"\r  ok  {a.caminho}  ({mb(a.tamanho)})" + " " * 10)
        except Exception as e:  # um arquivo ruim não derruba o resto; o .part fica e é refeito na próxima
            falhas += 1
            print(f"\r  ERRO {a.caminho}: {e}")
        status(True)

    await asyncio.gather(*(um(a) for a in pendentes))
    print()
    return falhas


def main():
    for s in (sys.stdout, sys.stderr):
        s.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser(prog="py -m archivio", description="Baixa um curso do Telegram organizado pela mensagem de índice.")
    p.add_argument("link", help="link da mensagem de índice (t.me/c/<id>/<msg>, t.me/c/<id>/<tópico>/<msg> ou t.me/<usuario>/<msg>)")
    p.add_argument("--destino", default=".", help="pasta onde salvar (padrão: pasta atual)")
    p.add_argument("--paralelo", type=int, default=3, help="downloads ao mesmo tempo (padrão: 3)")
    p.add_argument("--simular", action="store_true", help="só mostra a árvore que seria criada, sem baixar")
    p.add_argument("--extras", action="store_true", help="mídias sem tag do índice vão para Extras/")
    args = p.parse_args()
    if args.paralelo < 1:
        p.error("--paralelo precisa ser 1 ou mais")
    try:
        asyncio.run(principal(args))
    except ValueError as e:
        sys.exit(str(e))
    except KeyboardInterrupt:
        sys.exit("\nInterrompido. Rode de novo para continuar de onde parou.")


if __name__ == "__main__":
    main()
