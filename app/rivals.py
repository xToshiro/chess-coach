"""Outros motores para enfrentar, baixados da página oficial de cada um quando o usuário pede."""
from __future__ import annotations

import os
import platform
from pathlib import Path
from typing import Any, Callable, Dict, Optional, Tuple

from app.engine import EngineManager, EngineMissing
from app.installer import EngineSetup
from app.paths import ENGINE_DIR, STORE

_RECKLESS = "https://github.com/codedeliveryservice/Reckless/releases/download/v0.9.0/reckless-"
_PLENTY = "https://github.com/Yoshie2000/PlentyChess/releases/download/b-v8.0.0/PlentyChess-8.0.0-"
_BERSERK = "https://github.com/jhonnold/berserk/releases/download/14/berserk-14-"
# "files": (sistema, processador) -> endereço, SHA-256 publicado com ele e tamanho em MB.
# São as versões que rodam em qualquer processador, um pouco mais lentas que as específicas.
RIVALS: Dict[str, Dict[str, Any]] = {
    "reckless": {"license": "AGPL-3.0", "home": "https://github.com/codedeliveryservice/Reckless", "files": {
        ("Windows", "x64"): (_RECKLESS + "windows-generic.exe", "26f4eb1382fb1b3fff5fa599545ec38a9e6375bf48df3f3038b7cb5a7e685c34", 62),
        ("Linux", "x64"): (_RECKLESS + "linux-generic", "a165c726227593a0364e4d52d9a5a635f1b6e2481d559f043b4563957fda8685", 62),
        ("Darwin", "arm64"): (_RECKLESS + "macos", "b50eeea3519e7da0e583a255d9d9f86096c513384818e7f01b983c14026a6a0b", 62)}},
    "plentychess": {"license": "GPL-3.0", "home": "https://github.com/Yoshie2000/PlentyChess", "files": {
        ("Windows", "x64"): (_PLENTY + "windows-generic.exe", "a29fb8be1edb4bc961290bda03d06acc38a4ed35c2cf9ab235c7c8db0da38ad6", 53),
        ("Linux", "x64"): (_PLENTY + "linux-generic", "60e552dfc6274f5bbf1ada171f721ec5e7c08019a031844c542d4e12c91f6f64", 51),
        ("Linux", "arm64"): (_PLENTY + "linux-neon", "8d996c32ea3252c0cb46e336b7a1d9cd0ce5a8888ed6f91a027bda66e271e814", 51),
        ("Darwin", "arm64"): (_PLENTY + "macos-neon", "50c626206b8cff74c11c830bf583560abb96f9ea6b3f0a3c490f98dc46770b21", 51)}},
    "berserk": {"license": "GPL-3.0", "home": "https://github.com/jhonnold/berserk", "files": {
        ("Windows", "x64"): (_BERSERK + "x86-64.exe", "84572e3f3c8fb345aebdc63a7658508edce16a6b5d4d144e5bd3d1bfdb909dbe", 25)}},
}
ERRORS = {
    "network": "Não foi possível baixar o motor. Confira a internet e tente de novo.",
    "corrupt": "O arquivo do motor chegou corrompido. Tente de novo.",
    "disk": "Não foi possível salvar o motor. Confira o espaço em disco e tente de novo.",
    "start": "Este motor não abriu neste computador.",
}


class RivalSetup(EngineSetup):
    errors = ERRORS

    def __init__(self, key: str, file: Tuple[str, str, int]) -> None:
        self.url, self.digest, self.size = file
        super().__init__(EngineManager(self.find))
        self.target = ENGINE_DIR / "outros" / (key + (".exe" if os.name == "nt" else ""))

    def find(self) -> Path:
        if not self.target.is_file():
            raise EngineMissing(str(self.target))
        return self.target

    @property
    def installed(self) -> bool:
        return self.target.is_file() and self.status in ("idle", "ready")

    def view(self) -> Dict[str, Any]:
        return {**super().view(), "installed": self.installed, "size": self.size}

    def _run(self) -> None:
        super()._run()
        if self.error == "start":  # não serve aqui; sem o arquivo, a tela volta a oferecer o download
            self.target.unlink(missing_ok=True)

    def source(self) -> Tuple[str, str]:
        return self.url, self.digest

    def binary(self, url: str, data: bytes) -> bytes:
        return data


def _for_this_computer() -> Dict[str, RivalSetup]:
    if STORE:
        return {}
    arch = "arm64" if platform.machine().lower() in ("arm64", "aarch64") else "x64"
    files = {k: r["files"].get((platform.system(), arch)) for k, r in RIVALS.items()}
    return {k: RivalSetup(k, f) for k, f in files.items() if f}


setups = _for_this_computer()


def installed(bot: Dict[str, Any]) -> bool:
    setup: Optional[RivalSetup] = setups.get(bot.get("engine", ""))
    return "engine" not in bot or bool(setup and setup.installed)


def close() -> None:
    for s in setups.values():
        s.engine.close()
