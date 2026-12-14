"""Textos da janela em português e inglês (archivio/locales/*.json)."""
import json
import locale
from pathlib import Path

_PASTA = Path(__file__).parent / "locales"
_textos: dict[str, str] = {}


def _locale_do_sistema() -> str | None:
    try:
        return locale.getlocale()[0] or locale.getdefaultlocale()[0]
    except (ValueError, AttributeError):
        return None


def idioma_do_sistema() -> str:
    loc = (_locale_do_sistema() or "").lower()
    # no Windows getlocale() devolve nomes como "Portuguese_Brazil"
    return "pt" if loc.startswith(("pt", "portuguese")) else "en"


def definir_idioma(codigo: str) -> None:
    global _textos
    _textos = json.loads((_PASTA / f"{codigo}.json").read_text(encoding="utf-8"))


def t(chave: str, **valores) -> str:
    texto = _textos.get(chave, chave)
    return texto.format(**valores) if valores else texto
