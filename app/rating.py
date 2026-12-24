"""Rating do usuário por modalidade, pelo sistema Glicko de Mark Glickman.

RD é a incerteza: começa alta, cai a cada partida e volta a subir com o tempo parado.
"""
from __future__ import annotations

import math
from datetime import date
from typing import Any, Dict, Optional

CATEGORIES = {
    "blitz": "Blitz",
    "rapid": "Rápida",
    "classical": "Longa",
    "untimed": "Sem relógio",
    "chess960": "Chess960",
    "puzzles": "Problemas",
}
RD_START, RD_MIN = 350.0, 45.0
PROVISIONAL = 110.0  # acima disso o número ainda é um palpite
# A incerteza volta de 60 a 350 em cerca de dois anos sem jogar.
GROWTH = (350.0**2 - 60.0**2) / 730
Q = math.log(10) / 400
HISTORY = 200
# Dificuldade de referência de cada nível de problema; escala própria, não calibrada.
PUZZLE_LEVELS = {1: 900, 2: 1200, 3: 1500, 4: 1800}


def category(clock: Optional[Dict[str, Any]], chess960: bool) -> str:
    if chess960:
        return "chess960"
    if not clock:
        return "untimed"
    expected = clock["initial"] + 40 * clock["inc"]  # duração prevista por jogador
    return "blitz" if expected < 480 else "rapid" if expected < 1500 else "classical"


def update(rating: float, rd: float, rival: float, rival_rd: float, score: float) -> tuple:
    g = 1 / math.sqrt(1 + 3 * Q**2 * rival_rd**2 / math.pi**2)
    expected = 1 / (1 + 10 ** (-g * (rating - rival) / 400))
    precision = 1 / rd**2 + Q**2 * g**2 * expected * (1 - expected)
    return rating + Q / precision * g * (score - expected), max(RD_MIN, math.sqrt(1 / precision))


def record(
    ratings: Dict[str, Any], key: str, start: float, rival: float, rival_rd: float, score: float, ref: str
) -> Dict[str, Any]:
    """Aplica um resultado em `ratings` e devolve a mudança."""
    today = date.today()
    r = ratings.setdefault(key, {"value": start, "rd": RD_START, "games": 0, "at": today.isoformat(), "history": []})
    idle = max(0, (today - date.fromisoformat(r["at"])).days)
    rd = min(RD_START, math.sqrt(r["rd"] ** 2 + GROWTH * idle))
    before = r["value"]
    value, rd = update(before, rd, rival, rival_rd, score)
    r.update(value=max(100.0, value), rd=rd, games=r["games"] + 1, at=today.isoformat())
    r["history"] = (r["history"] + [{"at": today.isoformat(), "value": round(r["value"]), "id": ref}])[-HISTORY:]
    return {
        "name": CATEGORIES[key],
        "before": round(before),
        "after": round(r["value"]),
        "provisional": rd > PROVISIONAL,
    }


def table(ratings: Dict[str, Any]) -> list:
    return [
        {
            "id": k,
            "name": name,
            "value": round(ratings[k]["value"]),
            "provisional": ratings[k]["rd"] > PROVISIONAL,
            "games": ratings[k]["games"],
            "history": [p["value"] for p in ratings[k]["history"]][-30:],
        }
        for k, name in CATEGORIES.items()
        if k in ratings
    ]
