"""Stockfish via UCI: análise com cache e adversários de vários níveis."""
from __future__ import annotations

import math
import os
import random
import shutil
import threading
from collections import OrderedDict
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

import chess
import chess.engine

from app.paths import BUNDLED_ENGINE, ENGINE_DIR, FROZEN

# Sem terminal, o Windows abriria uma janela preta para cada motor.
HIDDEN = {"creationflags": 0x08000000} if FROZEN and os.name == "nt" else {}


class EngineMissing(FileNotFoundError):
    """O Stockfish ainda não foi baixado ou não abre neste computador."""


def find_stockfish() -> Path:
    env = os.environ.get("STOCKFISH_PATH")
    if env and Path(env).is_file():
        return Path(env)
    suffix = ".exe" if os.name == "nt" else ""
    if BUNDLED_ENGINE:
        return BUNDLED_ENGINE
    found = sorted(
        p for p in ENGINE_DIR.rglob("stockfish*") if p.is_file() and p.suffix == suffix and os.access(p, os.X_OK)
    )
    if found:
        # O arquivo baixado pelo programa tem prioridade sobre cópias antigas.
        return next((p for p in found if p.name == f"stockfish{suffix}"), found[0])
    on_path = shutil.which("stockfish")
    if on_path:
        return Path(on_path)
    raise EngineMissing(
        "Stockfish não encontrado. Abra o Chess Coach para baixá-lo ou defina a variável STOCKFISH_PATH."
    )


def score_info(score: chess.engine.PovScore) -> Dict[str, Any]:
    """Avaliação sempre na perspectiva das brancas."""
    white = score.white()
    mate = white.mate()
    if mate is not None:
        sign = 1 if mate > 0 else -1
        return {
            "type": "mate",
            "value": mate,
            "cp_equiv": sign * (10000 - abs(mate) * 10),
            "display": f"{'' if mate > 0 else '-'}M{abs(mate)}",
        }
    cp = white.score() or 0
    return {"type": "cp", "value": cp, "cp_equiv": cp, "display": f"{cp / 100:+.2f}"}


class EngineManager:
    CACHE_SIZE = 4000

    def __init__(self, find: Optional[Callable[[], Path]] = None) -> None:
        self.find = find or find_stockfish
        self.lock = threading.Lock()
        self.engine: Optional[chess.engine.SimpleEngine] = None
        self.engine_name = "Stockfish"
        self.threads = max(1, min(4, (os.cpu_count() or 4) // 2))
        self.cache: "OrderedDict[Any, Dict[str, Any]]" = OrderedDict()

    def _running(self) -> chess.engine.SimpleEngine:
        if self.engine is None:
            path = self.find()
            try:
                self.engine = chess.engine.SimpleEngine.popen_uci(str(path), **HIDDEN)
            except OSError as exc:
                raise EngineMissing(str(exc)) from exc
            self.engine_name = self.engine.id.get("name", "Stockfish")
            wanted = {"Threads": self.threads, "Hash": 256}
            self.engine.configure({k: v for k, v in wanted.items() if k in self.engine.options})
        return self.engine

    def works(self) -> bool:
        """Se o motor abre. Pode levar alguns segundos na primeira vez."""
        with self.lock:
            try:
                self._running()
                return True
            except Exception:  # cada sistema falha de um jeito com um executável que não serve
                self.engine = None
                return False

    def _call(self, fn: Any) -> Any:
        """Executa no motor; se o processo tiver morrido, reinicia uma vez."""
        with self.lock:
            try:
                return fn(self._running())
            except chess.engine.EngineTerminatedError:
                self.engine = None
                return fn(self._running())

    def close(self) -> None:
        with self.lock:
            if self.engine is not None:
                try:
                    self.engine.quit()
                except (chess.engine.EngineError, TimeoutError):
                    pass
                self.engine = None

    def analyze(
        self, board: chess.Board, depth: int = 16, time_limit: float = 0.4, multipv: int = 3
    ) -> Dict[str, Any]:
        outcome = board.outcome()
        if outcome:
            cp = 0 if outcome.winner is None else (10000 if outcome.winner else -10000)
            return {
                "engine": self.engine_name,
                "depth": 0,
                "score": {
                    "type": "cp" if cp == 0 else "mate",
                    "value": 0,
                    "cp_equiv": cp,
                    "display": outcome.result(),
                },
                "lines": [],
                "best_move": None,
                "game_over": True,
            }

        key = (board.fen(), board.chess960, depth, time_limit, multipv)
        hit = self.cache.get(key)
        if hit:
            return hit

        limit = chess.engine.Limit(depth=depth, time=time_limit)
        infos = self._call(lambda e: e.analyse(board, limit, multipv=multipv))
        lines: List[Dict[str, Any]] = []
        for info in infos:
            pv = info.get("pv") or []
            if not pv or "score" not in info:
                continue
            tmp = board.copy(stack=False)
            san: List[str] = []
            for move in pv[:10]:
                san.append(tmp.san(move))
                tmp.push(move)
            lines.append(
                {
                    "rank": len(lines) + 1,
                    "score": score_info(info["score"]),
                    "depth": int(info.get("depth", 0)),
                    "pv_san": san,
                    "pv_uci": [m.uci() for m in pv[:10]],
                }
            )
        if not lines:
            raise RuntimeError("O Stockfish não devolveu nenhuma linha para esta posição.")
        result = {
            "engine": self.engine_name,
            "depth": lines[0]["depth"],
            "score": lines[0]["score"],
            "lines": lines,
            "best_move": lines[0]["pv_uci"][0],
            "game_over": False,
        }
        self.cache[key] = result
        while len(self.cache) > self.CACHE_SIZE:
            self.cache.popitem(last=False)
        return result

    def bot_move(self, board: chess.Board, bot: Dict[str, Any]) -> str:
        """Lance de um adversário.

        O Stockfish limitado começa em 1320 de Elo, forte demais para iniciantes. Abaixo
        disso sorteamos entre os lances de uma busca rasa: quanto maior a "temperature"
        (em centipeões), mais erros o adversário comete.
        """
        temperature = bot.get("temperature")
        if temperature:
            limit = chess.engine.Limit(depth=bot["depth"])
            infos = self._call(lambda e: e.analyse(board, limit, multipv=30))
            options = [
                (i["pv"][0], max(-1500, min(1500, i["score"].relative.score(mate_score=3000))))
                for i in infos
                if i.get("pv")
            ]
            best = max(s for _, s in options)
            weights = [math.exp((s - best) / temperature) for _, s in options]
            return random.choices([m for m, _ in options], weights=weights)[0].uci()

        options = {"UCI_LimitStrength": True, "UCI_Elo": bot["elo"]} if bot.get("elo") else {}
        limit = chess.engine.Limit(time=bot.get("time", 0.3))
        result = self._call(lambda e: e.play(board, limit, options=options))
        return result.move.uci()
