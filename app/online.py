"""Busca partidas públicas no Lichess e no chess.com, pelas APIs abertas dos dois.

Só o nome de usuário digitado é enviado, e só para o site escolhido.
"""
from __future__ import annotations

import json
import re
import ssl
import urllib.error
import urllib.request
from datetime import datetime
from typing import Any, Dict, List

SITES = {"lichess": "Lichess", "chesscom": "chess.com"}
URLS = {"lichess": "https://lichess.org/", "chesscom": "https://www.chess.com/"}
NAME = re.compile(r"^[A-Za-z0-9_-]{2,30}$")
LIMIT = 30
MAX_BYTES = 40_000_000

SPEEDS = {"ultraBullet": "Bullet", "bullet": "Bullet", "blitz": "Blitz", "rapid": "Rápida", "classical": "Clássica",
          "correspondence": "Por correspondência", "daily": "Por correspondência"}
REASONS = {
    "mate": "xeque-mate", "resign": "desistência", "outoftime": "tempo", "timeout": "abandono",  # Lichess
    "checkmated": "xeque-mate", "resigned": "desistência", "timeout_": "tempo", "abandoned": "abandono",  # chess.com
}


class OnlineError(Exception):
    """Falha que o usuário pode entender e, em geral, resolver."""


def _open(url: str, accept: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": "ChessCoach", "Accept": accept})
    try:
        res = urllib.request.urlopen(request, timeout=25)
    except urllib.error.URLError as exc:
        if not isinstance(getattr(exc, "reason", None), ssl.SSLError):
            raise
        # O Python do python.org no macOS vem sem certificados; usa os que acompanham o pip.
        try:
            from pip._vendor import certifi
        except ImportError:
            raise exc
        res = urllib.request.urlopen(request, timeout=25, context=ssl.create_default_context(cafile=certifi.where()))
    with res:
        data = res.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise OnlineError("O site mandou dados demais. Tente de novo mais tarde.")
    return data


def fetch(site: str, name: str) -> List[Dict[str, Any]]:
    """As partidas mais recentes, da mais nova para a mais antiga."""
    if site not in SITES:
        raise OnlineError("Site desconhecido.")
    if not NAME.match(name):
        raise OnlineError("Confira o nome de usuário: só letras, números, hífen e sublinhado.")
    try:
        games = _lichess(name) if site == "lichess" else _chesscom(name)
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            raise OnlineError(f"Não encontrei esse usuário no {SITES[site]}.")
        if exc.code == 429:
            raise OnlineError(f"O {SITES[site]} pediu uma pausa. Espere um minuto e tente de novo.")
        raise OnlineError(f"O {SITES[site]} respondeu com erro ({exc.code}). Tente mais tarde.")
    except (OSError, urllib.error.URLError):
        raise OnlineError(f"Não consegui falar com o {SITES[site]}. Confira sua internet.")
    except (ValueError, KeyError, TypeError, AttributeError):
        raise OnlineError(f"Não entendi a resposta do {SITES[site]}.")
    return games[:LIMIT]


def _game(url, me, white, black, winner, reason, seconds, speed, pgn) -> Dict[str, Any]:
    return {
        "url": url,
        "color": "white" if white.lower() == me.lower() else "black",
        "white": white,
        "black": black,
        "winner": winner,
        "reason": reason if winner else "acordo ou regra",
        "played_at": datetime.fromtimestamp(seconds).isoformat(timespec="seconds"),
        "speed": SPEEDS.get(speed, "Partida"),
        "pgn": pgn,
    }


def _lichess(name: str) -> List[Dict[str, Any]]:
    kinds = "ultraBullet,bullet,blitz,rapid,classical,correspondence,chess960"
    raw = _open(
        f"https://lichess.org/api/games/user/{name}?max={LIMIT}&perfType={kinds}&finished=true&pgnInJson=true&clocks=false",
        "application/x-ndjson",
    )

    def who(player: Dict[str, Any]) -> str:
        if player.get("aiLevel"):
            return f"Stockfish nível {player['aiLevel']}"
        return (player.get("user") or {}).get("name") or "Anônimo"

    out = []
    for line in raw.decode("utf-8").splitlines():
        if not line.strip():
            continue
        g = json.loads(line)
        if not g.get("moves") or g.get("variant") not in ("standard", "chess960"):
            continue
        out.append(_game(f"https://lichess.org/{g['id']}", name, who(g["players"]["white"]), who(g["players"]["black"]),
                         g.get("winner"), REASONS.get(g["status"], "decisão do site"), g["createdAt"] / 1000,
                         g["speed"], g["pgn"]))
    return out


def _chesscom(name: str) -> List[Dict[str, Any]]:
    base = f"https://api.chess.com/pub/player/{name.lower()}/games/"
    months = json.loads(_open(base + "archives", "application/json"))["archives"]
    out: List[Dict[str, Any]] = []
    for month in reversed(months[-6:]):
        if not re.match(re.escape(base) + r"\d{4}/\d{2}$", month):
            continue
        for g in reversed(json.loads(_open(month, "application/json"))["games"]):
            if g.get("rules") not in ("chess", "chess960") or not g.get("pgn"):
                continue
            white, black = g["white"], g["black"]
            winner = "white" if white["result"] == "win" else "black" if black["result"] == "win" else None
            lost = (black if winner == "white" else white)["result"]
            out.append(_game(g["url"], name, white["username"], black["username"], winner,
                             REASONS.get("timeout_" if lost == "timeout" else lost, "decisão do site"),
                             g["end_time"], g["time_class"], g["pgn"]))
            if len(out) >= LIMIT:
                return out
    return out
