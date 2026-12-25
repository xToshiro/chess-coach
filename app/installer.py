"""Baixa o Stockfish oficial na primeira vez, enquanto a interface mostra o andamento."""
from __future__ import annotations

import hashlib
import io
import os
import platform
import ssl
import tarfile
import threading
import urllib.error
import urllib.request
import zipfile
from typing import Any, Callable, Dict, Tuple

from app.engine import EngineManager
from app.paths import ENGINE_DIR, FROZEN, STORE

RELEASE = "https://github.com/official-stockfish/Stockfish/releases/download/sf_19/"
# (sistema, processador) -> arquivo oficial e SHA-256 publicado com ele
BUILDS = {
    ("Windows", "x64"): (
        "stockfish-windows-x86-64-universal.zip",
        "3c8bf1f9ea66a09350a40df4f632288285ac206d99f33ab5842c408fc30b48a7",
    ),
    ("Windows", "arm64"): (
        "stockfish-windows-arm64-universal.zip",
        "8372ad3f0d7276deb2c70f801f541ec7db463219fc6d9c7592864e542aa4f401",
    ),
    ("Linux", "x64"): (
        "stockfish-linux-x86-64-universal.tar.gz",
        "9defc0d4e55d49c65a6d042f3e571a39fcea499ade6dbe741b53b8c65e03611f",
    ),
    ("Linux", "arm64"): (
        "stockfish-linux-arm64-universal.tar.gz",
        "fe26cfd1d9db4c8af3d21e24d9ff34cacb31c1f940085a7583da11796f2bac01",
    ),
    ("Darwin", "x64"): (
        "stockfish-macos-universal.tar.gz",
        "a1f0e3bcc5a6927a11fe6fc8e54a779754645f3c2bae2cf13420fd1957adaa77",
    ),
}
BUILDS[("Darwin", "arm64")] = BUILDS[("Darwin", "x64")]
ERRORS = {
    "system": "Não há um Stockfish pronto para este sistema. Instale-o e defina a variável STOCKFISH_PATH com o caminho dele.",
    "network": "Não foi possível baixar o Stockfish. Confira a internet e tente de novo.",
    "corrupt": "O arquivo do Stockfish chegou corrompido. Tente de novo.",
    "disk": "Não foi possível salvar o Stockfish. Confira o espaço em disco e tente de novo.",
    "start": "O Stockfish não abriu neste computador. Instale-o e defina a variável STOCKFISH_PATH com o caminho dele.",
}


class SetupError(Exception):
    """O argumento é uma chave de ERRORS."""


def open_url(url: str, timeout: int = 60) -> Any:
    try:
        return urllib.request.urlopen(url, timeout=timeout)
    except urllib.error.URLError as exc:
        if FROZEN or not isinstance(exc.reason, ssl.SSLError):
            raise
    # O Python do python.org no macOS vem sem certificados; usa os que acompanham o pip.
    from pip._vendor import certifi

    return urllib.request.urlopen(url, timeout=timeout, context=ssl.create_default_context(cafile=certifi.where()))


def download(url: str, digest: str, progress: Callable[[int], None]) -> bytes:
    """O arquivo inteiro, conferido pelo SHA-256. `progress` recebe de 0 a 99."""
    data = bytearray()
    with open_url(url) as res:
        total = int(res.headers.get("Content-Length") or 0)
        while chunk := res.read(1 << 18):
            data += chunk
            progress(min(99, len(data) * 100 // total) if total else 0)
    if hashlib.sha256(data).hexdigest() != digest:
        raise SetupError("corrupt")
    return bytes(data)


def is_engine(name: str) -> bool:
    base = name.replace("\\", "/").rsplit("/", 1)[-1]
    return base.endswith(".exe") if os.name == "nt" else base.startswith("stockfish") and "." not in base


def unpack(name: str, data: bytes) -> bytes:
    """Só o executável, ignorando os caminhos do arquivo compactado."""
    if name.endswith(".zip"):
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            return z.read(next(n for n in z.namelist() if is_engine(n)))
    with tarfile.open(fileobj=io.BytesIO(data)) as t:
        return t.extractfile(next(m for m in t if m.isfile() and is_engine(m.name))).read()


class EngineSetup:
    """Confere o motor e baixa se faltar. status: idle, checking, downloading, ready ou error."""

    errors = ERRORS

    def __init__(self, engine: EngineManager) -> None:
        self.engine = engine
        self.target = ENGINE_DIR / "stockfish" / ("stockfish.exe" if os.name == "nt" else "stockfish")
        self.lock = threading.Lock()
        self.status, self.percent, self.error = "idle", 0, ""

    def view(self) -> Dict[str, Any]:
        return {"status": self.status, "percent": self.percent, "error": self.errors.get(self.error, "")}

    def start(self) -> None:
        with self.lock:
            if self.status not in ("idle", "error"):
                return
            self.status, self.percent, self.error = "checking", 0, ""
        threading.Thread(target=self._run, daemon=True).start()

    def _run(self) -> None:
        try:
            # Abre o motor de verdade: um executável de outro sistema existe, mas não roda.
            if not self.engine.works():
                if STORE:
                    raise SetupError("start")
                self.status = "downloading"
                self._download()
                if not self.engine.works():
                    raise SetupError("start")
            self.status = "ready"
        except SetupError as exc:
            self.error, self.status = str(exc), "error"
        except Exception:  # sem isto, a tela esperaria para sempre
            self.error, self.status = "network", "error"

    def source(self) -> Tuple[str, str]:
        """Endereço e SHA-256 do arquivo para este computador."""
        arch = "arm64" if platform.machine().lower() in ("arm64", "aarch64") else "x64"
        build = BUILDS.get((platform.system(), arch))
        if not build:
            raise SetupError("system")
        return RELEASE + build[0], build[1]

    def binary(self, url: str, data: bytes) -> bytes:
        return unpack(url, data)

    def _download(self) -> None:
        url, digest = self.source()
        binary = self.binary(url, download(url, digest, lambda p: setattr(self, "percent", p)))
        try:
            self.target.parent.mkdir(parents=True, exist_ok=True)
            partial = self.target.with_name(self.target.stem + "-baixando.tmp")
            partial.write_bytes(binary)
            partial.chmod(0o755)
            partial.replace(self.target)
        except OSError:
            raise SetupError("disk")
