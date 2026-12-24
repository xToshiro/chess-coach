"""Gera o executável em dist/, sem exigir Python de quem for usar.

Uso: pip install -r requirements.txt pyinstaller && python scripts/build_exe.py
Cada sistema gera o seu: rode no Windows, no Linux ou no macOS.
"""
import os
import tempfile
from pathlib import Path

import PyInstaller.__main__

ROOT = Path(__file__).resolve().parent.parent
# Fora do projeto: o OneDrive trava os arquivos temporários da compilação.
WORK = tempfile.mkdtemp(prefix="chess-coach-")
DATA = ["app/static", "app/data", "books/eco"]

PyInstaller.__main__.run([
    str(ROOT / "iniciar.py"),
    "--onefile", "--noconfirm", "--console", "--name", "ChessCoach",
    "--paths", str(ROOT),
    "--distpath", str(ROOT / "dist"), "--workpath", WORK, "--specpath", WORK,
    "--icon", str(ROOT / "scripts" / "icon.ico") if os.name == "nt" else "NONE",
    "--collect-submodules", "uvicorn",
    *[arg for d in DATA for arg in ("--add-data", f"{ROOT / d}{os.pathsep}{d}")],
])
