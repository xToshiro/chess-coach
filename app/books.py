"""Livros de abertura: catálogo ECO (Lichess) e livros Polyglot."""
from __future__ import annotations

import csv
import random
from pathlib import Path
from typing import Any, Dict, List, Optional

import chess
import chess.polyglot

from app import opening_names
from app.paths import ECO_DIR, POLYGLOT_DIR


# Nomes de aberturas em português. O que não está aqui segue as regras de _translate.
_NAMES = {
    "Ruy Lopez": "Ruy López",
    "Italian Game": "Abertura Italiana",
    "English Opening": "Abertura Inglesa",
    "Scotch Game": "Abertura Escocesa",
    "Four Knights Game": "Quatro Cavalos",
    "Three Knights Opening": "Três Cavalos",
    "Two Knights Defense": "Defesa dos Dois Cavalos",
    "Vienna Game": "Abertura Vienense",
    "Center Game": "Abertura do Centro",
    "Bishop's Opening": "Abertura do Bispo",
    "King's Pawn Game": "Abertura do Peão do Rei",
    "King's Pawn Opening": "Abertura do Peão do Rei",
    "King's Knight Opening": "Abertura do Cavalo do Rei",
    "Queen's Pawn Game": "Abertura do Peão da Dama",
    "Queen's Gambit": "Gambito da Dama",
    "King's Gambit": "Gambito do Rei",
    "King's Indian Defense": "Defesa Índia do Rei",
    "King's Indian Attack": "Ataque Índio do Rei",
    "Queen's Indian Defense": "Defesa Índia da Dama",
    "Old Indian Defense": "Defesa Índia Antiga",
    "Indian Defense": "Defesa Índia",
    "Nimzo-Indian Defense": "Defesa Nimzoíndia",
    "Bogo-Indian Defense": "Defesa Bogoíndia",
    "Sicilian Defense": "Defesa Siciliana",
    "French Defense": "Defesa Francesa",
    "Dutch Defense": "Defesa Holandesa",
    "Slav Defense": "Defesa Eslava",
    "Semi-Slav Defense": "Defesa Semieslava",
    "Scandinavian Defense": "Defesa Escandinava",
    "Modern Defense": "Defesa Moderna",
    "Catalan Opening": "Abertura Catalã",
    "Polish Opening": "Abertura Polonesa",
    "Hungarian Opening": "Abertura Húngara",
    "Main Line": "Linha Principal",
    "Fried Liver Attack": "Ataque Fegatello",
    "Berlin Defense": "Defesa Berlinense",
    "London System": "Sistema Londres",
    "Knight Attack": "Ataque do Cavalo",
    "Vienna Gambit": "Gambito Vienense",
    "Scotch Gambit": "Gambito Escocês",
    "Budapest Gambit": "Gambito Budapeste",
    "Budapest Gambit Accepted": "Gambito Budapeste Aceito",
    "Yugoslav Attack": "Ataque Iugoslavo",
    "Austrian Attack": "Ataque Austríaco",
    "English Attack": "Ataque Inglês",
    "Accelerated Dragon": "Dragão Acelerado",
    "Classical System": "Sistema Clássico",
    "Classical Attack": "Ataque Clássico",
    "Closed": "Fechada",
    "Sicilian Variation": "Variante Siciliana",
    "King's English Variation": "Variante Siciliana Invertida",
}
_ADJECTIVES = {
    "Classical": "Clássica", "Modern": "Moderna", "Old": "Antiga", "Open": "Aberta", "Closed": "Fechada",
    "Exchange": "das Trocas", "Advance": "do Avanço", "Symmetrical": "Simétrica", "Dragon": "do Dragão",
    "Accelerated Dragon": "do Dragão Acelerado", "Fianchetto": "do Fianqueto", "Normal": "Normal",
    "Four Knights": "dos Quatro Cavalos", "Three Knights": "dos Três Cavalos", "Two Knights": "dos Dois Cavalos",
    "Orthodox": "Ortodoxa", "Russian": "Russa", "Berlin": "Berlinense", "Traditional": "Tradicional",
    "Kingside": "da Ala do Rei", "Queenside": "da Ala da Dama", "Bishop's": "do Bispo", "Knight's": "do Cavalo",
    "Central": "Central", "English": "Inglesa", "Italian": "Italiana", "Spanish": "Espanhola", "Hungarian": "Húngara",
}
_KINDS = [
    ("Countergambit", "Contragambito"), ("Gambit", "Gambito"), ("Variation", "Variante"), ("Defense", "Defesa"),
    ("Attack", "Ataque"), ("System", "Sistema"), ("Opening", "Abertura"), ("Line", "Linha"),
    ("Formation", "Formação"), ("Game", "Abertura"),
]


def _translate(part: str) -> str:
    if part in _NAMES:
        return _NAMES[part]
    for english, ending in ((" Accepted", " Aceito"), (" Declined", " Recusado")):
        if part.endswith(english):
            base = _translate(part[: -len(english)])
            return base + (ending if base.startswith(("Gambito", "Contragambito")) else ending[:-1] + "a")
    if part.startswith("with "):
        return "com " + part[5:]
    for english, portuguese in _KINDS:
        if part.endswith(" " + english):
            rest = part[: -len(english) - 1]
            word = _ADJECTIVES.get(rest, rest)
            rest = rest[:-2] if rest.endswith("'s") else rest
            word = rest if word.endswith("'s") else word
            feminine = portuguese in ("Variante", "Defesa", "Abertura", "Linha", "Formação")
            return f"{portuguese} {word if feminine or word.startswith(('da ', 'do ', 'das ', 'dos ')) else rest}"
    return part


def portuguese_name(name: str) -> str:
    return ": ".join(", ".join(_translate(p) for p in block.split(", ")) for block in name.split(": "))


class OpeningDatabase:
    """Indexa os TSV do Lichess chess-openings por posição (sem contadores)."""

    def __init__(self, eco_dir: Path = ECO_DIR) -> None:
        self.by_epd: Dict[str, Dict[str, str]] = {}
        self.count = 0
        self.english: Dict[str, str] = {}  # nome em português -> nome original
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
        original = (row.get("name") or "").strip()
        name = portuguese_name(original)
        self.english.setdefault(name, original)
        self.by_epd[self._key(board)] = {
            "eco": (row.get("eco") or "").strip(),
            "name": name,
            "pgn": pgn,
        }
        self.count += 1

    def names(self, lang: str) -> Dict[str, str]:
        """Cada nome em português com o equivalente em outro idioma."""
        return {pt: opening_names.translate(en, lang) for pt, en in self.english.items()}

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
        self.book_dir = book_dir
        self.choice = book_dir / "ativo.txt"  # o livro escolhido na interface
        self.scan()

    def scan(self) -> None:
        """Lê a pasta de novo, para achar livros colocados com o programa aberto."""
        self.books: List[Path] = sorted(self.book_dir.glob("*.bin"))
        by_name = {p.name.lower(): p for p in self.books}
        try:
            chosen = self.choice.read_text(encoding="utf-8").strip().lower()
        except (OSError, ValueError):
            chosen = ""
        self.active_book: Optional[Path] = next(
            (by_name[n] for n in (chosen, "komodo.bin", "rodent.bin", "gm2001.bin") if n in by_name),
            self.books[0] if self.books else None,
        )

    def add(self, name: str, data: bytes) -> bool:
        """Guarda um livro novo e passa a usá-lo. Falso se não for um livro Polyglot."""
        # Lances de 16 bytes, em ordem de posição. Livros conhecidos têm um ou outro fora
        # do lugar (o rodent.bin tem um), então poucos são aceitos e postos em ordem.
        rows = [data[i:i + 16] for i in range(0, len(data), 16)]
        astray = sum(a[:8] > b[:8] for a, b in zip(rows, rows[1:]))
        if not data or len(data) % 16 or astray > len(rows) // 1000:
            return False
        if astray:
            data = b"".join(sorted(rows, key=lambda row: row[:8]))
        self.book_dir.mkdir(parents=True, exist_ok=True)
        partial = self.book_dir / "novo.tmp"
        partial.write_bytes(data)
        partial.replace(self.book_dir / name)
        self.scan()
        return self.set_active(name)

    def list_books(self) -> List[Dict[str, Any]]:
        return [{"name": p.name, "active": p == self.active_book} for p in self.books]

    def set_active(self, name: str) -> bool:
        for p in self.books:
            if p.name.lower() == name.lower():
                self.active_book = p
                self.choice.write_text(p.name, encoding="utf-8")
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
