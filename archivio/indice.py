"""Partes sem rede: índice do curso, link do Telegram e plano de download."""
import os
import re
from dataclasses import dataclass
from pathlib import PurePath

TAG_RE = re.compile(r"#(\w+)")
_AULA = re.compile(r"^==\s*(\d+)([._])\s*(.+)$")
_MODULO = re.compile(r"^=\s*(\d+)([._])\s*(.+)$")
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
            titulo = limpar_nome(re.sub(r"\s*mp4$", "", m[3], flags=re.I)) or f"Aula {n:02}"
            # "== 1. Aula" é uma aula; "== 1_Módulo" (formações) é uma subpasta e cada tag é uma aula com o nome do próprio vídeo
            aula = (f"{pasta}/{n:02} - {titulo}", "") if m[2] == "_" else (pasta, f"{n:02} - {titulo}")
            solto = None
        elif m := _MODULO.match(linha):
            n, nome = int(m[1]), limpar_nome(m[3]) or f"Módulo {int(m[1]):02}"
            pasta = nome if nome.lower().startswith(("módulo", "modulo")) else f"{n:02} - {nome}"
            aula = solto = None
        elif all(TAG_RE.fullmatch(t) for t in linha.split()):
            if solto:  # cabeçalho solto logo acima ("Documents") vira pasta própria
                chave = (limpar_nome(solto), "")
            elif aula:
                chave = aula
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
    thread = re.search(r"[?&](?:thread|topic)=(\d+)", url)  # formato antigo de link de tópico
    topico = int(a) if b else int(thread[1]) if thread else None
    return Link(int("-100" + chat) if privado else chat, int(b or a), topico)


def montar_plano(msgs, mapa: dict[str, Item], extras: bool) -> tuple[list[Alvo], list[str], list[str]]:
    """Devolve (alvos ordenados por caminho, tags do índice não achadas, avisos)."""
    midias = sorted((m for m in msgs if m.tem_midia), key=lambda m: m.id)
    proprias = {m.id: [t for t in _tags(m.texto) if t in mapa] for m in midias}
    usadas: dict[str, int] = {}
    escolha: dict[int, str] = {}
    avisos = []

    def pegar(m, candidatas):
        if tag := next((t for t in candidatas if t not in usadas), None):
            usadas[tag], escolha[m.id] = m.id, tag
        return tag

    # 1ª passada: tags da própria legenda; em ordem de id, então a mais antiga vence
    for m in midias:
        if proprias[m.id] and not pegar(m, proprias[m.id]):
            avisos.append(f"msg {m.id}: {' '.join('#' + t for t in proprias[m.id])} já usada(s) na msg {usadas[proprias[m.id][0]]} (ficou a mais antiga)")
    # 2ª passada: mídia de álbum sem legenda herda as tags que sobraram no álbum
    album: dict[int, list[str]] = {}
    for m in midias:
        if m.grupo:
            album.setdefault(m.grupo, []).extend(proprias[m.id])
    for m in midias:
        if not proprias[m.id] and m.grupo:
            pegar(m, album[m.grupo])

    alvos = []
    for m in midias:
        if tag := escolha.get(m.id):
            item = mapa[tag]
            pasta = item.pasta
            nome = item.nome + m.ext if item.nome else _nome_arquivo(m.nome_original or "") or f"{tag}{m.ext}"
            nome = re.sub(r"^(\d+)_\s*", lambda n: f"{int(n[1]):02} - ", nome)  # "1_Aula.mp4" -> "01 - Aula.mp4", ordena certo
        elif not proprias[m.id] and extras:
            pasta = "Extras"
            nome = _nome_arquivo(f"{m.id} - {m.nome_original}") if m.nome_original else f"{m.id}{m.ext}"
        else:
            continue
        alvos.append(Alvo(m.id, PurePath(pasta, nome), m.tamanho))

    # dois arquivos no mesmo caminho (o Windows ignora maiúsculas): o mais novo ganha o id no nome
    vistos = set()
    for a in alvos:
        if str(a.caminho).casefold() in vistos:
            a.caminho = a.caminho.with_stem(f"{a.caminho.stem} ({a.msg_id})")
        vistos.add(str(a.caminho).casefold())

    faltando = [t for t in mapa if t not in usadas]
    return sorted(alvos, key=lambda a: a.caminho), faltando, avisos


def _nome_arquivo(nome: str) -> str:
    """limpar_nome sem cortar a extensão."""
    base, ext = os.path.splitext(nome)
    base = limpar_nome(base, 120 - len(ext))
    return base + ext if base else ""
