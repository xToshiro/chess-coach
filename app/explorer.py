"""Partidas de mestres por posição, da base aberta do Lichess.

Procura primeiro no que já está no computador: as posições que vêm com o programa (feitas com
scripts/build_masters.py) e as que alguém já visitou. Só o resto é pedido ao Lichess, que recebe
apenas a sequência de lances do tabuleiro.
"""
from __future__ import annotations

import json
import sqlite3
import threading
import time
import urllib.error
from contextlib import closing
from pathlib import Path
from typing import Any, Dict, List, Optional

import chess

from app import online
from app.paths import CACHE_DIR

URL = "https://explorer.lichess.org/masters?moves=15&topGames=6&play="
PACK_PATH = Path(__file__).resolve().parent / "data" / "masters.json"
SAVED_PATH = CACHE_DIR / "mestres.db"
FRESH = 90 * 24 * 3600  # depois disso, pergunta de novo se houver internet
_pack: Optional[Dict[str, Any]] = None
_lock = threading.Lock()  # o Lichess pede uma consulta por vez


def pack() -> Dict[str, Any]:
    global _pack
    if _pack is None:
        _pack = json.loads(PACK_PATH.read_text(encoding="utf-8")) if PACK_PATH.exists() else {}
    return _pack


def compact(raw: Dict[str, Any]) -> List[Any]:
    """A resposta do Lichess em listas curtas: totais, lances e partidas. Falha se vier fora do formato."""
    return [
        [int(raw[k]) for k in ("white", "draws", "black")],
        [[str(m["uci"]), int(m["averageRating"]), int(m["white"]), int(m["draws"]), int(m["black"])] for m in raw["moves"]],
        [[str(g["id"]), str(g["white"]["name"]), int(g["white"]["rating"]), str(g["black"]["name"]), int(g["black"]["rating"]),
          {"white": 1, "black": -1}.get(g["winner"], 0), int(g["year"])] for g in raw["topGames"]],
    ]


def expand(board: chess.Board, data: List[Any]) -> Dict[str, Any]:
    def count(white: int, draws: int, black: int) -> Dict[str, int]:
        return {"white": white, "draws": draws, "black": black, "total": white + draws + black}

    totals, moves, games = data
    return {
        **count(*totals),
        "moves": [{"uci": uci, "san": board.san(chess.Move.from_uci(uci)), "rating": rating, **count(*n)}
                  for uci, rating, *n in moves],
        "games": [{"id": i, "white": {"name": w, "rating": wr}, "black": {"name": b, "rating": br},
                   "winner": {1: "white", -1: "black"}.get(won), "year": year} for i, w, wr, b, br, won, year in games],
    }


def _db() -> sqlite3.Connection:
    SAVED_PATH.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(SAVED_PATH, timeout=5)
    db.execute("CREATE TABLE IF NOT EXISTS masters (epd TEXT PRIMARY KEY, saved INTEGER, data TEXT)")
    return db


def _load(epd: str) -> Any:
    try:
        with closing(_db()) as db:
            row = db.execute("SELECT saved, data FROM masters WHERE epd = ?", (epd,)).fetchone()
        return (row[0], json.loads(row[1])) if row else (0, None)
    except (sqlite3.Error, OSError, ValueError):  # um arquivo estragado não impede a consulta
        return 0, None


def _save(epd: str, data: List[Any]) -> None:
    try:
        with closing(_db()) as db, db:
            db.execute("REPLACE INTO masters VALUES (?, ?, ?)", (epd, int(time.time()), json.dumps(data, ensure_ascii=False)))
    except (sqlite3.Error, OSError):
        pass


def fetch(moves: List[str]) -> List[Any]:
    try:
        return compact(json.loads(online._open(URL + ",".join(moves), "application/json")))
    except urllib.error.HTTPError as exc:
        if exc.code == 429:
            raise online.OnlineError("O Lichess pediu uma pausa. Espere um minuto e tente de novo.")
        raise online.OnlineError("O Lichess respondeu com erro. Tente mais tarde.")
    except OSError:
        raise online.OnlineError("Esta posição ainda não está guardada neste computador, e não consegui falar com o Lichess. Confira sua internet.")
    except (ValueError, KeyError, TypeError):
        raise online.OnlineError("Não entendi a resposta do Lichess.")


def masters(board: chess.Board) -> Dict[str, Any]:
    """Totais, lances e partidas da posição. `board` traz os lances desde o começo da partida."""
    epd = board.epd()
    data = pack().get(epd)
    if data is None:
        with _lock:
            saved, data = _load(epd)
            if data is None or time.time() - saved > FRESH:
                try:
                    data = fetch([m.uci() for m in board.move_stack])
                    _save(epd, data)
                except online.OnlineError:
                    if data is None:
                        raise
    return expand(board, data)
