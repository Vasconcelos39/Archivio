import asyncio
from pathlib import PurePath
from types import SimpleNamespace

import pytest

from archivio.indice import Alvo
from archivio.nucleo import Analise, Curso, baixar, cursos, filtrar

ALVOS = [
    Alvo(1, PurePath("01 - A/01 - x.mp4"), 10),
    Alvo(2, PurePath("01 - A/02 - y.mp4"), 20),
    Alvo(3, PurePath("02 - B/01 - z.mp4"), 5),
]


def test_cursos_agrupa_pela_primeira_pasta_na_ordem():
    assert cursos(ALVOS) == [Curso("01 - A", 2, 30), Curso("02 - B", 1, 5)]


def test_filtrar_pela_selecao():
    assert [a.msg_id for a in filtrar(ALVOS, {"02 - B"})] == [3]
    assert filtrar(ALVOS, set()) == []


class ClienteFalso:
    def __init__(self, cancelar_em=None):
        self.cancelar_em = cancelar_em

    async def download_media(self, msg, file, progress_callback):
        if msg.id == self.cancelar_em:
            file.write(b"meio")
            raise asyncio.CancelledError
        file.write(b"x" * msg.tamanho)
        progress_callback(msg.tamanho, msg.tamanho)


def analise():
    originais = {a.msg_id: SimpleNamespace(id=a.msg_id, tamanho=a.tamanho) for a in ALVOS}
    return Analise("Chat", list(ALVOS), [], [], originais)


def test_baixar_cria_os_arquivos_e_informa_progresso(tmp_path):
    vistos, arquivos = [], []
    falhas = asyncio.run(baixar(ClienteFalso(), analise(), ALVOS, tmp_path / "dest", 2,
                                vistos.append, lambda a, e: arquivos.append((a.msg_id, e)), temp=tmp_path / "tmp"))
    assert falhas == 0
    for a in ALVOS:
        assert (tmp_path / "dest" / a.caminho).stat().st_size == a.tamanho
    assert sorted(arquivos) == [(1, None), (2, None), (3, None)]
    assert vistos[-1].feitos == 3 and vistos[-1].bytes_total == 35
    assert [p.feitos for p in vistos] == sorted(p.feitos for p in vistos)


def test_baixar_cancelado_nao_deixa_arquivo_final(tmp_path):
    with pytest.raises(asyncio.CancelledError):
        asyncio.run(baixar(ClienteFalso(cancelar_em=2), analise(), [ALVOS[1]], tmp_path / "dest", 1,
                           lambda p: None, lambda a, e: None, temp=tmp_path / "tmp"))
    assert not (tmp_path / "dest" / ALVOS[1].caminho).exists()


def test_baixar_pula_o_que_ja_esta_completo(tmp_path):
    final = tmp_path / "dest" / ALVOS[2].caminho
    final.parent.mkdir(parents=True)
    final.write_bytes(b"x" * 5)
    vistos = []
    asyncio.run(baixar(ClienteFalso(cancelar_em=3), analise(), [ALVOS[2]], tmp_path / "dest", 1,
                       vistos.append, lambda a, e: None, temp=tmp_path / "tmp"))
    assert vistos[-1].total == 0


def test_baixar_nao_deixa_lixo_na_pasta_temporaria(tmp_path):
    with pytest.raises(asyncio.CancelledError):
        asyncio.run(baixar(ClienteFalso(cancelar_em=2), analise(), [ALVOS[1]], tmp_path / "dest", 1,
                           lambda p: None, lambda a, e: None, temp=tmp_path / "tmp"))
    assert list((tmp_path / "tmp").iterdir()) == []  # pausar não deixa o pedaço baixado no %TEMP%
