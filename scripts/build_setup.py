"""Gera o instalador do Windows em dist/, a partir do executável já pronto.

Uso: python scripts/build_exe.py && python scripts/build_setup.py
Exige o Inno Setup 6 (https://jrsoftware.org/isinfo.php).
"""
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from app.version import VERSION  # noqa: E402

PLACES = [
    Path(os.environ.get("ProgramFiles(x86)", "")) / "Inno Setup 6",
    Path(os.environ.get("ProgramFiles", "")) / "Inno Setup 6",
    Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Inno Setup 6",
]
compiler = next((p / "ISCC.exe" for p in PLACES if (p / "ISCC.exe").exists()), None)
if not compiler:
    sys.exit("Instale o Inno Setup 6: https://jrsoftware.org/isdl.php")
if not (ROOT / "dist" / "ChessCoach" / "ChessCoach.exe").exists():
    sys.exit("Gere antes o executável: python scripts/build_exe.py")
sys.exit(subprocess.call([str(compiler), "/Qp", f"/DVersion={VERSION}", str(ROOT / "scripts" / "installer" / "setup.iss")]))
