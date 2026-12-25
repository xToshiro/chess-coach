# Receita do PyInstaller, usada por scripts/build_exe.py.
# Uma análise gera dois programas: o avulso, num arquivo só, e uma pasta já extraída para o instalador.
# O avulso se extrai numa pasta temporária a cada abertura, o que alguns antivírus estranham.
import os

from PyInstaller.utils.hooks import collect_submodules

ROOT, INFO = os.environ["CC_ROOT"], os.environ["CC_INFO"]
WINDOWS = os.name == "nt"

a = Analysis(
    [os.path.join(ROOT, "iniciar.py")],
    pathex=[ROOT],
    datas=[(os.path.join(ROOT, d), d) for d in ("app/static", "app/data", "books/eco")],
    hiddenimports=collect_submodules("uvicorn"),
    # Instaladores do Python: só servem a quem roda pelo código, e baixar programas levanta suspeita.
    excludes=["pip", "setuptools", "pkg_resources", "_distutils_hack", "ensurepip", "venv"],
)
pyz = PYZ(a.pure)
look = dict(
    name="ChessCoach", console=not WINDOWS,  # no Windows, app/window.py mostra que está rodando
    upx=False,
    icon=os.path.join(ROOT, "scripts", "icon.ico") if WINDOWS else None,
    version=INFO if WINDOWS else None,
)
EXE(pyz, a.scripts, a.binaries, a.datas, [], **look)
if WINDOWS:
    folder = EXE(pyz, a.scripts, [], exclude_binaries=True, **look)
    COLLECT(folder, a.binaries, a.datas, upx=False, name="ChessCoach")
