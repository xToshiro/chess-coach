"""Persistência em arquivos JSON. Tudo fica na máquina do usuário."""
from __future__ import annotations

import json
import os
import re
import secrets
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.environ.get("CHESS_COACH_DATA") or BASE_DIR / "games")
SESSIONS_DIR = DATA_DIR / "sessions"
TRAINING_PATH = DATA_DIR / "training.json"
SESSIONS_DIR.mkdir(parents=True, exist_ok=True)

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


def _path(sid: str) -> Path:
    if not _ID.match(sid):
        raise KeyError(sid)
    return SESSIONS_DIR / f"{sid}.json"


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
        for path in SESSIONS_DIR.glob("*.json"):
            try:
                out.append(json.loads(path.read_text(encoding="utf-8")))
            except (OSError, ValueError):
                continue  # um arquivo corrompido não derruba o histórico
    return sorted(out, key=lambda s: s["updated_at"], reverse=True)


def load_training() -> Dict[str, Any]:
    data: Optional[Dict[str, Any]] = None
    if TRAINING_PATH.exists():
        data = json.loads(TRAINING_PATH.read_text(encoding="utf-8"))
    return {"profile": None, "mine": [], "progress": {}, "notes": {}, "ratings": {}, **(data or {})}


def save_training(data: Dict[str, Any]) -> None:
    write_text(TRAINING_PATH, json.dumps(data, ensure_ascii=False))
