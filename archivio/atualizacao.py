"""Avisa quando sai uma versão nova nas Releases do GitHub (só avisa; quem atualiza é a pessoa)."""
import json
import urllib.request

REPO = "Vasconcelos39/Archivio"
API = f"https://api.github.com/repos/{REPO}/releases/latest"
PAGINA = f"https://github.com/{REPO}/releases/latest"
UM_DIA = 24 * 3600


def _numeros(versao: str) -> tuple[int, ...] | None:
    try:
        return tuple(int(p) for p in versao.strip().removeprefix("v").split("."))
    except ValueError:
        return None


def mais_nova(versao: str, atual: str) -> bool:
    nova, velha = _numeros(versao), _numeros(atual)
    return bool(nova and velha and nova > velha)


def buscar(abrir=urllib.request.urlopen) -> str | None:
    """Versão da última Release (sem o "v"), ou None se não deu (sem internet, limite da API...). Roda fora da janela."""
    pedido = urllib.request.Request(API, headers={"Accept": "application/vnd.github+json", "User-Agent": "Archivio"})
    try:
        with abrir(pedido, timeout=8) as resposta:
            tag = json.load(resposta)["tag_name"]
    except (OSError, ValueError, KeyError, TypeError):
        return None
    return tag.removeprefix("v") if _numeros(tag) else None


def precisa_buscar(config, agora: float) -> bool:
    return agora - config.ultima_busca >= UM_DIA


def registrar(config, versao: str | None, agora: float) -> None:
    config.ultima_busca = agora
    if versao:  # falhou: mantém o que já sabia
        config.versao_disponivel = versao


def aviso(config, atual: str) -> str | None:
    """A versão a anunciar na faixa, ou None."""
    v = config.versao_disponivel
    return v if v and v != config.versao_ignorada and mais_nova(v, atual) else None
