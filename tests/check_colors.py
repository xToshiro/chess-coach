"""Confere a leitura das cores de cada tema e tabuleiro. Uso: python tests/check_colors.py"""
import re
import sys
from pathlib import Path

CSS = (Path(__file__).resolve().parent.parent / "app/static/style.css").read_text(encoding="utf-8")


def block(selector):
    body = re.search(re.escape(selector) + r"\s*\{(.*?)\}", CSS, re.S).group(1)
    return dict(re.findall(r"--([\w-]+): (#[0-9a-f]{6})", body))


def rgb(color):
    return [int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)]


def linear(color):
    return [c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4 for c in rgb(color)]


def contrast(a, b):
    la, lb = (sum(k * c for k, c in zip((.2126, .7152, .0722), linear(x))) for x in (a, b))
    return (max(la, lb) + .05) / (min(la, lb) + .05)


def lab(color):
    r, g, b = linear(color)
    xyz = ((.4124 * r + .3576 * g + .1805 * b) / .9505, .2126 * r + .7152 * g + .0722 * b,
           (.0193 * r + .1192 * g + .9505 * b) / 1.089)
    x, y, z = (v ** (1 / 3) if v > .008856 else 7.787 * v + 16 / 116 for v in xyz)
    return 116 * y - 16, 500 * (x - y), 200 * (y - z)


def distance(a, b):
    return sum((x - y) ** 2 for x, y in zip(lab(a), lab(b))) ** .5


def mix(top, base, alpha):
    return "#" + "".join(f"{round((t * alpha + b * (1 - alpha)) * 255):02x}" for t, b in zip(rgb(top), rgb(base)))


def main():
    problems = []

    def need(where, what, value, minimum):
        if value < minimum:
            problems.append(f"{where}: {what} = {value:.1f}, mínimo {minimum}")

    # As cores fixas ficam no bloco :root sozinho.
    base = dict(re.findall(r"--([\w-]+): (#[0-9a-f]{6})", re.search(r"\n:root \{(.*?)\n\}", CSS, re.S).group(1)))
    themes = re.findall(r"\[data-theme=(\w+)\] \{", CSS)
    boards = re.findall(r"\[data-board=(\w+)\] \{", CSS)
    for name in themes:
        t = block(f"[data-theme={name}]")
        for text, grounds in {
            "text": "bg nav panel raised hover", "muted": "bg nav panel raised", "accent-text": "bg nav panel",
            "good-text": "bg panel", "worst-text": "bg panel", "flag": "panel hover",
        }.items():
            for ground in grounds.split():
                need(name, f"{text} em {ground}", contrast(t[text], t[ground]), 4.5)
        for ground in ("primary", "primary-hover", "accent-deep", "eval-dark"):
            need(name, f"branco em {ground}", contrast("#ffffff", t[ground]), 4.5)
        for ground in ("bg", "nav", "panel"):  # botões e item atual do menu
            need(name, f"botão em {ground}", distance(t["raised"], t[ground]), 6)
        need(name, "borda da opção escolhida", contrast(t["accent"], t["panel"]), 3)
        need(name, "peça preta no avatar", contrast("#000000", t["avatar"]), 4.5)
        # Peça preta só depende do fundo claro ou do halo; a branca tem contorno preto.
        for ground in ("bg", "panel", "nav", "hover"):
            need(name, f"peça preta em {ground}", max(contrast("#000000", t[ground]), contrast(t["halo"], t[ground])), 4.5)
    for mark in ("good", "book", "warn", "bad", "worst"):
        need("etiquetas", mark, contrast(base["ink"], base[mark]), 4.5)
    for name in boards:
        b = block(f"[data-board={name}]")
        need(name, "coordenada na casa clara", contrast(b["coord"], b["light"]), 4.5)
        need(name, "coordenada na casa escura", contrast("#ffffff", b["dark"]), 3)
        need(name, "peça preta na casa escura", contrast("#000000", b["dark"]), 4.5)
        for square in ("light", "dark"):
            need(name, f"último lance na casa {square}", distance(mix(b["mark"], b[square], .55), b[square]), 25)
            for arrow in ("best", "info", "wrong", "user"):
                need(name, f"seta {arrow} na casa {square}", distance(mix(b[f"arrow-{arrow}"], b[square], .88), b[square]), 25)
        for x, y in (("best", "info"), ("best", "wrong"), ("info", "wrong"), ("best", "user"), ("info", "user")):
            need(name, f"setas {x} e {y}", distance(b[f"arrow-{x}"], b[f"arrow-{y}"]), 30)
    print("\n".join(problems) or f"{len(themes)} temas e {len(boards)} tabuleiros conferidos, sem problemas.")
    return bool(problems)


if __name__ == "__main__":
    sys.exit(main())
