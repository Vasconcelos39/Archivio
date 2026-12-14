"""Gera as animações do tutorial (archivio/assets/tutorial/*.webp) a partir dos mockups em design/mockups.

Uso (só para quem desenvolve): py -m pip install -r requirements-dev.txt; py -m playwright install chromium;
py tools/renderizar_tutorial.py [cenas...]
"""
import io
import sys
import json
import re
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

RAIZ = Path(__file__).resolve().parent.parent
MOCKUPS = RAIZ / "design" / "mockups"
SAIDA = RAIZ / "archivio" / "assets" / "tutorial"
FPS = 50
ESCALA = 2  # quadros em 2x: nítidos em telas com zoom de 150–200%
LARGURA, ALTURA = 584, 250

CENAS = {"1": "Tutorial1", "2": "Tutorial2", "3": "Tutorial3",  # tutorial
         "a1": "Atualizar1", "a2": "Atualizar2", "a3": "Atualizar3"}  # guia de atualização
DURACAO = {"1": 10.0, "2": 8.0, "3": 4.0, "a1": 7.0, "a2": 7.0, "a3": 6.0}

# Textos da cena que mudam com o idioma (o menu do Telegram fica em inglês nas duas línguas).
TEXTOS = {
    "1": {"Copiado ✓": "cena.1.copiado"},
    "2": {">canal<": "cena.2.canal", "Clique para ver o sumário": "cena.2.sumario",
        "Clique nas # para acessar o conteúdo rapidamente:": "cena.2.clique"},
    "3": {k: f"cena.3.{c}.{p}" for c, ks in {
        "c1": ("Veja antes de baixar", "A árvore de pastas aparece antes, com o tamanho de cada curso."),
        "c2": ("Pause quando quiser", "Fechou ou a internet caiu? Abra de novo: ele continua de onde parou."),
        "c3": ("Extras", "Vídeos e arquivos do canal que não estão no índice vão para a pasta Extras, se você quiser."),
    }.items() for k, p in zip(ks, ("titulo", "texto"))},
    "a2": {">Abrir<": "cena.a2.abrir", ">Extrair tudo…<": "cena.a2.extrair", ">Copiar<": "cena.a2.copiar",
           ">Extraindo…<": "cena.a2.extraindo"},
}

# Tema escuro: cores trocadas na cena (o site my.telegram.org continua claro, como é de verdade).
ESCURO_FUNDO = {"1": {"#E9EAED": "#0E1621"}, "2": {"#E9EAED": "#090E14"}, "3": {"#F4F4F5": "#0E1621"},
                "a1": {"#E9EAED": "#0E1621"}, "a2": {"#E9EAED": "#0E1621"}, "a3": {"#E9EAED": "#0E1621"}}
ESCURO = {
    "2": {"#C5D9B0": "#0E1621", "#FFFFFF": "#17212B", "#EEF4FB": "#22344A", "#0F0F0F": "#F5F5F5", "#707579": "#8B98A5",
        "#ECEDF0": "#243140", "#2A8BD8": "#6AB3F3", "rgba(15,15,15,.07)": "rgba(255,255,255,.08)",
        "rgba(15,15,15,0)": "rgba(255,255,255,0)"},
    "3": {"#FFFFFF": "#17212B", "#0F0F0F": "#F5F5F5", "#707579": "#8B98A5", "#D0D3D8": "#2F3E50", "#ECEEF1": "#243140"},
}
# o que é branco de propósito no escuro também (contorno do cursor, texto sobre azul/escuro)
PROTEGIDOS = ['fill="#0F0F0F" stroke="#FFFFFF"', 'stroke="#FFFFFF"', "color: #FFFFFF", "background: #FFFFFF; color: #3390EC"]


def cena(n: str) -> tuple[str, str]:
    """Extrai do mockup o CSS e a área animada (o primeiro bloco de 250 px)."""
    fonte = (MOCKUPS / f"{CENAS[n]}.dc.html").read_text(encoding="utf-8")
    css = re.search(r"<style>(.*?)</style>", fonte, re.S)[1]
    inicio = fonte.index('<div style="', fonte.index("<x-dc>") + 1)
    inicio = fonte.index("<div", fonte.index(">", inicio) + 1)  # pula a caixa do diálogo; pega a cena
    nivel, i = 0, inicio
    for m in re.finditer(r"<(/?)div\b", fonte[inicio:]):
        nivel += -1 if m[1] else 1
        if nivel == 0:
            fim = inicio + fonte[inicio + m.start():].index(">") + m.start() + 1
            return css, fonte[inicio:fim]
    raise ValueError(f"cena {n} sem fim")


def montar(n: str, idioma: str, tema: str) -> str:
    css, html = cena(n)
    textos = json.loads((RAIZ / "archivio" / "locales" / f"{idioma}.json").read_text(encoding="utf-8"))
    for original, chave in TEXTOS.get(n, {}).items():
        novo = textos[chave]
        html = html.replace(original, f">{novo}<" if original.startswith(">") else novo)
    fundo_pagina = "#FFFFFF"
    if tema == "escuro":
        fundo_pagina = "#17212B"
        trocas = {**ESCURO_FUNDO[n], **ESCURO.get(n, {})}
        for i, p in enumerate(PROTEGIDOS):
            html = html.replace(p, f"@@{i}@@")
        for doc in ("html", "css"):
            alvo = html if doc == "html" else css
            alvo = re.sub("|".join(map(re.escape, trocas)), lambda m: trocas[m[0]], alvo)
            html, css = (alvo, css) if doc == "html" else (html, alvo)
        for i, p in enumerate(PROTEGIDOS):
            html = html.replace(f"@@{i}@@", p)
    return f"""<!doctype html><html><head><meta charset="utf-8">
<link href="https://fonts.googleapis.com/css2?family=Roboto:wght@400;500;700&family=Roboto+Mono:wght@500&display=swap" rel="stylesheet">
<style>{css} body{{margin:0;background:{fundo_pagina};font-family:Roboto,sans-serif;color:{'#F5F5F5' if tema == 'escuro' else '#0F0F0F'}}}
#cena{{width:{LARGURA}px}}</style></head><body><div id="cena">{html}</div></body></html>"""


def renderizar(pagina, n: str, idioma: str, tema: str) -> Path:
    pagina.set_content(montar(n, idioma, tema), wait_until="networkidle")
    pagina.evaluate("document.fonts.ready")
    alvo = pagina.locator("#cena > div").first
    quadros = []
    for q in range(int(DURACAO[n] * FPS)):
        pagina.evaluate("t => document.getAnimations().forEach(a => { a.pause(); a.currentTime = t; })", q * 1000 / FPS)
        quadros.append(Image.open(io.BytesIO(alvo.screenshot())).convert("RGBA"))
    destino = SAIDA / f"{n}-{idioma}-{tema}.webp"
    quadros[0].save(destino, save_all=True, append_images=quadros[1:], duration=1000 // FPS, loop=0,
                    quality=90, method=6)
    return destino


def main():
    SAIDA.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        navegador = p.chromium.launch()
        pagina = navegador.new_page(viewport={"width": LARGURA + 40, "height": ALTURA + 40}, device_scale_factor=ESCALA)
        for n in sys.argv[1:] or CENAS:  # ex.: py tools/renderizar_tutorial.py a1 a2 a3
            for idioma in ("pt", "en"):
                for tema in ("claro", "escuro"):
                    f = renderizar(pagina, n, idioma, tema)
                    print(f"{f.name}: {f.stat().st_size / 1024:,.0f} KB")
        navegador.close()


if __name__ == "__main__":
    main()
