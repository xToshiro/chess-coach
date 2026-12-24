"""Gera app/data/puzzles.json a partir de partidas entre adversários do próprio app.

Cada lance da solução é conferido pelo Stockfish: precisa ser claramente melhor que a
segunda opção, para que só exista uma resposta certa.

Uso: python scripts/generate_puzzles.py --per-level 40
"""
from __future__ import annotations

import argparse
import json
import random
import sys
from collections import Counter
from pathlib import Path

import chess

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from app import coach  # noqa: E402
from app.books import PolyglotManager  # noqa: E402
from app.engine import EngineManager  # noqa: E402

OUT = BASE_DIR / "app" / "data" / "puzzles.json"


def win(line, color):
    return coach.mover_win(line["score"]["cp_equiv"], color)


def mate_in(line, color):
    s = line["score"]
    if s["type"] != "mate":
        return None
    return s["value"] if color else -s["value"]


def material(board, color):
    return sum(
        coach.VALUES[p.piece_type] * (1 if p.color == color else -1) for p in board.piece_map().values()
    )


def only_move(engine, board, color):
    """Melhor linha, se for a única que mantém o resultado."""
    lines = engine.analyze(board, depth=18, time_limit=0.6, multipv=2)["lines"]
    if len(lines) < 2:
        return None  # lance forçado não ensina nada
    m1, m2 = mate_in(lines[0], color), mate_in(lines[1], color)
    if m1 and m1 > 0:
        return lines[0] if not (m2 and 0 < m2 <= m1) and win(lines[1], color) < 99 else None
    return lines[0] if win(lines[0], color) >= 75 and win(lines[0], color) - win(lines[1], color) >= 20 else None


def build(engine, board):
    color = board.turn
    first = only_move(engine, board, color)
    if not first:
        return None
    mate = mate_in(first, color)
    if mate and mate > 3:
        return None
    start = material(board, color)
    b = board.copy(stack=False)
    solution, best_len = [], 0
    for n in range(4):
        line = first if n == 0 else only_move(engine, b, color)
        if not line:
            break
        solution.append(line["pv_uci"][0])
        b.push_uci(solution[-1])
        best_len = len(solution)
        if b.is_game_over():
            break
        reply = engine.analyze(b, depth=18, time_limit=0.6, multipv=1)
        solution.append(reply["best_move"])
        b.push_uci(solution[-1])
    solution = solution[:best_len]
    end = board.copy(stack=False)
    for uci in solution:
        end.push_uci(uci)
    moves = (len(solution) + 1) // 2
    if mate:
        if not end.is_checkmate() or moves != mate:
            return None
        return {"solution": solution, "theme": f"mate{mate}", "level": {1: 1, 2: 3, 3: 4}[mate]}
    # Conta a melhor captura restante do adversário antes de dizer que ganhou material.
    reply = engine.analyze(end, depth=16, time_limit=0.3, multipv=1)
    lost = max(0, coach.capture_gain(end, reply["lines"][0]["pv_uci"])[0]) if reply["lines"] else 0
    if material(end, color) - start - lost < 2:
        return None
    if moves == 1:
        return {"solution": solution, "theme": "material", "level": 2}
    return {"solution": solution, "theme": "combo", "level": 3 if moves == 2 else 4}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--per-level", type=int, default=40)
    ap.add_argument("--max-games", type=int, default=600)
    ap.add_argument("--seed", type=int, default=1)
    args = ap.parse_args()
    random.seed(args.seed)
    engine, book = EngineManager(), PolyglotManager()
    puzzles, seen, count = [], set(), Counter()
    try:
        for g in range(args.max_games):
            if all(count[lv] >= args.per_level for lv in (1, 2, 3, 4)):
                break
            board = chess.Board()
            temps = [random.choice([40, 70, 110, 160]) for _ in range(2)]
            last_pick = -10
            while not board.is_game_over() and board.ply() < 110:
                recapture = len(board.move_stack) > 1 and _was_capture(board)
                if board.ply() >= 10 and board.ply() - last_pick >= 6 and not recapture:
                    quick = engine.analyze(board, depth=10, time_limit=0.05, multipv=2)["lines"]
                    if (
                        len(quick) == 2
                        and win(quick[0], board.turn) >= 70
                        and win(quick[0], board.turn) - win(quick[1], board.turn) >= 12
                        or len(quick) == 2 and (mate_in(quick[0], board.turn) or 0) in (1, 2, 3)
                    ):
                        p = build(engine, board)
                        key = board.board_fen()
                        if p and key not in seen and count[p["level"]] < args.per_level:
                            seen.add(key)
                            count[p["level"]] += 1
                            puzzles.append({"fen": board.fen(), **p})
                            last_pick = board.ply()
                uci = book.pick(board) if board.ply() < 8 else None
                uci = uci or engine.bot_move(board, {"depth": 5, "temperature": temps[board.ply() % 2]})
                board.push_uci(uci)
            print(f"partida {g + 1}: {dict(sorted(count.items()))}", flush=True)
    finally:
        engine.close()
    puzzles.sort(key=lambda p: (p["level"], p["theme"]))
    for i, p in enumerate(puzzles, 1):
        p["id"] = f"p{i:03d}"
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("[\n" + ",\n".join(json.dumps(p) for p in puzzles) + "\n]\n", encoding="utf-8")
    print(f"{len(puzzles)} problemas em {OUT}")


def _was_capture(board):
    move = board.pop()
    captured = board.is_capture(move)
    board.push(move)
    return captured


if __name__ == "__main__":
    main()
