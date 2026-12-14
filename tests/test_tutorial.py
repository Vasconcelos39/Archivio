import pytest

from archivio.gui.tutorial import arquivo_animacao, chave_valida


@pytest.mark.parametrize("api_id, api_hash, ok", [
    ("1234567", "0a1b2c3d4e5f60718293a4b5c6d7e8f9", True),
    (" 1234567 ", " 0A1B2C3D4E5F60718293A4B5C6D7E8F9 ", True),
    ("12a4567", "0a1b2c3d4e5f60718293a4b5c6d7e8f9", False),
    ("1234567", "0a1b2c3d", False),
    ("", "", False),
])
def test_chave_valida(api_id, api_hash, ok):
    assert chave_valida(api_id, api_hash) is ok


def test_arquivo_animacao_existe_para_cada_combinacao():
    for passo in (1, 2, 3):
        for idioma in ("pt", "en"):
            for aparencia in ("Light", "Dark"):
                assert arquivo_animacao(passo, idioma, aparencia).exists()
    assert arquivo_animacao(2, "en", "Dark").name == "2-en-escuro.webp"


def test_animacoes_do_guia_de_atualizacao_existem():
    for cena in ("a1", "a2", "a3"):
        for idioma in ("pt", "en"):
            for aparencia in ("Light", "Dark"):
                assert arquivo_animacao(cena, idioma, aparencia).exists()
