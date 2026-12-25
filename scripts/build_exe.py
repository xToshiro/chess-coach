"""Gera o executável em dist/, sem exigir Python de quem for usar.

Uso: pip install -r requirements.txt pyinstaller && python scripts/build_exe.py
Cada sistema gera o seu: rode no Windows, no Linux ou no macOS.
"""
import os
import sys
import tempfile
from pathlib import Path

import PyInstaller.__main__

ROOT = Path(__file__).resolve().parent.parent
# Fora do projeto: o OneDrive trava os arquivos temporários da compilação.
WORK = tempfile.mkdtemp(prefix="chess-coach-")
sys.path.insert(0, str(ROOT))
from app.version import VERSION  # noqa: E402

DATA = ["app/static", "app/data", "books/eco"]

# Nome, versão e licença que o Windows mostra em Propriedades > Detalhes.
NUMBERS = tuple(map(int, VERSION.split("."))) + (0,)
FIELDS = {
    "CompanyName": "Jairo Ivo", "FileDescription": "Chess Coach", "FileVersion": VERSION,
    "InternalName": "ChessCoach", "LegalCopyright": "Jairo Ivo. GPL-3.0", "OriginalFilename": "ChessCoach.exe",
    "ProductName": "Chess Coach", "ProductVersion": VERSION,
}
INFO = Path(WORK) / "versao.txt"
INFO.write_text(f"""VSVersionInfo(
  ffi=FixedFileInfo(filevers={NUMBERS}, prodvers={NUMBERS}, mask=0x3f, flags=0, OS=0x40004, fileType=1, subtype=0, date=(0, 0)),
  kids=[StringFileInfo([StringTable('040904B0', [{", ".join(f"StringStruct({k!r}, {v!r})" for k, v in FIELDS.items())}])]),
        VarFileInfo([VarStruct('Translation', [1033, 1200])])])
""", encoding="utf-8")

PyInstaller.__main__.run([
    str(ROOT / "iniciar.py"),
    "--onefile", "--noconfirm", "--console", "--name", "ChessCoach",
    "--paths", str(ROOT),
    "--distpath", str(ROOT / "dist"), "--workpath", WORK, "--specpath", WORK,
    "--icon", str(ROOT / "scripts" / "icon.ico") if os.name == "nt" else "NONE",
    *(("--version-file", str(INFO)) if os.name == "nt" else ()),
    "--collect-submodules", "uvicorn",
    *[arg for d in DATA for arg in ("--add-data", f"{ROOT / d}{os.pathsep}{d}")],
])
