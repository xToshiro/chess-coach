"""Acrescenta problemas a app/data/puzzles.json, a partir de partidas entre adversários do app.

Cada lance da solução é conferido duas vezes pelo Stockfish, a segunda com mais
profundidade: precisa ser claramente melhor que a segunda opção, para que só exista uma
resposta certa. Os problemas que já existem são mantidos, porque o progresso de quem
treina depende do número deles.

Uso: python scripts/generate_puzzles.py --minutes 12 --workers 8 --per-theme 40
"""
from __future__ import annotations

import argparse
import json
import random
import sys
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import chess

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(BASE_DIR), str(BASE_DIR / "scripts")]

import tactics  # noqa: E402
from app import coach  # noqa: E402
from app.books import PolyglotManager  # noqa: E402
from app.engine import EngineManager  # noqa: E402

OUT = BASE_DIR / "app" / "data" / "puzzles.json"
COMMON = {"endgame"}  # sozinhos, não justificam guardar mais um problema
MAX_MOVES = 6
QUICK, DEEP = (18, 0.6), (24, 2.0)


def win(line, color):
    return coach.mover_win(line["score"]["cp_equiv"], color)


def mate_in(line, color):
    s = line["score"]
    if s["type"] != "mate":
        return None
    return s["value"] if color else -s["value"]


def only_move(engine, board, color, saving=False, effort=QUICK):
    """Melhor linha, se for a única que mantém o resultado."""
    lines = engine.analyze(board, depth=effort[0], time_limit=effort[1], multipv=2)["lines"]
    if len(lines) < 2:
        return None  # lance forçado não ensina nada
    best, second = win(lines[0], color), win(lines[1], color)
    if saving:
        return lines[0] if 42 <= best <= 65 and second <= 18 else None
    m1, m2 = mate_in(lines[0], color), mate_in(lines[1], color)
    if m1 and m1 > 0:
        return lines[0] if not (m2 and 0 < m2 <= m1) and second < 99 else None
    return lines[0] if best >= 75 and best - second >= 20 else None


def net_gain(engine, board, color, start):
    """Material ganho, já descontada a melhor captura que resta ao adversário."""
    reply = engine.analyze(board, depth=16, time_limit=0.3, multipv=1)
    lost = max(0, coach.capture_gain(board, reply["lines"][0]["pv_uci"])[0]) if reply["lines"] else 0
    return tactics.material(board, color) - start - lost


def confirmed(engine, fen, solution, saving):
    """Refaz a conta com mais profundidade em cada lance de quem resolve."""
    board = chess.Board(fen)
    for i, uci in enumerate(solution):
        if i % 2 == 0:
            line = only_move(engine, board, board.turn, saving, DEEP)
            if not line or line["pv_uci"][0] != uci:
                return False
        board.push_uci(uci)
    return True


def build(engine, board):
    color, start = board.turn, tactics.material(board, board.turn)
    first = only_move(engine, board, color)
    saving = False
    if not first:
        if board.legal_moves.count() < 6:
            return None
        first, saving = only_move(engine, board, color, True), True
        if not first:
            return None
    mate = mate_in(first, color)
    if mate and not 0 < mate <= 5:
        return None
    b, solution, ends = board.copy(stack=False), [], []
    for n in range(MAX_MOVES):
        line = first if n == 0 else only_move(engine, b, color, saving)
        if not line:
            break
        solution.append(line["pv_uci"][0])
        b.push_uci(solution[-1])
        ends.append(b.copy(stack=False))
        if b.is_game_over() or saving and n == 2:
            break
        solution.append(engine.analyze(b, depth=18, time_limit=0.6, multipv=1)["best_move"])
        b.push_uci(solution[-1])
    if mate:
        if not ends[-1].is_checkmate() or len(ends) != mate:
            return None
        theme, level = f"mate{mate}", {1: 1, 2: 3}.get(mate, 4)
    elif saving:
        # Recapturar ou fugir de um ataque simples não é uma defesa que ensine algo.
        if board.is_check() or board.is_capture(chess.Move.from_uci(solution[0])):
            return None
        theme, level = "defense", 3 if len(ends) == 1 else 4
    else:
        gains = [net_gain(engine, e, color, start) for e in ends]
        if gains[-1] < 2:
            return None
        # Para no lance em que o ganho já está garantido.
        ends = ends[: next(i for i, g in enumerate(gains) if g >= gains[-1]) + 1]
        theme, level = ("material", 2) if len(ends) == 1 else ("combo", min(4, len(ends) + 1))
    solution = solution[: 2 * len(ends) - 1]
    tags = tactics.find(board.fen(), solution)
    if theme != "defense" and not set(tags) - COMMON:
        return None
    if not confirmed(engine, board.fen(), solution, saving):
        return None
    return {"fen": board.fen(), "solution": solution, "theme": theme, "level": level, "tags": tags}


def was_capture(board):
    move = board.pop()
    captured = board.is_capture(move)
    board.push(move)
    return captured


def worker(seed, minutes):
    random.seed(seed)
    engine, book = EngineManager(), PolyglotManager()
    engine.threads = 1
    found, end = [], time.time() + minutes * 60
    try:
        while time.time() < end:
            board, last_pick = chess.Board(), -10
            temps = [random.choice([40, 70, 110, 160]) for _ in range(2)]
            while not board.is_game_over() and board.ply() < 140 and time.time() < end:
                if board.ply() >= 10 and board.ply() - last_pick >= 4 and not was_capture(board):
                    quick = engine.analyze(board, depth=10, time_limit=0.05, multipv=2)["lines"]
                    if len(quick) == 2:
                        a, b = win(quick[0], board.turn), win(quick[1], board.turn)
                        mate = mate_in(quick[0], board.turn) or 0
                        if a >= 70 and a - b >= 12 or 2 <= mate <= 5 or 40 <= a <= 68 and b <= 22:
                            p = build(engine, board)
                            if p:
                                found.append(p)
                                last_pick = board.ply()
                uci = book.pick(board) if board.ply() < 8 else None
                board.push_uci(uci or engine.bot_move(board, {"depth": 5, "temperature": temps[board.ply() % 2]}))
    finally:
        engine.close()
    return found


def labels(p):
    return set(p["tags"]) | ({"defense"} if p["theme"] == "defense" else set())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--minutes", type=float, default=12)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--per-theme", type=int, default=40)
    ap.add_argument("--seed", type=int, default=1)
    args = ap.parse_args()
    pack = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else []
    for p in pack:
        p["tags"] = tactics.find(p["fen"], p["solution"])
    with ProcessPoolExecutor(args.workers) as pool:
        jobs = [pool.submit(worker, args.seed * 1000 + i, args.minutes) for i in range(args.workers)]
        found = [p for j in jobs for p in j.result()]
    # Os temas raros escolhem primeiro; os comuns só completam o que faltar.
    total = Counter(t for p in found for t in labels(p))
    count = Counter(t for p in pack for t in labels(p))
    seen = {p["fen"].split()[0] for p in pack}
    print(f"{len(found)} encontrados: {dict(total.most_common())}")
    number = max((int(p["id"][1:]) for p in pack), default=0)
    for theme, _ in sorted(total.items(), key=lambda x: x[1]):
        for p in found:
            key = p["fen"].split()[0]
            if theme in labels(p) and key not in seen and count[theme] < args.per_theme:
                seen.add(key)
                count.update(labels(p))
                number += 1
                pack.append({**p, "id": f"p{number:03d}"})
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("[\n" + ",\n".join(json.dumps(p) for p in pack) + "\n]\n", encoding="utf-8")
    print(f"{len(pack)} problemas em {OUT}: {dict(count.most_common())}")


if __name__ == "__main__":
    main()
