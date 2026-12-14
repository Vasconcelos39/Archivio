import io
import json

import pytest

from archivio import atualizacao, config


@pytest.mark.parametrize("tag, atual, nova", [
    ("v1.1.0", "1.0.0", True),
    ("v1.0.0", "1.0.0", False),
    ("v0.9.0", "1.0.0", False),
    ("v1.10.0", "1.9.0", True),  # compara números, não texto
    ("lixo", "1.0.0", False),
])
def test_mais_nova(tag, atual, nova):
    assert atualizacao.mais_nova(tag, atual) is nova


def test_buscar_le_a_tag_da_ultima_release():
    pedidos = []

    def abrir(req, timeout):
        pedidos.append(req.full_url)
        return io.BytesIO(json.dumps({"tag_name": "v1.2.0"}).encode())

    assert atualizacao.buscar(abrir) == "1.2.0"
    assert pedidos == ["https://api.github.com/repos/Vasconcelos39/Archivio/releases/latest"]


@pytest.mark.parametrize("resposta", [OSError("sem internet"), b"<html>", b"{}"])
def test_buscar_falha_em_silencio(resposta):
    def abrir(req, timeout):
        if isinstance(resposta, Exception):
            raise resposta
        return io.BytesIO(resposta)

    assert atualizacao.buscar(abrir) is None


def test_busca_no_maximo_uma_vez_por_dia():
    c = config.Config()
    assert atualizacao.precisa_buscar(c, agora=1_000_000)
    atualizacao.registrar(c, "1.1.0", agora=1_000_000)
    assert not atualizacao.precisa_buscar(c, agora=1_000_000 + 3600)
    assert atualizacao.precisa_buscar(c, agora=1_000_000 + 25 * 3600)


def test_aviso_respeita_versao_ignorada():
    c = config.Config()
    atualizacao.registrar(c, "1.1.0", agora=0)
    assert atualizacao.aviso(c, atual="1.0.0") == "1.1.0"
    assert atualizacao.aviso(c, atual="1.1.0") is None
    c.versao_ignorada = "1.1.0"
    assert atualizacao.aviso(c, atual="1.0.0") is None
    atualizacao.registrar(c, "1.2.0", agora=0)  # saiu outra: volta a avisar
    assert atualizacao.aviso(c, atual="1.0.0") == "1.2.0"


def test_falha_na_busca_nao_apaga_o_que_ja_sabia():
    c = config.Config()
    atualizacao.registrar(c, "1.1.0", agora=0)
    atualizacao.registrar(c, None, agora=10)
    assert c.versao_disponivel == "1.1.0" and c.ultima_busca == 10
