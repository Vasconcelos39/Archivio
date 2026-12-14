"""Configuração e sessão do Archivio, na pasta do usuário (nunca na pasta do programa)."""
import json
import os
import shutil
from dataclasses import asdict, dataclass, fields
from pathlib import Path


@dataclass
class Config:
    api_id: int | None = None
    api_hash: str | None = None
    idioma: str | None = None  # None = seguir o sistema
    tema: str = "sistema"  # sistema | claro | escuro
    ultimo_link: str = ""
    destino: str = ""
    paralelo: int = 3
    extras: bool = False
    ultima_busca: float = 0.0  # última consulta de versão nova (time.time())
    versao_disponivel: str = ""
    versao_ignorada: str = ""  # a pessoa fechou o aviso desta versão


def pasta_config() -> Path:
    if os.name == "nt":
        base = os.getenv("APPDATA") or str(Path.home() / "AppData" / "Roaming")
        return Path(base) / "Archivio"
    return Path(os.getenv("XDG_CONFIG_HOME") or Path.home() / ".config") / "archivio"


def garantir_pasta() -> Path:
    """Cria a pasta só para o dono: a sessão do Telegram aqui dentro dá acesso à conta."""
    pasta = pasta_config()
    pasta.mkdir(mode=0o700, parents=True, exist_ok=True)
    if os.name != "nt":
        os.chmod(pasta, 0o700)  # corrige pastas criadas antes com 755
    return pasta


def caminho_sessao() -> Path:
    return pasta_config() / "archivio.session"


def carregar(env=os.environ) -> Config:
    """Lê config.json; TG_API_ID/TG_API_HASH do ambiente (ou .env já carregado) têm prioridade."""
    c = Config()
    arquivo = pasta_config() / "config.json"
    if arquivo.exists():
        dados = json.loads(arquivo.read_text(encoding="utf-8"))
        nomes = {f.name for f in fields(Config)}
        c = Config(**{k: v for k, v in dados.items() if k in nomes})
    if env.get("TG_API_ID") and env.get("TG_API_HASH"):
        c.api_id, c.api_hash = int(env["TG_API_ID"]), env["TG_API_HASH"]
    return c


def salvar(c: Config) -> None:
    arquivo = garantir_pasta() / "config.json"
    temp = arquivo.with_suffix(".tmp")
    # cria já com 600 no Unix: o api_hash nunca fica legível por outros usuários, nem por um instante
    fd = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(asdict(c), f, ensure_ascii=False, indent=2)
    os.replace(temp, arquivo)


def migrar_sessao_antiga(projeto: Path) -> bool:
    """Copia o login da versão de linha de comando (archivio.session na pasta do projeto), se ainda não houver um novo."""
    antiga, nova = projeto / "archivio.session", caminho_sessao()
    if not antiga.exists() or nova.exists():
        return False
    garantir_pasta()
    shutil.copy2(antiga, nova)
    return True
