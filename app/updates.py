"""Pergunta ao GitHub se já existe uma versão mais nova. Só avisa: quem baixa é a pessoa."""
from __future__ import annotations

import json
import re
import threading
import time
from typing import Any, Dict, Optional, Tuple

from app import installer
from app.paths import FROZEN

LATEST = "https://api.github.com/repos/xToshiro/chess-coach/releases/latest"
FRESH = 24 * 3600
RETRY = 3600  # sem internet, espera antes de perguntar de novo
_lock = threading.Lock()
_found: Tuple[float, Optional[str]] = (0, None)  # até quando vale, e a versão publicada


def number(version: str) -> Tuple[int, ...]:
    """"v2.10.0" vira (2, 10, 0); vazio se não for uma versão."""
    m = re.fullmatch(r"v?(\d{1,4})\.(\d{1,4})\.(\d{1,4})", version)
    return tuple(map(int, m.groups())) if m else ()


def latest() -> Optional[str]:
    """A última versão publicada, ou None se não deu para saber."""
    try:
        with installer.open_url(LATEST, timeout=8) as res:
            data = json.loads(res.read(1 << 20))
        found = number(str(data["tag_name"]))
        # O executável entra na página um pouco depois da versão.
        if not found or FROZEN and not any(a["name"] == "ChessCoach.exe" for a in data["assets"]):
            return None
        return ".".join(map(str, found))
    except (OSError, ValueError, KeyError, TypeError):
        return None


def check(current: str, now: bool = False) -> Dict[str, Any]:
    global _found
    with _lock:
        if now or time.monotonic() >= _found[0]:
            version = latest()
            _found = (time.monotonic() + (FRESH if version else RETRY), version)
        version = _found[1]
    return {"current": current, "latest": version, "newer": bool(version) and number(version) > number(current), "exe": FROZEN}
