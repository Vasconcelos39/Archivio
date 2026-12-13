"""Partes sem rede: índice do curso, link do Telegram e plano de download."""
import re
from dataclasses import dataclass
from pathlib import PurePath

TAG_RE = re.compile(r"#(\w+)")
_AULA = re.compile(r"^==\s*(\d+)\.\s*(.+)$")
_MODULO = re.compile(r"^=\s*(\d+)\.\s*(.+)$")
_PROIBIDOS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_RESERVADOS = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)), *(f"LPT{i}" for i in range(1, 10))}
_LINK = re.compile(r"t\.me/(c/)?(\w+)/(\d+)(?:/(\d+))?")


@dataclass(frozen=True)
class Item:
    pasta: str
    nome: str  # "" = usar o nome original do arquivo (cabeçalhos soltos como "Documents")


@dataclass(frozen=True)
class Link:
    chat: int | str
    msg_id: int
    topico: int | None


@dataclass
class Msg:
    id: int
    texto: str
    tem_midia: bool
    grupo: int | None
    ext: str
    nome_original: str | None
    tamanho: int


@dataclass
class Alvo:
    msg_id: int
    caminho: PurePath
    tamanho: int


def limpar_nome(s: str, max_len: int = 120) -> str:
    s = " ".join(_PROIBIDOS.sub(" ", s).split())[:max_len].rstrip(". ")
    return "_" + s if s.upper() in _RESERVADOS else s


def _tags(texto: str) -> list[str]:
    return [t.upper() for t in TAG_RE.findall(texto or "")]


def eh_linha_de_indice(linha: str) -> bool:
    return bool(_MODULO.match(linha.strip()))  # também casa "== N." (começa com "=")


def parse_indice(texto: str) -> dict[str, Item]:
    grupos: dict[tuple[str, str], list[str]] = {}  # (pasta, nome base) -> tags na ordem
    pasta, aula, solto = "", None, None
    for linha in map(str.strip, texto.splitlines()):
        if not linha:
            continue
        if m := _AULA.match(linha):
            n = int(m[1])
            titulo = limpar_nome(re.sub(r"\s*mp4$", "", m[2], flags=re.I)) or f"Aula {n:02}"
            aula, solto = f"{n:02} - {titulo}", None
        elif m := _MODULO.match(linha):
            n, nome = int(m[1]), limpar_nome(m[2]) or f"Módulo {int(m[1]):02}"
            pasta = nome if nome.lower().startswith(("módulo", "modulo")) else f"{n:02} - {nome}"
            aula = solto = None
        elif all(TAG_RE.fullmatch(t) for t in linha.split()):
            if solto:  # cabeçalho solto logo acima ("Documents") vira pasta própria
                chave = (limpar_nome(solto), "")
            elif aula:
                chave = (pasta, aula)
            else:
                continue
            grupos.setdefault(chave, []).extend(_tags(linha))
            solto = None
        else:
            solto = linha  # avisos/créditos também caem aqui, mas só viram pasta se vier uma linha de tags logo depois

    mapa: dict[str, Item] = {}
    for (p, base), tags in grupos.items():
        for i, tag in enumerate(tags, 1):
            nome = f"{base} (parte {i})" if base and len(tags) > 1 else base
            mapa.setdefault(tag, Item(p, nome))
    return mapa


def parse_link(url: str) -> Link:
    m = _LINK.search(url.split("?")[0])
    if not m:
        raise ValueError(f"Link não reconhecido: {url}  (use t.me/c/<id>/<msg>, t.me/c/<id>/<tópico>/<msg> ou t.me/<usuario>/<msg>)")
    privado, chat, a, b = m.groups()
    return Link(int("-100" + chat) if privado else chat, int(b or a), int(a) if b else None)


def montar_plano(msgs, mapa: dict[str, Item], extras: bool) -> tuple[list[Alvo], list[str], list[str]]:
    """Devolve (alvos ordenados por caminho, tags do índice não achadas, avisos)."""
    midias = sorted((m for m in msgs if m.tem_midia), key=lambda m: m.id)
    proprias = {m.id: [t for t in _tags(m.texto) if t in mapa] for m in midias}
    album: dict[int, list[str]] = {}
    for m in midias:
        if m.grupo:
            album.setdefault(m.grupo, []).extend(proprias[m.id])

    usadas: dict[str, int] = {}
    alvos, avisos = [], []
    for m in midias:
        herdadas = not proprias[m.id] and m.grupo
        candidatas = album.get(m.grupo, []) if herdadas else proprias[m.id]
        tag = next((t for t in candidatas if t not in usadas), None)
        if tag:
            usadas[tag] = m.id
            item = mapa[tag]
            nome = (f"{item.nome}{m.ext}" if item.nome
                    else limpar_nome(m.nome_original or "") or f"{tag}{m.ext}")
            alvos.append(Alvo(m.id, PurePath(item.pasta, nome), m.tamanho))
            continue
        if candidatas and not herdadas:
            avisos.append(f"msg {m.id}: {' '.join('#' + t for t in candidatas)} já usada(s) na msg {usadas[candidatas[0]]} (ficou a mais antiga)")
        elif extras:
            nome = limpar_nome(f"{m.id} - {m.nome_original}") if m.nome_original else f"{m.id}{m.ext}"
            alvos.append(Alvo(m.id, PurePath("Extras", nome), m.tamanho))

    faltando = [t for t in mapa if t not in usadas]
    return sorted(alvos, key=lambda a: a.caminho), faltando, avisos
