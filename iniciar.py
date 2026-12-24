"""Instala o que faltar e abre o Chess Coach no navegador.

Na primeira vez cria um ambiente Python isolado em ~/.chess-coach e baixa o Stockfish oficial.
Nas seguintes, só abre o programa. Uso: python iniciar.py [--sem-navegador]
"""
import hashlib
import io
import os
import platform
import socket
import ssl
import subprocess
import sys
import tarfile
import threading
import time
import urllib.error
import urllib.request
import webbrowser
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
# Fora do projeto: o ambiente só serve para a máquina que o criou, e a pasta do projeto
# pode ser copiada ou sincronizada (OneDrive, Dropbox) com outras.
VENV = Path.home() / ".chess-coach" / "venv"
FROZEN = bool(getattr(sys, "frozen", False))
REQUIREMENTS = ROOT / "requirements.txt"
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


def venv_python():
    return VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def python_works(code):
    if FROZEN:  # o executável já traz o Python e as dependências
        try:
            exec(code, {})
            return True
        except Exception:
            return False
    try:
        return subprocess.run(
            [str(venv_python()), "-c", code], cwd=str(ROOT),
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=120,
        ).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def install_packages():
    if FROZEN:
        return
    stamp = VENV / "instalado.txt"
    wanted = REQUIREMENTS.read_text(encoding="utf-8")
    # Testa de verdade: o ambiente quebra se o Python que o criou for removido ou atualizado.
    if (stamp.exists() and stamp.read_text(encoding="utf-8") == wanted
            and python_works("import chess, fastapi, pydantic, uvicorn")):
        return
    print("Preparando o ambiente (só na primeira vez)...", flush=True)
    try:
        subprocess.run([sys.executable, "-m", "venv", "--clear", str(VENV)], check=True)
    except subprocess.CalledProcessError:
        hint = ("\nNo Debian e no Ubuntu, instale o que falta com: sudo apt install python3-venv"
                if platform.system() == "Linux" else "")
        sys.exit(f"Não foi possível criar o ambiente Python em {VENV}.{hint}")
    subprocess.run(
        [str(venv_python()), "-m", "pip", "install", "--quiet", "--disable-pip-version-check",
         "-r", str(REQUIREMENTS)],
        check=True,
    )
    stamp.write_text(wanted, encoding="utf-8")


def engine_ready():
    # Abre o motor: um executável de outro sistema ou processador existe, mas não roda.
    return python_works(
        "from app.engine import EngineManager; m = EngineManager(); m._running(); m.close()"
    )


def open_url(url):
    try:
        return urllib.request.urlopen(url, timeout=60)
    except urllib.error.URLError as exc:
        if FROZEN or not isinstance(exc.reason, ssl.SSLError):
            raise
    # O Python do python.org no macOS vem sem certificados; usa os que acompanham o pip.
    cafile = subprocess.run(
        [str(venv_python()), "-c", "from pip._vendor import certifi; print(certifi.where())"],
        check=True, stdout=subprocess.PIPE, universal_newlines=True,
    ).stdout.strip()
    return urllib.request.urlopen(url, timeout=60, context=ssl.create_default_context(cafile=cafile))


def is_engine(name):
    base = name.replace("\\", "/").rsplit("/", 1)[-1]
    return base.endswith(".exe") if os.name == "nt" else base.startswith("stockfish") and "." not in base


def download_engine():
    arch = "arm64" if platform.machine().lower() in ("arm64", "aarch64") else "x64"
    build = BUILDS.get((platform.system(), arch))
    if not build:
        sys.exit("Instale o Stockfish pelo seu sistema (ou defina STOCKFISH_PATH) e rode de novo.")
    name, digest = build
    data = bytearray()
    with open_url(RELEASE + name) as res:
        total = int(res.headers.get("Content-Length") or 0)
        while True:
            chunk = res.read(1 << 20)
            if not chunk:
                break
            data += chunk
            if total:
                print(f"\rBaixando o Stockfish: {len(data) * 100 // total}%", end="", flush=True)
    print()
    if hashlib.sha256(data).hexdigest() != digest:
        sys.exit("O arquivo do Stockfish chegou corrompido. Rode de novo para baixar outra vez.")

    # Extrai só o executável, com nome fixo, ignorando os caminhos do arquivo compactado.
    if name.endswith(".zip"):
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            binary = z.read(next(n for n in z.namelist() if is_engine(n)))
    else:
        with tarfile.open(fileobj=io.BytesIO(data)) as t:
            binary = t.extractfile(next(m for m in t if m.isfile() and is_engine(m.name))).read()
    from app.paths import ENGINE_DIR

    folder = ENGINE_DIR / "stockfish"
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / ("stockfish.exe" if os.name == "nt" else "stockfish")
    partial = target.with_name("baixando.tmp")
    partial.write_bytes(binary)
    partial.chmod(0o755)
    partial.replace(target)


def running(port):
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/users", timeout=3) as res:
            return b'"users"' in res.read()
    except OSError:
        return False


def pick_port():
    free = None
    for port in range(8765, 8785):
        with socket.socket() as s:
            try:
                s.bind(("127.0.0.1", port))
                free = free or port
            except OSError:
                if running(port):
                    return -port  # o programa já está aberto
    if free:
        return free
    sys.exit("Nenhuma porta livre entre 8765 e 8784.")


def main():
    if sys.version_info < (3, 9):
        sys.exit("É preciso Python 3.9 ou mais novo: https://www.python.org/downloads/")
    show = "--sem-navegador" not in sys.argv
    port = pick_port()
    url = f"http://127.0.0.1:{abs(port)}"
    if port < 0:
        print(f"O Chess Coach já está aberto em {url}")
        if show:
            webbrowser.open(url)
        return
    try:
        install_packages()
        if not engine_ready():
            download_engine()
            if not engine_ready():
                sys.exit("O Stockfish não abriu nesta máquina. Instale-o pelo seu sistema e defina "
                         "STOCKFISH_PATH com o caminho do executável.")
    except (subprocess.CalledProcessError, OSError) as exc:
        sys.exit(f"A instalação parou: {exc}\nConfira a internet e rode de novo.")

    def open_when_ready():
        for _ in range(60):
            if running(port):
                print(f"\nChess Coach aberto em {url}\nPara encerrar, feche esta janela.", flush=True)
                if show:
                    webbrowser.open(url)
                return
            time.sleep(0.5)

    threading.Thread(target=open_when_ready, daemon=True).start()
    if FROZEN:
        import uvicorn
        from app.server import app

        uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning")
        return
    try:
        code = subprocess.call(
            [str(venv_python()), "-m", "uvicorn", "app.server:app", "--host", "127.0.0.1",
             "--port", str(port), "--log-level", "warning"],
            cwd=str(ROOT),
        )
    except KeyboardInterrupt:
        code = 0
    sys.exit(code)


if __name__ == "__main__":
    try:
        main()
    except SystemExit as exc:
        # Sem isto, a janela do executável fecharia antes de dar para ler o aviso.
        if FROZEN and exc.code:
            print(exc.code)
            input("Aperte Enter para fechar.")
        sys.exit(exc.code if not FROZEN else bool(exc.code))
