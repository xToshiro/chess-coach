"""Estima o rating dos adversários com partidas entre eles e o Stockfish de Elo limitado.

Uso: python scripts/measure_bots.py <jogador> <jogador> [segundos]
Jogador: número do adversário, Elo do Stockfish ou "profundidade:temperatura".
Exemplo: python scripts/measure_bots.py 4 1500 60
"""
import math
import sys
import time
from pathlib import Path

import chess

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.content import BOTS  # noqa: E402
from app.engine import EngineManager  # noqa: E402


def player(text):
    if ":" in text:
        depth, temperature = text.split(":")
        return {"depth": int(depth), "temperature": float(temperature)}
    n = int(text)
    return next(b for b in BOTS if b["id"] == n) if n < 100 else {"elo": n, "time": 0.05}


def main():
    a, b = player(sys.argv[1]), player(sys.argv[2])
    deadline = time.time() + float(sys.argv[3] if len(sys.argv) > 3 else 60)
    engine = EngineManager()
    engine.threads = 1
    score = games = 0
    while time.time() < deadline:
        board, a_white = chess.Board(), games % 2 == 0
        while not board.is_game_over(claim_draw=True) and board.ply() < 160:
            board.push_uci(engine.bot_move(board, a if board.turn == a_white else b))
        outcome = board.outcome(claim_draw=True)
        if outcome:
            result = 0.5 if outcome.winner is None else float(outcome.winner == a_white)
        else:  # partida longa: decide pela avaliação
            cp = engine.analyze(board, depth=12, multipv=1)["score"]["cp_equiv"] * (1 if a_white else -1)
            result = 1.0 if cp > 150 else 0.0 if cp < -150 else 0.5
        score += result
        games += 1
    engine.close()
    rate = min(max(score / games, 0.5 / games), 1 - 0.5 / games)
    margin = 400 / math.log(10) / math.sqrt(games * rate * (1 - rate))
    print(f"{sys.argv[1]} x {sys.argv[2]}: {score:g}/{games}, diferença {400 * math.log10(rate / (1 - rate)):+.0f} ± {margin:.0f}")


if __name__ == "__main__":
    main()
