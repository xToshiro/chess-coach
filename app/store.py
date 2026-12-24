"""Persistência em arquivos JSON. Tudo fica nesta máquina, numa pasta por usuário.

O usuário inicial usa a própria pasta de dados, como nas versões sem usuários; os outros
ficam em usuarios/<id>. Quem está treinando é definido a cada requisição (ver server.py).
"""
from __future__ import annotations

import json
import os
import re
import secrets
import shutil
import threading
import time
from contextvars import ContextVar
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from app.paths import DATA_DIR

USERS_PATH = DATA_DIR / "users.json"
FIRST_USER = "principal"
GOALS = {"puzzles": 5, "openings": 1, "games": 1, "days": 5}  # por dia, e dias por semana
DATA_DIR.mkdir(parents=True, exist_ok=True)

# None: há mais de um usuário e ninguém foi escolhido ainda.
USER: ContextVar[Optional[str]] = ContextVar("user", default=FIRST_USER)


class NoUser(Exception):
    """Falta escolher quem vai treinar."""

LOCK = threading.RLock()
_ID = re.compile(r"^[0-9]{8}-[0-9]{6}-[0-9a-f]{6}$")


def now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def write_text(path: Path, text: str) -> None:
    """Grava de forma atômica. OneDrive e antivírus podem travar o arquivo por instantes."""
    tmp = path.with_name(f"{path.name}.{secrets.token_hex(3)}.tmp")
    tmp.write_text(text, encoding="utf-8")
    for attempt in range(8):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:
            if attempt == 7:
                tmp.unlink()
                raise
            time.sleep(0.05 * (attempt + 1))


def new_id() -> str:
    return f"{datetime.now():%Y%m%d-%H%M%S}-{secrets.token_hex(3)}"


# --- Usuários ------------------------------------------------------------------


def load_users() -> List[Dict[str, Any]]:
    try:
        return json.loads(USERS_PATH.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return [{"id": FIRST_USER, "name": "Jogador", "piece": "K"}]


def save_users(users: List[Dict[str, Any]]) -> None:
    write_text(USERS_PATH, json.dumps(users, ensure_ascii=False))


def pick_user(wanted: Optional[str]) -> Optional[str]:
    ids = [u["id"] for u in load_users()]
    return wanted if wanted in ids else ids[0] if len(ids) == 1 else None


def user_dir(uid: Optional[str] = None) -> Path:
    uid = uid or USER.get()
    if uid is None:
        raise NoUser
    return DATA_DIR if uid == FIRST_USER else DATA_DIR / "usuarios" / uid


def delete_user_data(uid: str) -> None:
    """Apaga só o treino do usuário; a pasta do inicial também guarda os outros."""
    base = user_dir(uid)
    if uid != FIRST_USER:
        shutil.rmtree(base, ignore_errors=True)
        return
    for path in [*(base / "sessions").glob("*.json"), base / "training.json"]:
        path.unlink(missing_ok=True)


# --- Sessões e treino do usuário atual -----------------------------------------


def _sessions_dir() -> Path:
    path = user_dir() / "sessions"
    path.mkdir(parents=True, exist_ok=True)
    return path


def _path(sid: str) -> Path:
    if not _ID.match(sid):
        raise KeyError(sid)
    return _sessions_dir() / f"{sid}.json"


def save_session(s: Dict[str, Any]) -> None:
    s["updated_at"] = now()
    with LOCK:
        write_text(_path(s["id"]), json.dumps(s, ensure_ascii=False))


def load_session(sid: str) -> Dict[str, Any]:
    try:
        return json.loads(_path(sid).read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise KeyError(sid)


def delete_session(sid: str) -> None:
    with LOCK:
        _path(sid).unlink()


def all_sessions() -> List[Dict[str, Any]]:
    out = []
    with LOCK:
        for path in _sessions_dir().glob("*.json"):
            try:
                out.append(json.loads(path.read_text(encoding="utf-8")))
            except (OSError, ValueError):
                continue  # um arquivo corrompido não derruba o histórico
    return sorted(out, key=lambda s: s["updated_at"], reverse=True)


def load_training() -> Dict[str, Any]:
    data: Optional[Dict[str, Any]] = None
    path = user_dir() / "training.json"
    if path.exists():
        data = json.loads(path.read_text(encoding="utf-8"))
    return {"profile": None, "mine": [], "progress": {}, "notes": {}, "ratings": {}, "goals": dict(GOALS), **(data or {})}


def save_training(data: Dict[str, Any]) -> None:
    path = user_dir() / "training.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    write_text(path, json.dumps(data, ensure_ascii=False))
