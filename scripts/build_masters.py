"""Baixa do Lichess as posições que o explorador de mestres mostra sem internet.

Uso: python scripts/build_masters.py [quantas posições]
São todas as posições das aberturas do curso e, depois, as mais jogadas a partir delas. Vai devagar, uma
consulta por vez, e continua de onde parou. Para atualizar os números, apague app/data/masters.json antes.
"""
import heapq
import json
import sys
import time
from pathlib import Path

import chess

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import explorer, online  # noqa: E402
from app.content import OPENINGS  # noqa: E402


def main() -> None:
    limit = int(sys.argv[1]) if len(sys.argv) > 1 else 1200
    have, wanted, seen = dict(explorer.pack()), [], set()

    def add(board: chess.Board, games: float) -> None:
        if board.epd() not in seen:
            seen.add(board.epd())
            heapq.heappush(wanted, (-games, len(seen), board.copy()))

    for o in OPENINGS:
        board = chess.Board()
        add(board, float("inf"))
        for san in o["line"].split():
            board.push_san(san)
            add(board, float("inf"))
    kept = {}
    while wanted and len(kept) < limit:
        _, _, board = heapq.heappop(wanted)
        epd = board.epd()
        while epd not in have:
            try:
                have[epd] = explorer.fetch([m.uci() for m in board.move_stack])
                time.sleep(0.7)
            except online.OnlineError as exc:
                print(exc, flush=True)
                time.sleep(61)
        kept[epd] = have[epd]
        for uci, _, *n in have[epd][1]:
            board.push_uci(uci)
            add(board, sum(n))
            board.pop()
        if len(kept) % 50 == 0:
            print(len(kept), flush=True)
            save(have)
    save(kept)
    print("pronto:", len(kept), "posições")


def save(data: dict) -> None:
    lines = ",\n".join(json.dumps(k) + ":" + json.dumps(v, ensure_ascii=False, separators=(",", ":")) for k, v in sorted(data.items()))
    explorer.PACK_PATH.write_text("{\n" + lines + "\n}\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
