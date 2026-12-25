"""Pergunta ao GitHub se já existe uma versão mais nova. Só avisa: quem baixa é a pessoa."""
from __future__ import annotations

import json
import re
import threading
import time
from typing import Any, Dict, Optional, Tuple

from app import installer, prefs
from app.paths import FROZEN, INSTALL, STORE

LATEST = "https://api.github.com/repos/xToshiro/chess-coach/releases/latest"
FRESH = 24 * 3600
RETRY = 3600  # sem internet, espera antes de perguntar de novo
_lock = threading.Lock()
_found: Tuple[float, Optional[str]] = (0, None)  # até quando vale, e a versão publicada


def number(version: str) -> Tuple[int, ...]:
    """"v2.10.0" vira (2, 10, 0); vazio se não for uma versão."""
    m = re.fullmatch(r"v?(\d{1,4})\.(\d{1,4})\.(\d{1,4})", version)
    return tuple(map(int, m.groups())) if m else ()


def latest(current: str) -> Optional[str]:
    """A última versão publicada, ou None se não deu para saber."""
    try:
        with installer.open_url(LATEST, timeout=8) as res:
            data = json.loads(res.read(1 << 20))
        found = number(str(data["tag_name"]))
        if not found:
            return None
        # Os arquivos entram na página um pouco depois da versão.
        file = "ChessCoachSetup.exe" if INSTALL else "ChessCoach.exe"
        if FROZEN and found > number(current) and not any(a["name"] == file for a in data["assets"]):
            return current
        return ".".join(map(str, found))
    except (OSError, ValueError, KeyError, TypeError):
        return None


def check(current: str, now: bool = False) -> Dict[str, Any]:
    """Com o aviso desligado, só pergunta quando a pessoa pede (`now`)."""
    global _found
    if STORE:
        return {"current": current, "latest": None, "newer": False, "kind": "store"}
    kind = "installed" if INSTALL else "exe" if FROZEN else "source"
    if not now and not prefs.get("updates"):
        return {"current": current, "latest": None, "newer": False, "kind": kind}
    with _lock:
        if now or time.monotonic() >= _found[0]:
            version = latest(current)
            _found = (time.monotonic() + (FRESH if version else RETRY), version)
        version = _found[1]
    return {"current": current, "latest": version, "newer": bool(version) and number(version) > number(current), "kind": kind}
