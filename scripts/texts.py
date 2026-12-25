"""Lista os textos em português que o programa mostra, para conferir as traduções.

Uso: python scripts/texts.py [idioma]   mostra o que falta em app/static/lang/<idioma>.json
"""
from __future__ import annotations

import ast
import json
import re
import sys
from pathlib import Path
from typing import Iterator, List, Set, Tuple

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
STATIC = ROOT / "app" / "static"
LANG_DIR = STATIC / "lang"
READ_ATTRS = re.compile(r'((?:aria-label|title|placeholder|alt)=")([^"]*)"')
WORD = re.compile(r"[^\W\d_]{2}|\b[VED]\b")  # V, E e D: vitórias, empates e derrotas
# Cara de português: começa por maiúscula, tem acento ou tem mais de uma palavra.
LOOKS_TEXT = re.compile(r"^(?=.*[^\W\d_]{2})(?:[, ]*[A-ZÀ-Ú][a-zà-ú]+(?:[ ,.:;!?-].*)?|.*[à-úÀ-Ú].*|[, ]*[a-z]+ [a-z][a-z ]+)$")
# Textos do JavaScript que parecem frases, mas não aparecem para ninguém ou são iguais em todo idioma.
NOT_TEXT = {
    "Content-Type", "GET", "POST", "DELETE", "White", "Black", "Home", "End", "ArrowLeft", "ArrowRight", "Escape", "Enter",
    "Português", "English", "Español", "Français", "Deutsch", "Lichess", "Nf3", "Qd5", "Bb5", "Versus", "X-Guest", "Shift",
    "Chess Coach", "Jairo Ivo", "Stockfish",
}


def _js_literals(src: str) -> Iterator[Tuple[str, str]]:
    """(tipo, texto) de cada literal: "h", "tx", "`" (template comum) ou '"'. Lacunas viram {0}, {1}..."""
    out: List[Tuple[str, str]] = []

    def code(i: int, stop: str) -> int:
        depth, last = 0, "("
        while i < len(src):
            c = src[i]
            if c == stop and depth == 0:
                return i
            if src.startswith("//", i):
                i = src.index("\n", i)
                continue
            if src.startswith("/*", i):
                i = src.index("*/", i) + 2
                continue
            if c == "/" and last in "(,=:[!&|?{};>":  # expressão regular
                i += 1
                inside = False
                while src[i] != "/" or inside:
                    inside = {"[": True, "]": False}.get(src[i], inside)
                    i += 2 if src[i] == "\\" else 1
            elif c in "\"'":
                end = i + 1
                while src[end] != c:
                    end += 2 if src[end] == "\\" else 1
                out.append(('"', src[i + 1:end]))
                i = end
            elif c == "`":
                tag = re.search(r"(\w*)$", src[max(0, i - 20):i]).group(1)
                i = template(i + 1, tag if tag in ("h", "tx") else "`")
            elif c in "{([":
                depth += 1
            elif c in "})]":
                depth -= 1
            if not c.isspace():
                last = c
            i += 1
        return i

    def template(i: int, kind: str) -> int:
        text, n = "", 0
        while src[i] != "`":
            if src.startswith("${", i):
                i = code(i + 2, "}") + 1
                text += f"{{{n}}}"
                n += 1
            else:
                step = 2 if src[i] == "\\" else 1
                text += src[i:i + step]
                i += step
        out.append((kind, text))
        return i

    code(0, "\0")
    yield from out


def _renumber(text: str) -> str:
    n = iter(range(99))
    return re.sub(r"\{\d+\}", lambda _: f"{{{next(n)}}}", " ".join(text.split()))


def js_texts() -> Set[str]:
    """As mesmas chaves que ui.js e i18n.js procuram ao mostrar cada tela."""
    found: Set[str] = set()
    for name in ("app.js", "guest.js", "ui.js", "board.js", "look.js"):
        for kind, text in _js_literals((STATIC / name).read_text(encoding="utf-8")):
            if kind == "h":
                for piece in re.split(r"(<[^>]*>?)", text):
                    if piece.startswith("<"):
                        found.update(_renumber(m.group(2)) for m in READ_ATTRS.finditer(piece))
                    elif "=" not in piece:  # um pedaço solto de atributo não é texto
                        found.add(_renumber(piece))
            elif kind == "tx" or (kind == '"' and LOOKS_TEXT.match(text) and not re.search(r"[<>\[#=]", text)):
                found.add(" ".join(text.split()))
    for name in ("index.html", "guest.html"):
        page = re.sub(r"<!--.*?-->", "", (STATIC / name).read_text(encoding="utf-8"), flags=re.S)
        found.update(" ".join(t.split()) for t in re.split(r"<[^>]*>", page))
        found.update(m.group(2) for m in READ_ATTRS.finditer(page))
    return {t for t in found if WORD.search(re.sub(r"\{\d+\}", "", t)) and t not in NOT_TEXT}


def server_texts() -> Set[str]:
    """Conteúdo do curso e avisos do servidor sem partes variáveis."""
    from app import bookstore, coach, content, explorer, installer, lessons, online, progress, rating, rivals, server

    found: Set[str] = set()
    for item in [*bookstore.CATALOG, *content.BOTS, *content.TIMES, *content.PROFILES.values(), *content.AIMS.values(), *content.OPENINGS, *content.ENDGAMES,
                 *lessons.LESSONS, *(s for x in lessons.LESSONS for s in x["steps"])]:
        found.update(item[k] for k in ("group", "name", "tag", "about", "idea", "text", "hint", "done") if k in item)
    found -= {b["name"] for b in [*content.BOTS, *bookstore.CATALOG]} | {e["group"] for e in content.ENDGAMES}
    for table in (coach.LABELS, online.REASONS, online.SPEEDS, progress.THEME_NAMES, progress.PHASE_NAMES, progress.MOTIFS,
                  rating.CATEGORIES, server.THEMES, installer.ERRORS, rivals.ERRORS, bookstore.ERRORS):
        found.update(table.values())
    for name, about in server.PUZZLE_TYPES.values():
        found.update((name, about))
    for module in (server, online, explorer):
        for node in ast.walk(ast.parse(Path(module.__file__).read_text(encoding="utf-8"))):
            if isinstance(node, ast.Call) and getattr(node.func, "id", getattr(node.func, "attr", "")) in ("bad", "OnlineError"):
                arg = node.args[0]
                if isinstance(arg, ast.Constant):
                    found.add(arg.value)
    return {t for t in found if WORD.search(t)}


def catalog(lang: str) -> dict:
    return json.loads((LANG_DIR / f"{lang}.json").read_text(encoding="utf-8"))


if __name__ == "__main__":
    have = catalog(sys.argv[1]) if len(sys.argv) > 1 else {}
    for text in sorted((js_texts() | server_texts()) - set(have)):
        print(text)
