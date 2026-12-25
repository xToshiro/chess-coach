"""Gera em dist/ o pacote da Microsoft Store (MSIX), com o Stockfish dentro.

Uso: python scripts/build_exe.py && python scripts/build_store.py
O pacote sai sem assinatura: quem assina é a loja. Exige o makeappx, do SDK do Windows; sem ele, a
pasta dist/store fica pronta para empacotar depois.
"""
import io
import json
import os
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from app import installer  # noqa: E402
from app.version import VERSION  # noqa: E402

DIST, HERE = ROOT / "dist", ROOT / "scripts" / "store"
FOLDER = DIST / "store"


def makeappx():
    kits = Path(os.environ.get("ProgramFiles(x86)", "")) / "Windows Kits" / "10" / "bin"
    return os.environ.get("MAKEAPPX") or shutil.which("makeappx") or next(
        (str(p) for p in sorted(kits.glob("10.*/x64/makeappx.exe"), reverse=True)), None)


def main():
    if not (DIST / "ChessCoach" / "ChessCoach.exe").exists():
        sys.exit("Gere antes o executável: python scripts/build_exe.py")
    shutil.rmtree(FOLDER, ignore_errors=True)
    shutil.copytree(DIST / "ChessCoach", FOLDER)
    shutil.copytree(HERE / "Assets", FOLDER / "Assets")
    shutil.copy(ROOT / "LICENSE", FOLDER / "LICENSE.txt")
    manifest = (HERE / "AppxManifest.xml").read_text(encoding="utf-8")
    (FOLDER / "AppxManifest.xml").write_text(
        manifest.replace('"{VERSION}"', f'"{VERSION}.0"').replace('"{ARCH}"', '"x64"'), encoding="utf-8")
    (FOLDER / "instalacao.json").write_text(
        json.dumps({"store": True, "data": "documents", "updates": False, "backup": False}), encoding="utf-8")

    name, digest = installer.BUILDS[("Windows", "x64")]
    data = installer.download(installer.RELEASE + name, digest, lambda _: None)
    engine = FOLDER / "engine"
    engine.mkdir()
    (engine / "stockfish.exe").write_bytes(installer.unpack(name, data))
    with zipfile.ZipFile(io.BytesIO(data)) as z:  # a GPL pede a licença junto do programa
        for item in z.namelist():
            if item.rsplit("/", 1)[-1] in ("Copying.txt", "AUTHORS"):
                (engine / item.rsplit("/", 1)[-1]).write_bytes(z.read(item))
    (engine / "SOURCE.txt").write_text(
        "Stockfish 19 (GPL-3.0), unmodified official build.\n"
        "Source code: https://github.com/official-stockfish/Stockfish/tree/sf_19\n", encoding="utf-8")

    tool = makeappx()
    if not tool:
        print("Pasta pronta em dist/store. Falta o makeappx, do SDK do Windows, para gerar o MSIX.")
        return
    sys.exit(subprocess.call([tool, "pack", "/o", "/h", "SHA256", "/d", str(FOLDER), "/p", str(DIST / f"MyChessCoach-{VERSION}.msix")]))


if __name__ == "__main__":
    main()
