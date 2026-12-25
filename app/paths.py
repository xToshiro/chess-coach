"""Onde ficam os dados e o motor: no projeto baixado, no executável avulso e no instalado."""
import json
import os
import shutil
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

FROZEN = bool(getattr(sys, "frozen", False))
# No executável, os arquivos do programa são extraídos numa pasta temporária a cada abertura.
BASE_DIR = Path(__file__).resolve().parent.parent
HOME_DIR = Path.home() / ".chess-coach"
CONFIG_PATH = HOME_DIR / "config.json"  # preferências desta conta neste computador
_BESIDE = Path(sys.executable).resolve().parent


def read_json(path: Path) -> Dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


# As escolhas feitas no instalador (scripts/installer.iss). Vazio no projeto e no executável avulso.
INSTALL = read_json(_BESIDE / "instalacao.json") if FROZEN else {}


def documents() -> Path:
    """A pasta Documentos de verdade, que o OneDrive ou a pessoa podem ter mudado de lugar."""
    if os.name == "nt":
        import ctypes
        from ctypes import wintypes

        path = ctypes.create_unicode_buffer(wintypes.MAX_PATH)
        if ctypes.windll.shell32.SHGetFolderPathW(None, 5, None, 0, path) == 0 and path.value:
            return Path(path.value)
    return Path.home() / "Documents"


def has_data(path: Path) -> bool:
    return (path / "users.json").exists() or (path / "training.json").exists() or any((path / "sessions").glob("*.json"))


def prepare(target: Path, previous: List[Path]) -> bool:
    """Deixa a pasta pronta para gravar. Se ela for nova, traz uma cópia do treino que já existia."""
    try:
        target.mkdir(parents=True, exist_ok=True)
        test = target / "teste.tmp"
        test.write_text("", encoding="utf-8")
        test.unlink()
        old = next((p for p in previous if p != target and has_data(p)), None)
        if old and not has_data(target):
            # Copia ao lado e troca de uma vez: uma cópia interrompida recomeça na próxima abertura.
            partial = target.with_name(target.name + ".copia")
            shutil.rmtree(partial, ignore_errors=True)
            shutil.copytree(old, partial, ignore=shutil.ignore_patterns("mestres.db*", "*.tmp"))
            try:
                target.rmdir()  # só sai se estiver vazia
                partial.rename(target)
            except OSError:
                shutil.copytree(partial, target, dirs_exist_ok=True)
                shutil.rmtree(partial, ignore_errors=True)
        return True
    except OSError:  # a proteção de pastas do Windows pode impedir a gravação em Documentos
        return False


def locate(install: Dict[str, Any]) -> Tuple[Path, Path, Optional[Path]]:
    """Pasta dos dados, pasta do que foi baixado e, se houver, a pasta escolhida que não pôde ser usada."""
    where = install.get("data")
    if not isinstance(where, str) or not where or where == "program":
        # O executável dentro da pasta do projeto usa os dados que já existem ali.
        beside = where == "program" or (_BESIDE / "games").is_dir()
        local = BASE_DIR if not FROZEN else _BESIDE if beside else HOME_DIR
        if where == "program" and not prepare(local / "games", _previous()):
            return HOME_DIR / "games", HOME_DIR, local / "games"
        return local / "games", local, None
    target = documents() / "Chess Coach" if where == "documents" else Path(where)
    if prepare(target, _previous()):
        return target, HOME_DIR, None
    return HOME_DIR / "games", HOME_DIR, target


def _previous() -> List[Path]:
    last = read_json(CONFIG_PATH).get("data")
    return ([Path(last)] if isinstance(last, str) and last else []) + [HOME_DIR / "games"]


_data, LOCAL_DIR, BLOCKED_DIR = locate(INSTALL)
DATA_DIR = Path(os.environ.get("CHESS_COACH_DATA") or _data)
# A versão da Microsoft Store traz o Stockfish, não baixa programas e é atualizada pela loja.
STORE = bool(INSTALL.get("store"))
BUNDLED_ENGINE = _BESIDE / "engine" / "stockfish.exe" if STORE else None
# O que dá para baixar de novo fica fora de Documentos, para não ocupar o OneDrive.
CACHE_DIR = LOCAL_DIR if INSTALL else DATA_DIR
ENGINE_DIR = LOCAL_DIR / "engine"
ECO_DIR = BASE_DIR / "books" / "eco"
POLYGLOT_DIR = LOCAL_DIR / "books" / "polyglot"
