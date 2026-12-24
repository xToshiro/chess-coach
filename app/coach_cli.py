from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from app.paths import DATA_DIR  # noqa: E402

LIVE_STATE = DATA_DIR / "live_state.json"


def cmd_live() -> None:
    if not LIVE_STATE.exists():
        print("Nenhum estado ao vivo encontrado em games/live_state.json.")
        print("Abra o Chess Coach e faça um lance no tabuleiro.")
        sys.exit(0)
    data = json.loads(LIVE_STATE.read_text(encoding="utf-8"))
    print("=== ESTADO ATUAL DA PARTIDA ===")
    print(f"Atualizado em: {data.get('updated_at')}")
    print(f"FEN: {data.get('fen')}")
    print(f"Vez: {'Brancas' if data.get('turn') == 'white' else 'Pretas'} | Lance #{data.get('fullmove_number')}")
    if data.get("opening"):
        op = data["opening"]
        print(f"Abertura: [{op['eco']}] {op['name']}")
    mat = data.get("material", {})
    print(f"Material: Brancas {mat.get('white')} x Pretas {mat.get('black')} (Saldo: {mat.get('balance'):+d})")
    analysis = data.get("analysis", {})
    score = analysis.get("score", {})
    print(f"Motor: {analysis.get('engine')} | Profundidade: {analysis.get('depth')} | Avaliação: {score.get('display')}")
    fb = data.get("last_move_feedback")
    if fb:
        print(f"Último lance ({fb.get('san')}): {fb.get('label')} (perda: {fb.get('cp_loss')} cp)")
    print("\nTabuleiro:")
    print(data.get("board_ascii", ""))
    print("\nMelhores linhas:")
    for line in analysis.get("lines", []):
        pv = " ".join(line.get("pv_san", [])[:8])
        print(f"  #{line['rank']} [{line['score']['display']}] {pv}")
    if data.get("book_moves"):
        print("\nLivro de aberturas (Polyglot):")
        for bm in data["book_moves"][:5]:
            print(f"  - {bm['san']} ({bm['percent']}%)")
    if data.get("san_moves"):
        print("\nLances da partida:")
        print("  " + " ".join(data["san_moves"]))


def cmd_analyze_fen(fen: str, depth: int = 16, multipv: int = 3) -> None:
    import chess
    from app.books import OpeningDatabase, PolyglotManager
    from app.engine import EngineManager

    board = chess.Board(fen)
    eco = OpeningDatabase()
    book = PolyglotManager()
    engine = EngineManager()
    try:
        op = eco.lookup(board)
        b_moves = book.lookup(board)
        res = engine.analyze(board, depth=depth, time_limit=1.5, multipv=multipv)
        print(f"FEN: {fen}")
        if op:
            print(f"Abertura: [{op['eco']}] {op['name']}")
        print(f"Avaliação ({res['engine']}, prof. {res['depth']}): {res['score']['display']}")
        for line in res["lines"]:
            print(f"  #{line['rank']} [{line['score']['display']}] {' '.join(line['pv_san'][:8])}")
        if b_moves:
            print("Livro:", ", ".join(f"{m['san']} ({m['percent']}%)" for m in b_moves[:5]))
    finally:
        engine.close()


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="CLI do Chess Coach Local")
    sub = parser.add_subparsers(dest="cmd")
    sub.add_parser("live", help="Mostra o estado ao vivo da partida atual")
    p_fen = sub.add_parser("fen", help="Analisa um FEN com Stockfish")
    p_fen.add_argument("fen", help="String FEN da posição")
    p_fen.add_argument("--depth", type=int, default=16)
    p_fen.add_argument("--multipv", type=int, default=3)

    args = parser.parse_args()
    if args.cmd == "fen":
        cmd_analyze_fen(args.fen, depth=args.depth, multipv=args.multipv)
    else:
        cmd_live()


if __name__ == "__main__":
    main()
