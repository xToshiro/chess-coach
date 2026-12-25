"""Baixa livros de abertura da página de origem, sem redistribuí-los com o programa."""
from __future__ import annotations

import threading
from typing import Any, Dict, List

from app import installer
from app.books import PolyglotManager

HOME = "https://github.com/michaeldv/donna_opening_books"
URL = "https://raw.githubusercontent.com/michaeldv/donna_opening_books/f94e3a42aa5fa7a20da1ba53e36121f169cd3b1c/"
# O último baixado fica em uso, então o maior vem por último.
CATALOG = [
    {"name": "gm2001.bin", "size": 0.5, "about": "Partidas de mestres.",
     "sha256": "fb6e9f3f27bb19a5b2fdefcc441c88ddeae48db61d5f00ad83973abb9f939c87"},
    {"name": "rodent.bin", "size": 2.8, "about": "Do motor Rodent, com mais variantes.",
     "sha256": "474cba6cb43991abeb644ad46c89fa1f2bff45e1dac7c69f9dfefb966d4a931a"},
    {"name": "komodo.bin", "size": 9.3, "about": "Do motor Komodo, o maior dos três.",
     "sha256": "d819575232ac8acb0ea7edc3df31490bd436cd89c6cbef142f0d008cbc5a8662"},
]
ERRORS = {
    "network": "Não foi possível baixar o livro. Confira a internet e tente de novo.",
    "corrupt": "O arquivo do livro chegou corrompido. Tente de novo.",
    "disk": "Não foi possível salvar o livro. Confira o espaço em disco e tente de novo.",
}


class Bookstore:
    """status de cada livro: idle, waiting, downloading ou error."""

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.state = {b["name"]: {"status": "idle", "percent": 0, "error": ""} for b in CATALOG}

    def view(self, shelf: PolyglotManager) -> List[Dict[str, Any]]:
        have = {p.name.lower() for p in shelf.books}
        return [{**{k: b[k] for k in ("name", "size", "about")}, **self.state[b["name"]], "installed": b["name"] in have}
                for b in CATALOG]

    def start(self, names: List[str], shelf: PolyglotManager) -> None:
        have = {p.name.lower() for p in shelf.books}
        with self.lock:
            books = [b for b in CATALOG if b["name"] in names and b["name"] not in have
                     and self.state[b["name"]]["status"] in ("idle", "error")]
            for b in books:
                self.state[b["name"]] = {"status": "waiting", "percent": 0, "error": ""}
        if books:
            threading.Thread(target=self.run, args=(books, shelf), daemon=True).start()

    def run(self, books: List[Dict[str, Any]], shelf: PolyglotManager) -> None:
        for b in books:
            state = self.state[b["name"]]
            state["status"] = "downloading"
            try:
                data = installer.download(URL + b["name"], b["sha256"], lambda p: state.update(percent=p))
                try:
                    if not shelf.add(b["name"], data):
                        raise installer.SetupError("corrupt")
                except OSError:
                    raise installer.SetupError("disk")
                state["status"] = "idle"
            except installer.SetupError as exc:
                state.update(status="error", error=ERRORS[str(exc)])
            except Exception:  # sem isto, a tela esperaria para sempre
                state.update(status="error", error=ERRORS["network"])
