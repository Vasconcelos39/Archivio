import json
import re
from pathlib import Path

import pytest

from archivio import i18n

LOCALES = Path(i18n.__file__).parent / "locales"


def carregar(lang):
    return json.loads((LOCALES / f"{lang}.json").read_text(encoding="utf-8"))


def test_mesmas_chaves_nas_duas_linguas():
    assert carregar("pt").keys() == carregar("en").keys()


def test_mesmos_campos_nas_duas_linguas():
    pt, en = carregar("pt"), carregar("en")
    campos = lambda s: set(re.findall(r"\{(\w+)", s))
    diferentes = [k for k in pt if campos(pt[k]) != campos(en[k])]
    assert diferentes == []


def test_t_traduz_e_formata():
    i18n.definir_idioma("pt")
    pt = i18n.t("progresso", feitos=1, total=2, gb="0,1", gb_total="2,0", velocidade="1,5", restante="3 min")
    i18n.definir_idioma("en")
    en = i18n.t("progresso", feitos=1, total=2, gb="0,1", gb_total="2,0", velocidade="1,5", restante="3 min")
    assert pt != en and "1" in pt and "2" in en


def test_chave_ausente_volta_a_propria_chave():
    i18n.definir_idioma("pt")
    assert i18n.t("nao.existe") == "nao.existe"


@pytest.mark.parametrize("loc, esperado", [("pt_BR", "pt"), ("pt-PT", "pt"), ("en_US", "en"), ("es_ES", "en"), (None, "en")])
def test_idioma_do_sistema(monkeypatch, loc, esperado):
    monkeypatch.setattr(i18n, "_locale_do_sistema", lambda: loc)
    assert i18n.idioma_do_sistema() == esperado
