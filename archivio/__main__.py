"""Archivio pela linha de comando: baixa um curso do Telegram organizado pela mensagem de índice."""
import argparse
import asyncio
import os
import sys
from itertools import groupby
from pathlib import Path

from dotenv import load_dotenv
from telethon import TelegramClient

from . import config
from .nucleo import ErroArchivio, analisar, baixar

PROJETO = Path(__file__).resolve().parent.parent

ERROS = {
    "link_invalido": "Link não reconhecido (use t.me/c/<id>/<msg>, t.me/c/<id>/<tópico>/<msg> ou t.me/<usuario>/<msg>).",
    "sem_indice": "Não achei um índice com #tags nessa mensagem. É mesmo a mensagem de índice?",
    "sem_acesso": "Não consegui abrir esse chat. Sua conta participa dele?",
    "sem_credenciais": "Faltam TG_API_ID e TG_API_HASH (no ambiente, no .env ou na configuração do app). Veja o README.",
}


def mb(n: int) -> str:
    return f"{n / 1_048_576:,.0f} MB"


async def principal(args):
    load_dotenv(PROJETO / ".env")
    load_dotenv()
    config.migrar_sessao_antiga(PROJETO)
    c = config.carregar()
    if not (c.api_id and c.api_hash):
        raise ErroArchivio("sem_credenciais")
    try:
        import cryptg  # noqa: F401
    except ImportError:
        print("Aviso: cryptg não instalado; downloads ficam bem mais lentos (py -m pip install cryptg).")

    config.pasta_config().mkdir(parents=True, exist_ok=True)
    async with TelegramClient(str(config.caminho_sessao()), c.api_id, c.api_hash) as client:
        print("Lendo o índice e as mensagens do chat...")
        analise = await analisar(client, args.link, args.extras,
                                 ao_ler=lambda n: print(f"\r  {n} mídias vistas...", end="", flush=True))
        alvos = analise.alvos
        raiz = Path(args.destino) / analise.nome_chat
        print(f"\r{analise.nome_chat}: {len(alvos)} arquivos, {mb(sum(a.tamanho for a in alvos))}.          ")

        if args.simular:
            print(f"\n{raiz}{os.sep}")
            for pasta, itens in groupby(alvos, key=lambda a: a.caminho.parent):
                print(f"  {pasta}{os.sep}")
                for a in itens:
                    print(f"    {a.caminho.name}  ({mb(a.tamanho)})")
            print(f"\n{len(alvos)} arquivos, {mb(sum(a.tamanho for a in alvos))}. Nada foi baixado (--simular).")
        else:
            def progresso(p):
                print(f"\r  [{p.feitos}/{p.total}] {mb(p.bytes)} de {mb(p.bytes_total)} · {p.velocidade / 1_048_576:.1f} MB/s   ",
                      end="", flush=True)

            def arquivo(a, erro):
                print(f"\r  {'ok  ' if erro is None else 'ERRO'} {a.caminho}" + (f": {erro}" if erro else "") + " " * 10)

            print(f"\nBaixando para {raiz}, {args.paralelo} por vez.\n")
            falhas = await baixar(client, analise, alvos, raiz, args.paralelo, progresso, arquivo)
            print()
            if falhas:
                print(f"\n{falhas} arquivo(s) falharam; rode de novo para tentar só eles.")

        for a in analise.avisos:
            print("Aviso:", a)
        if analise.faltando:
            print(f"\nTags do índice que não achei no chat ({len(analise.faltando)}): " + " ".join("#" + t for t in analise.faltando))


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
    except ErroArchivio as e:
        sys.exit(ERROS[e.codigo])
    except KeyboardInterrupt:
        sys.exit("\nInterrompido. Rode de novo para continuar de onde parou.")


if __name__ == "__main__":
    main()
