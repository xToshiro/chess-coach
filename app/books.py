"""Livros de abertura: catálogo ECO (Lichess) e livros Polyglot."""
from __future__ import annotations

import csv
import random
from pathlib import Path
from typing import Any, Dict, List, Optional

import chess
import chess.polyglot

BASE_DIR = Path(__file__).resolve().parent.parent
ECO_DIR = BASE_DIR / "books" / "eco"
POLYGLOT_DIR = BASE_DIR / "books" / "polyglot"


class OpeningDatabase:
    """Indexa os TSV do Lichess chess-openings por posição (sem contadores)."""

    def __init__(self, eco_dir: Path = ECO_DIR) -> None:
        self.by_epd: Dict[str, Dict[str, str]] = {}
        self.count = 0
        for tsv in sorted(eco_dir.glob("*.tsv")):
            with tsv.open("r", encoding="utf-8") as fh:
                for row in csv.DictReader(fh, delimiter="\t"):
                    self._add(row)

    @staticmethod
    def _key(board: chess.Board) -> str:
        return " ".join(board.fen().split(" ")[:4])

    def _add(self, row: Dict[str, str]) -> None:
        pgn = (row.get("pgn") or "").strip()
        if not pgn:
            return
        board = chess.Board()
        try:
            for token in pgn.split():
                if not token.endswith("."):
                    board.push_san(token)
        except ValueError:
            return
        self.by_epd[self._key(board)] = {
            "eco": (row.get("eco") or "").strip(),
            "name": (row.get("name") or "").strip(),
            "pgn": pgn,
        }
        self.count += 1

    def lookup(self, board: chess.Board) -> Optional[Dict[str, str]]:
        return self.by_epd.get(self._key(board))

    def lookup_history(self, uci_moves: List[str]) -> Optional[Dict[str, str]]:
        """Última abertura reconhecida ao longo da partida."""
        board = chess.Board()
        last = None
        for uci in uci_moves[:40]:
            board.push_uci(uci)
            last = self.lookup(board) or last
        return last


class PolyglotManager:
    def __init__(self, book_dir: Path = POLYGLOT_DIR) -> None:
        self.books: List[Path] = sorted(book_dir.glob("*.bin"))
        by_name = {p.name.lower(): p for p in self.books}
        self.active_book: Optional[Path] = next(
            (by_name[n] for n in ("komodo.bin", "rodent.bin", "gm2001.bin") if n in by_name),
            self.books[0] if self.books else None,
        )

    def list_books(self) -> List[Dict[str, Any]]:
        return [{"name": p.name, "active": p == self.active_book} for p in self.books]

    def set_active(self, name: str) -> bool:
        for p in self.books:
            if p.name == name:
                self.active_book = p
                return True
        return False

    def lookup(self, board: chess.Board, limit: int = 8) -> List[Dict[str, Any]]:
        if self.active_book is None:
            return []
        try:
            with chess.polyglot.open_reader(str(self.active_book)) as reader:
                raw = sorted(reader.find_all(board), key=lambda e: e.weight, reverse=True)
        except (OSError, ValueError):
            return []
        total = sum(e.weight for e in raw) or 1
        return [
            {
                "uci": e.move.uci(),
                "san": board.san(e.move),
                "weight": int(e.weight),
                "percent": round(e.weight / total * 100, 1),
            }
            for e in raw[:limit]
        ]

    def pick(self, board: chess.Board) -> Optional[str]:
        """Sorteia um lance do livro proporcional ao peso, para variar as partidas."""
        moves = [m for m in self.lookup(board, 4) if m["weight"] > 0 and m["percent"] >= 8]
        if not moves:
            return None
        return random.choices(moves, weights=[m["weight"] for m in moves])[0]["uci"]
