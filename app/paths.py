"""Onde ficam os dados e o motor, no projeto baixado e no executável."""
import os
import sys
from pathlib import Path

FROZEN = bool(getattr(sys, "frozen", False))
# No executável, os arquivos do programa são extraídos numa pasta temporária a cada abertura.
BASE_DIR = Path(__file__).resolve().parent.parent
HOME_DIR = Path.home() / ".chess-coach"
# O executável dentro da pasta do projeto usa os dados que já existem ali.
_BESIDE = Path(sys.executable).resolve().parent
LOCAL_DIR = BASE_DIR if not FROZEN else _BESIDE if (_BESIDE / "games").is_dir() else HOME_DIR

DATA_DIR = Path(os.environ.get("CHESS_COACH_DATA") or LOCAL_DIR / "games")
ENGINE_DIR = LOCAL_DIR / "engine"
ECO_DIR = BASE_DIR / "books" / "eco"
POLYGLOT_DIR = LOCAL_DIR / "books" / "polyglot"
