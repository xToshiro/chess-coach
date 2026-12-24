"""Reconhece os temas táticos de um problema a partir da solução.

Só marca um tema quando ele aparece nos lances: um garfo, por exemplo, precisa terminar
com a captura de uma das peças atacadas.
"""
import chess

VALUES = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3, chess.ROOK: 5, chess.QUEEN: 9, chess.KING: 99}
RAYS = (chess.BISHOP, chess.ROOK, chess.QUEEN)


def material(board, color):
    return sum(VALUES[p.piece_type] * (1 if p.color == color else -1)
               for p in board.piece_map().values() if p.piece_type != chess.KING)


def find(fen, solution):
    board = chess.Board(fen)
    me, start = board.turn, material(board, board.turn)
    tags, steps = set(), []  # steps: (posição antes, lance, posição depois), dos dois lados
    for uci in solution:
        before, move = board.copy(stack=False), chess.Move.from_uci(uci)
        board.push(move)
        steps.append((before, move, board.copy(stack=False)))
    mine = steps[::2]
    pieces = sum(p.piece_type not in (chess.PAWN, chess.KING) for p in steps[0][0].piece_map().values())
    if pieces <= 4:
        tags.add("endgame")
    if len(mine) >= 4:
        tags.add("long")
    # Sacrifício: depois da resposta, faltam dois pontos ou mais, sem contar promoções.
    if not any(m.promotion for _, m, _ in steps) and any(material(s[2], me) - start <= -2 for s in steps[1::2]):
        tags.add("sacrifice")
    if any(m.promotion for _, m, _ in mine):
        tags.add("promotion")
    for i, (before, move, after) in enumerate(mine):
        later = mine[i + 1:]
        piece = after.piece_at(move.to_square)
        reply = steps[2 * i + 1] if 2 * i + 1 < len(steps) else None
        # Garfo: a mesma peça ataca dois alvos e depois captura um deles.
        if later and piece.piece_type != chess.KING:
            targets = [q for q in after.attacks(move.to_square) if (p := after.piece_at(q)) and p.color != me
                       and p.piece_type != chess.PAWN
                       and (VALUES[p.piece_type] > VALUES[piece.piece_type] or not after.attackers(not me, q))]
            b, m, _ = later[0]
            if len(targets) >= 2 and m.from_square == move.to_square and m.to_square in targets and b.is_capture(m):
                tags.add("fork")
        # Descoberta: ao sair, a peça abre a linha de outra, que dá xeque ou captura.
        if not before.is_castling(move):
            if after.is_check() and any(q != move.to_square for q in after.checkers()):
                tags.add("discovered")
            for b, m, _ in later[:1]:
                if (b.is_capture(m) and m.from_square != move.to_square and b.piece_type_at(m.from_square) in RAYS
                        and move.from_square in chess.SquareSet.between(m.from_square, m.to_square)
                        and before.piece_at(m.from_square) == b.piece_at(m.from_square)
                        and reply[1].to_square != m.to_square):
                    tags.add("discovered")
        # Cravada: a peça que defenderia a casa não pode sair da frente do rei...
        if (before.is_capture(move) or after.is_check()) and piece.piece_type != chess.KING:
            guards = [q for q in after.attackers(not me, move.to_square) if after.piece_type_at(q) != chess.KING]
            if guards and not any(chess.Move(q, move.to_square) in after.legal_moves for q in guards) and any(
                    after.is_pinned(not me, q) for q in guards):
                tags.add("pin")
        # ...ou é cravada pelo lance e capturada em seguida.
        if later and piece.piece_type in RAYS:
            b, m, _ = later[0]
            p = after.piece_at(m.to_square)
            if (p and p.color != me and p.piece_type != chess.PAWN and after.is_pinned(not me, m.to_square)
                    and not before.is_pinned(not me, m.to_square) and b.piece_at(m.to_square) == p):
                tags.add("pin")
        # Espeto: a peça da frente, mais valiosa, sai, e a de trás é capturada.
        if later and piece.piece_type in RAYS and reply:
            b, m, _ = later[0]
            front, back = after.piece_at(reply[1].from_square), b.piece_at(m.to_square)
            if (m.from_square == move.to_square and back and front and reply[1].to_square != m.to_square
                    and reply[1].from_square in chess.SquareSet.between(m.from_square, m.to_square)
                    and VALUES[front.piece_type] > VALUES[back.piece_type] >= 3):
                tags.add("skewer")
        # Lance silencioso: nem xeque, nem captura, nem ameaça de peão ou rei.
        if (later and not before.is_check() and not after.is_check() and not before.is_capture(move)
                and not move.promotion and piece.piece_type not in (chess.PAWN, chess.KING)):
            tags.add("quiet")
    final, last = mine[-1][2], mine[-1][1]
    if final.is_checkmate():
        king = final.king(not me)
        home = 7 if me else 0
        around = list(chess.SquareSet(chess.BB_KING_ATTACKS[king]))
        front = [q for q in around if chess.square_rank(q) == (6 if me else 1)]
        checkers = list(final.checkers())
        if chess.square_rank(king) == home and all(chess.square_rank(q) == home for q in checkers) and all(
                (p := final.piece_at(q)) and p.color != me for q in front):
            tags.add("backrank")
        if len(checkers) == 1 and final.piece_type_at(checkers[0]) == chess.KNIGHT and all(
                (p := final.piece_at(q)) and p.color != me for q in around):
            tags.add("smothered")
    return sorted(tags)
