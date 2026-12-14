from pathlib import Path, PurePath

import pytest

from archivio.indice import Item, Link, Msg, limpar_nome, montar_plano, parse_indice, parse_link

WALAS = (Path(__file__).parent / "indice_walas.txt").read_text(encoding="utf-8")


# --- índice ---

def test_indice_real():
    m = parse_indice(WALAS)
    assert len(m) == 59
    assert m["DOC001"] == Item("Documents", "")
    assert m["F01"] == Item("Módulo 01", "01 - Boas Vindas Professor Walas")
    assert m["F08"].nome == "06 - como funciona um cadeado por dentro"
    assert m["F22"] == Item("Módulo 04", "04 - como abrir e fazer chave de cadeado de chão (parte 1)")
    assert m["F23"] == Item("Módulo 04", "04 - como abrir e fazer chave de cadeado de chão (parte 2)")
    assert m["F28"].nome == "10 - abertura tetra com sacola"
    assert m["F49"] == Item("Módulo 06", "10 - aula gerando alarme positron")
    assert m["F58"] == Item("Módulo 07", "02 - aula teorica code")
    lixo = ("Atenção", "Bons estudos", "iAzazel", "Clique", "Utilize")
    assert not any(x in i.pasta + i.nome for i in m.values() for x in lixo)


def test_modulo_com_nome_livre_ganha_numero():
    assert parse_indice("= 3. Fechaduras\n== 1. X\n#A1")["A1"] == Item("03 - Fechaduras", "01 - X")


def test_titulo_que_some_vira_aula_nn():
    assert parse_indice("= 1. M\n== 1. ???\n#F1")["F1"].nome == "01 - Aula 01"


def test_f1_e_f10_sao_tags_diferentes():
    m = parse_indice("= 1. M\n== 1. a\n#F1\n== 2. b\n#F10")
    assert m["F1"].nome == "01 - a" and m["F10"].nome == "02 - b"


def test_limpar_nome():
    assert limpar_nome('a<b>:c"d/e\\f|g?h*  i. ') == "a b c d e f g h i"
    assert limpar_nome("CON") == "_CON"
    assert limpar_nome("???") == ""
    assert len(limpar_nome("x" * 300)) == 120


# --- link ---

@pytest.mark.parametrize("url, esperado", [
    ("https://t.me/c/1234567890/55", Link(-1001234567890, 55, None)),
    ("t.me/c/1234567890/7/55", Link(-1001234567890, 55, 7)),
    ("https://t.me/cursos_x/55", Link("cursos_x", 55, None)),
    ("https://t.me/cursos_x/7/55?single", Link("cursos_x", 55, 7)),
])
def test_parse_link(url, esperado):
    assert parse_link(url) == esperado


def test_link_invalido():
    with pytest.raises(ValueError):
        parse_link("https://google.com/x")


# --- plano ---

def msg(id, texto="", midia=True, grupo=None, ext=".mp4", nome=None, tam=10):
    return Msg(id, texto, midia, grupo, ext, nome, tam)


MAPA = parse_indice(WALAS)


def caminhos(alvos):
    return {a.msg_id: a.caminho for a in alvos}


def test_casa_tag_com_midia_e_ignora_texto_sem_midia():
    alvos, faltando, _ = montar_plano([msg(1, WALAS, midia=False), msg(2, "aula #F01")], MAPA, False)
    assert caminhos(alvos) == {2: PurePath("Módulo 01/01 - Boas Vindas Professor Walas.mp4")}
    assert "F01" not in faltando and "F02" in faltando
    assert faltando[0] == "DOC001"  # ordem do índice


def test_tag_repetida_usa_a_mais_antiga_e_avisa():
    alvos, _, avisos = montar_plano([msg(10, "#F01"), msg(5, "#F01")], MAPA, False)
    assert caminhos(alvos).keys() == {5}
    assert any("F01" in a for a in avisos)


def test_album_distribui_as_tags():
    alvos, _, _ = montar_plano([msg(20, "#F22 #F23", grupo=9), msg(21, grupo=9)], MAPA, False)
    c = caminhos(alvos)
    assert c[20].name.endswith("(parte 1).mp4") and c[21].name.endswith("(parte 2).mp4")


def test_album_com_uma_tag_sobra_vai_para_extras():
    alvos, _, avisos = montar_plano([msg(20, "#F30", grupo=9), msg(21, grupo=9)], MAPA, True)
    c = caminhos(alvos)
    assert c[20] == PurePath("Módulo 05/02 - abertura de carro.mp4")
    assert c[21] == PurePath("Extras/21.mp4")
    assert avisos == []


def test_documento_usa_nome_original():
    alvos, _, _ = montar_plano([msg(3, "#Doc001", ext=".pdf", nome="apostila.pdf")], MAPA, False)
    assert caminhos(alvos)[3] == PurePath("Documents/apostila.pdf")
    alvos, _, _ = montar_plano([msg(3, "#Doc001", ext=".pdf")], MAPA, False)
    assert caminhos(alvos)[3] == PurePath("Documents/DOC001.pdf")


def test_extras_so_com_a_opcao():
    m = [msg(7, "bônus", nome="extra.zip", ext=".zip")]
    assert montar_plano(m, MAPA, False)[0] == []
    assert caminhos(montar_plano(m, MAPA, True)[0]) == {7: PurePath("Extras/7 - extra.zip")}


def test_tag_f1_nao_casa_com_f10():
    mapa = parse_indice("= 1. M\n== 1. a\n#F1")
    alvos, faltando, _ = montar_plano([msg(1, "#F10")], mapa, False)
    assert alvos == [] and faltando == ["F1"]


def test_precisa_baixar(tmp_path):
    from archivio.__main__ import precisa_baixar
    f = tmp_path / "a.mp4"
    assert precisa_baixar(f, 3)
    (tmp_path / "a.mp4.part").write_bytes(b"abc")
    assert precisa_baixar(f, 3)  # só o .part não conta como baixado
    f.write_bytes(b"ab")
    assert precisa_baixar(f, 3)
    f.write_bytes(b"abc")
    assert not precisa_baixar(f, 3)


# --- achados da revisão ---

def test_album_capa_sem_legenda_nao_rouba_a_tag_do_video():
    alvos, _, avisos = montar_plano([msg(10, grupo=9, ext=".jpg"), msg(11, "#F01", grupo=9)], MAPA, False)
    assert caminhos(alvos) == {11: PurePath("Módulo 01/01 - Boas Vindas Professor Walas.mp4")}
    assert avisos == []


def test_caminhos_repetidos_ganham_o_id():
    alvos, _, _ = montar_plano([msg(1, "#Doc001", ext=".pdf", nome="Apostila.pdf"),
                                msg(2, "#Doc002", ext=".pdf", nome="apostila.pdf")],
                               {**MAPA, "DOC002": Item("Documents", "")}, False)
    assert caminhos(alvos) == {1: PurePath("Documents/Apostila.pdf"), 2: PurePath("Documents/apostila (2).pdf")}


def test_nome_original_longo_mantem_extensao():
    alvos, _, _ = montar_plano([msg(3, "#Doc001", ext=".pdf", nome="a" * 300 + ".pdf")], MAPA, False)
    assert caminhos(alvos)[3].suffix == ".pdf"


def test_link_antigo_com_thread():
    assert parse_link("https://t.me/c/1234567890/55?thread=7") == Link(-1001234567890, 55, 7)


# --- formato "pastas" (separador _): = curso, == módulo, cada tag é uma aula com nome vindo do vídeo ---

FORMACAO = """⚠️ Clique para ver o sumário ⚠️
= 1_Primeiros passos
== 1_Primeiros passos e preparando ambiente
#F001 #F002

= 10_NoSQL com MongoDB
== 1_Fundamentos do MongoDB
#F003
-
Este material foi disponibilizado de forma gratuita em @Canal
"""


def test_formacao_vira_pastas_aninhadas():
    m = parse_indice(FORMACAO)
    assert m == {
        "F001": Item("01 - Primeiros passos/01 - Primeiros passos e preparando ambiente", ""),
        "F002": Item("01 - Primeiros passos/01 - Primeiros passos e preparando ambiente", ""),
        "F003": Item("10 - NoSQL com MongoDB/01 - Fundamentos do MongoDB", ""),
    }


def test_formacao_numera_arquivos_com_dois_digitos():
    alvos, faltando, _ = montar_plano([msg(2, "#F001 1_Introdução", nome="1_Introdução.mp4"),
                                       msg(3, "#F002 10_Final", nome="10_Final.mp4")], parse_indice(FORMACAO), False)
    pasta = PurePath("01 - Primeiros passos/01 - Primeiros passos e preparando ambiente")
    assert caminhos(alvos) == {2: pasta / "01 - Introdução.mp4", 3: pasta / "10 - Final.mp4"}
    assert faltando == ["F003"]


def test_caminho_longo_windows():
    import os
    from archivio.__main__ import caminho_longo
    if os.name != "nt":
        pytest.skip("só Windows")
    assert str(caminho_longo(Path("C:/x"))) == "\\\\?\\C:\\x"
