import os
import stat

import pytest

from archivio import config


@pytest.fixture(autouse=True)
def pasta_isolada(tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path / "appdata"))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
    return tmp_path


def test_salvar_e_carregar_ida_e_volta():
    c = config.Config(api_id=123, api_hash="a" * 32, idioma="en", tema="escuro",
                      ultimo_link="https://t.me/c/1/2", destino="Z:/Cursos", paralelo=5, extras=True)
    config.salvar(c)
    assert config.carregar(env={}) == c


def test_sem_arquivo_vem_o_padrao():
    assert config.carregar(env={}) == config.Config()


def test_ambiente_vence_a_config():
    config.salvar(config.Config(api_id=1, api_hash="b" * 32))
    c = config.carregar(env={"TG_API_ID": "999", "TG_API_HASH": "c" * 32})
    assert (c.api_id, c.api_hash) == (999, "c" * 32)


def test_sessao_fica_na_pasta_de_config():
    assert config.caminho_sessao().parent == config.pasta_config()
    assert config.pasta_config().name.lower() == "archivio"


def test_migra_sessao_antiga_sem_sobrescrever(tmp_path):
    projeto = tmp_path / "projeto"
    projeto.mkdir()
    (projeto / "archivio.session").write_bytes(b"antiga")
    assert config.migrar_sessao_antiga(projeto) is True
    assert config.caminho_sessao().read_bytes() == b"antiga"
    (projeto / "archivio.session").write_bytes(b"outra")
    assert config.migrar_sessao_antiga(projeto) is False
    assert config.caminho_sessao().read_bytes() == b"antiga"


@pytest.mark.skipif(os.name == "nt", reason="permissão Unix")
def test_config_com_permissao_600():
    config.salvar(config.Config(api_id=1, api_hash="d" * 32))
    modo = stat.S_IMODE((config.pasta_config() / "config.json").stat().st_mode)
    assert modo == 0o600


@pytest.mark.skipif(os.name == "nt", reason="permissões Unix")
def test_pasta_de_config_so_do_dono():  # a sessão do Telegram fica aqui: outro usuário não pode ler
    config.salvar(config.Config())
    assert stat.S_IMODE(config.pasta_config().stat().st_mode) == 0o700
