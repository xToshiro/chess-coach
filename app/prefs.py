"""Preferências desta conta no computador: avisar de versão nova e copiar para o OneDrive.

O instalador dá o valor inicial. O que a pessoa muda no programa vale mais, até ela escolher
outra coisa ao instalar de novo.
"""
from __future__ import annotations

import json
import os
import re
import platform
import shutil
import threading
import time
import zipfile
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional

from app import paths

DEFAULTS = {"updates": True, "backup": False}
KEEP = 7  # cópias, uma por dia de uso
EVERY = 30 * 60
_lock = threading.Lock()


def initial(key: str) -> bool:
    value = paths.INSTALL.get(key)
    return value if isinstance(value, bool) else DEFAULTS[key]


def get(key: str) -> bool:
    mine = paths.read_json(paths.CONFIG_PATH).get(key)
    if isinstance(mine, dict) and mine.get("initial") == initial(key) and isinstance(mine.get("value"), bool):
        return mine["value"]
    return initial(key)


def _save(**changes: Any) -> None:
    with _lock:
        data = {**paths.read_json(paths.CONFIG_PATH), **changes}
        paths.CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
        tmp = paths.CONFIG_PATH.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, paths.CONFIG_PATH)


def put(key: str, value: bool) -> None:
    _save(**{key: {"value": value, "initial": initial(key)}})


PORT = 8765
# Portas que os navegadores se recusam a abrir.
UNSAFE = {1719, 1720, 1723, 2049, 3659, 4045, 4190, 5060, 5061, 6000, 6566, 6665, 6666, 6667, 6668, 6669, 6679, 6697, 10080}


def port() -> int:
    """A porta que o programa tenta primeiro ao abrir (iniciar.py)."""
    value = paths.read_json(paths.CONFIG_PATH).get("port")
    return value if type(value) is int and 1024 <= value <= 65535 else PORT


def put_port(value: int) -> None:
    _save(port=value)


# --- Cópia no OneDrive -----------------------------------------------------------


def onedrive() -> Optional[Path]:
    for name in ("OneDrive", "OneDriveConsumer", "OneDriveCommercial"):
        path = os.environ.get(name)
        if path and Path(path).is_dir():
            return Path(path)
    return None


def synced() -> bool:
    """Os dados já estão dentro do OneDrive, então a cópia não faz falta."""
    drive = onedrive()
    return bool(drive) and drive.resolve() in paths.DATA_DIR.resolve().parents


def _machine() -> str:
    return re.sub(r"[^\w-]", "", platform.node()) or "computador"


def copies() -> list:
    """As cópias deste computador, da mais antiga para a mais nova."""
    drive = onedrive()
    if not drive:
        return []
    return sorted((drive / "Chess Coach" / "backup").glob(f"chess-coach-{_machine()}-????-??-??.zip"))


def backup() -> Optional[Path]:
    """Grava a cópia do dia, se algo mudou desde a última. As mais antigas saem."""
    drive = onedrive()
    if not drive or synced() or not paths.has_data(paths.DATA_DIR):
        return None
    files = [p for p in paths.DATA_DIR.rglob("*") if p.is_file() and p.suffix != ".tmp" and not p.name.startswith("mestres.db")]
    old = copies()
    if old and old[-1].stat().st_mtime >= max(p.stat().st_mtime for p in files):
        return None
    folder = drive / "Chess Coach" / "backup"
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / f"chess-coach-{_machine()}-{datetime.now():%Y-%m-%d}.zip"
    partial = target.with_suffix(".tmp")
    with zipfile.ZipFile(partial, "w", zipfile.ZIP_DEFLATED) as pack:
        for p in files:
            pack.write(p, p.relative_to(paths.DATA_DIR))
    shutil.move(str(partial), str(target))
    for extra in copies()[:-KEEP]:
        extra.unlink()
    return target


def watch() -> None:
    """Enquanto o programa está aberto, mantém a cópia em dia."""
    def run() -> None:
        while True:
            if get("backup"):
                try:
                    backup()
                except (OSError, ValueError):  # o OneDrive pode estar com o arquivo; fica para a próxima
                    pass
            time.sleep(EVERY)

    if paths.INSTALL:
        try:
            _save(data=str(paths.DATA_DIR))  # se a pasta mudar ao instalar de novo, o treino vai junto
        except OSError:
            pass
    threading.Thread(target=run, daemon=True).start()


def view() -> Dict[str, Any]:
    drive, done = onedrive(), copies()
    return {
        "store": paths.STORE, "port": port(), "updates": get("updates"), "backup": get("backup"), "folder": str(paths.DATA_DIR),
        "blocked": str(paths.BLOCKED_DIR) if paths.BLOCKED_DIR else None,
        "onedrive": str(drive / "Chess Coach" / "backup") if drive else None, "synced": synced(),
        "last": datetime.fromtimestamp(done[-1].stat().st_mtime).isoformat(timespec="minutes") if done else None,
    }
