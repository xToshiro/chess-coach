"""Transforma números do motor em avaliação e explicação em português."""
from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Tuple

import chess

NAMES = {
    chess.PAWN: ("o", "peão"),
    chess.KNIGHT: ("o", "cavalo"),
    chess.BISHOP: ("o", "bispo"),
    chess.ROOK: ("a", "torre"),
    chess.QUEEN: ("a", "dama"),
    chess.KING: ("o", "rei"),
}
VALUES = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3, chess.ROOK: 5, chess.QUEEN: 9, chess.KING: 0}
WHITE_FIGURES = str.maketrans("KQRBN", "♔♕♖♗♘")
BLACK_FIGURES = str.maketrans("KQRBN", "♚♛♜♝♞")

LABELS = {
    "book": "Lance de livro",
    "best": "Melhor lance",
    "excellent": "Excelente",
    "good": "Bom",
    "inaccuracy": "Imprecisão",
    "mistake": "Erro",
    "blunder": "Erro grave",
}
BAD = ("inaccuracy", "mistake", "blunder")


def fig(san: str, color: chess.Color) -> str:
    """Notação com figuras na cor de quem joga. A interface troca cada figura pela peça."""
    return san.translate(WHITE_FIGURES if color else BLACK_FIGURES)


def figs(sans: List[str], color: chess.Color) -> List[str]:
    """Sequência de lances que começa por `color`."""
    return [fig(san, color if i % 2 == 0 else not color) for i, san in enumerate(sans)]


def plural(color: chess.Color) -> str:
    return "brancas" if color else "pretas"


def the(piece_type: int) -> str:
    return " ".join(NAMES[piece_type])


def your(piece_type: int) -> str:
    art, name = NAMES[piece_type]
    return f"{'seu' if art == 'o' else 'sua'} {name}"


def win_pct(cp: int) -> float:
    """Chance prática de vitória das brancas, com a curva pública do Lichess."""
    cp = max(-1000, min(1000, cp))
    return 50 + 50 * (2 / (1 + math.exp(-0.00368208 * cp)) - 1)


def mover_win(cp_white: int, color: chess.Color) -> float:
    pct = win_pct(cp_white)
    return pct if color == chess.WHITE else 100 - pct


def move_accuracy(loss: float) -> float:
    return max(0.0, min(100.0, 103.1668 * math.exp(-0.04354 * loss) - 3.1669))


def _mate_for(score: Dict[str, Any], color: chess.Color) -> Optional[int]:
    """Lances até o mate: positivo se `color` dá o mate, negativo se leva."""
    if score["type"] != "mate" or not score["value"]:
        return None
    return score["value"] if color == chess.WHITE else -score["value"]


def capture_gain(board: chess.Board, pv: List[str]) -> Tuple[int, Optional[int]]:
    """Saldo da captura que abre a linha, descontando a recaptura na mesma casa."""
    if not pv:
        return 0, None
    move = chess.Move.from_uci(pv[0])
    if not board.is_capture(move):
        return 0, None
    victim = chess.PAWN if board.is_en_passant(move) else board.piece_type_at(move.to_square)
    attacker = board.piece_type_at(move.from_square)
    gain = VALUES[victim]
    if len(pv) > 1 and chess.Move.from_uci(pv[1]).to_square == move.to_square:
        gain -= VALUES[attacker]
    return gain, victim


def describe(board: chess.Board, move: chess.Move) -> str:
    """O que um lance faz de concreto na posição."""
    piece = board.piece_type_at(move.from_square)
    color = board.turn
    after = board.copy(stack=False)
    after.push(move)
    if after.is_checkmate():
        return "dá xeque-mate"
    if move.promotion:
        return f"promove o peão a {NAMES[move.promotion][1]}"
    if board.is_castling(move):
        return "protege o rei e ativa a torre"

    # Alvos que valem a pena: mais valiosos que o atacante, ou sem defesa.
    targets = []
    for sq in after.attacks(move.to_square):
        t = after.piece_at(sq)
        if t and t.color != color and t.piece_type != chess.PAWN:
            if (
                t.piece_type == chess.KING
                or VALUES[t.piece_type] > VALUES[piece]
                or not after.is_attacked_by(not color, sq)
            ):
                targets.append(t.piece_type)
    safe = not after.is_attacked_by(not color, move.to_square)
    if len(targets) >= 2 and safe:
        a, b = sorted(targets, key=lambda p: -VALUES[p] if p != chess.KING else -99)[:2]
        return f"ataca {the(a)} e {the(b)} ao mesmo tempo"
    if board.is_capture(move):
        victim = chess.PAWN if board.is_en_passant(move) else board.piece_type_at(move.to_square)
        return f"captura {the(victim)}" + (" com xeque" if after.is_check() else "")
    if after.is_check():
        return "dá xeque"
    if targets and safe:
        return f"ataca {the(targets[0])}"
    back = 0 if color == chess.WHITE else 7
    if piece in (chess.KNIGHT, chess.BISHOP) and chess.square_rank(move.from_square) == back:
        return f"desenvolve {the(piece)}"
    if piece == chess.PAWN and move.to_square in (chess.D4, chess.E4, chess.D5, chess.E5):
        return "disputa o centro"
    if piece == chess.PAWN and not any(
        p.piece_type == chess.PAWN and p.color != color
        and abs(chess.square_file(s) - chess.square_file(move.to_square)) <= 1
        and (chess.square_rank(s) - chess.square_rank(move.to_square)) * (1 if color else -1) > 0
        for s, p in after.piece_map().items()
    ):
        return "avança um peão passado"
    if piece == chess.ROOK and not any(
        after.piece_type_at(s) == chess.PAWN
        for s in chess.SquareSet(chess.BB_FILES[chess.square_file(move.to_square)])
    ):
        return "coloca a torre em coluna aberta"
    return f"melhora a posição d{the(piece)}"


def judge(
    board: chess.Board,
    move: chess.Move,
    before: Dict[str, Any],
    after: Dict[str, Any],
    in_book: bool = False,
    you: bool = True,
) -> Dict[str, Any]:
    """Classifica e explica `move`, jogado em `board` (posição antes do lance).

    `you` diz se quem jogou é o usuário; na análise livre o texto cita a cor.
    """
    color = board.turn
    best = chess.Move.from_uci(before["best_move"])
    loss = max(
        0.0,
        mover_win(before["score"]["cp_equiv"], color) - mover_win(after["score"]["cp_equiv"], color),
    )
    if move == best:
        loss = 0.0
    mate_before = _mate_for(before["score"], color)
    mate_after = _mate_for(after["score"], color)
    delivered = after["game_over"] and after["score"]["cp_equiv"] == (10000 if color else -10000)
    missed_mate = bool(
        mate_before and 0 < mate_before <= 3 and not delivered and not (mate_after and mate_after > 0)
    )

    if in_book and loss < 5 and not delivered:
        code = "book"
    elif move == best or delivered:
        code = "best"
    elif loss < 2:
        code = "excellent"
    elif loss < 5:
        code = "good"
    elif loss < 10:
        code = "inaccuracy"
    elif loss < 15:
        code = "mistake"
    else:
        code = "blunder"
    if missed_mate and code not in BAD:
        code = "inaccuracy"

    motif = None
    san, best_san = fig(board.san(move), color), fig(board.san(best), color)
    if code not in BAD:
        text = f"{san} {describe(board, move)}."
        if code == "good":
            text += f" {best_san} era um pouco mais preciso."
    else:
        motif, text = _explain_bad(board, move, best, before, after, mate_after, mate_before, missed_mate, you)
        text += f" Melhor era {best_san}, que {describe(board, best)}."
    after_board = board.copy(stack=False)
    after_board.push(move)
    old_pros, old_cons = features(board, color)
    new_pros, new_cons = features(after_board, color)
    return {
        "code": code,
        "label": LABELS[code],
        "pros": [v for k, v in new_pros.items() if k not in old_pros][:3],
        "cons": [v for k, v in new_cons.items() if k not in old_cons][:3],
        "text": text,
        "motif": motif,
        "loss": round(loss, 1),
        "accuracy": round(move_accuracy(loss), 1),
        "best_uci": best.uci(),
        "best_san": board.san(best),
        "best_line": before["lines"][0]["pv_san"][:6],
    }


def _explain_bad(
    board: chess.Board,
    move: chess.Move,
    best: chess.Move,
    before: Dict[str, Any],
    after: Dict[str, Any],
    mate_after: Optional[int],
    mate_before: Optional[int],
    missed_mate: bool,
    you: bool,
) -> Tuple[str, str]:
    foe = "O adversário" if you else f"As {plural(not board.turn)}"
    if missed_mate:
        return "missed_mate", f"{'Você tinha' if you else 'Havia'} xeque-mate em {mate_before}."
    if after["game_over"]:
        return "draw", "A partida termina empatada, " + ("e você estava melhor." if you else "em posição melhor.")
    nxt = board.copy(stack=False)
    nxt.push(move)
    reply = fig(after["lines"][0]["pv_san"][0], nxt.turn)
    if mate_after and mate_after < 0:
        return "allows_mate", f"Permite xeque-mate em {-mate_after}, começando com {reply}."
    gain, victim = capture_gain(nxt, after["lines"][0]["pv_uci"])
    already = VALUES[board.piece_type_at(move.to_square)] if board.piece_type_at(move.to_square) else 0
    if victim and gain - already >= 1:
        return "hangs", f"Agora {reply} ganha {your(victim) if you else the(victim)}."
    gain, victim = capture_gain(board, before["lines"][0]["pv_uci"])
    if victim and gain >= 1 and move != best:
        return "missed_capture", f"{'Você podia' if you else 'Dava para'} ganhar {the(victim)}."
    reply_text = describe(nxt, chess.Move.from_uci(after["lines"][0]["pv_uci"][0]))
    return "positional", f"{foe} {'responde' if you else 'respondem'} {reply}, que {reply_text}."


def refute(board: chess.Board, move: chess.Move, after: Dict[str, Any]) -> Dict[str, Any]:
    """Mostra o que acontece depois de um lance errado, sem revelar a solução.

    `after` é a análise da posição depois do lance. Devolve o texto e a sequência,
    que começa pelo próprio lance do usuário.
    """
    color = board.turn
    line = board.copy(stack=False)
    san = fig(line.san(move), color)
    line.push(move)
    frames = [{"uci": move.uci(), "san": san, "fen": line.fen()}]
    if after["game_over"]:
        return {"text": f"{san} empata a partida.", "frames": frames}

    pv = after["lines"][0]["pv_uci"]
    reply = chess.Move.from_uci(pv[0])
    reply_san = fig(line.san(reply), line.turn)
    mate = _mate_for(after["score"], color)
    gain, victim = capture_gain(line, pv)
    taken = board.piece_type_at(move.to_square)
    if mate and mate < 0:
        text = f"{san} permite xeque-mate em {-mate}, começando com {reply_san}."
    elif mate:
        text = f"{san} ainda ganha, mas demora mais. O adversário responde {reply_san}."
    elif victim and gain - (VALUES[taken] if taken else 0) >= 1:
        text = f"Depois de {san}, {reply_san} ganha {your(victim)}."
    else:
        text = f"{san} não resolve. O adversário responde {reply_san}, que {describe(line, reply)}."

    # Até o mate, quando ele é curto; senão, dois lances do adversário bastam para ver a ideia.
    plies = min(2 * -mate - 1, 7) if mate and mate < 0 else 3
    for uci in pv[:plies]:
        nxt = chess.Move.from_uci(uci)
        frames.append({"uci": uci, "san": fig(line.san(nxt), line.turn)})
        line.push(nxt)
        frames[-1]["fen"] = line.fen()
    return {"text": text, "frames": frames}


def hint(board: chess.Board, analysis: Dict[str, Any], level: int) -> Dict[str, Any]:
    """Dica em dois passos: primeiro a peça, depois o lance."""
    best = chess.Move.from_uci(analysis["best_move"])
    piece = board.piece_type_at(best.from_square)
    if level >= 2:
        return {
            "text": f"{fig(board.san(best), board.turn)} {describe(board, best)}.",
            "from": chess.square_name(best.from_square),
            "uci": best.uci(),
        }
    mate = _mate_for(analysis["score"], board.turn)
    if mate and 0 < mate <= 3:
        lead = f"Há xeque-mate em {mate}. "
    elif board.is_check():
        lead = "Você está em xeque. "
    elif capture_gain(board, analysis["lines"][0]["pv_uci"])[0] >= 1:
        lead = "Há material para ganhar. "
    elif board.gives_check(best):
        lead = "Procure os xeques. "
    else:
        lead = ""
    return {
        "text": f"{lead}Olhe para {your(piece)} em {chess.square_name(best.from_square)}.",
        "from": chess.square_name(best.from_square),
        "uci": None,
    }


def summarize(moves: List[Dict[str, Any]], user_color: Optional[str]) -> Dict[str, Any]:
    """Precisão, contagem por classificação e conselho para o próximo treino."""
    out: Dict[str, Any] = {}
    for side in ("white", "black"):
        fb = [m["feedback"] for m in moves if m["color"] == side and m.get("feedback")]
        out[side] = {
            "accuracy": round(sum(f["accuracy"] for f in fb) / len(fb), 1) if fb else None,
            "counts": {code: sum(f["code"] == code for f in fb) for code in LABELS},
        }
    if user_color:
        out["advice"] = _advice(moves, user_color)
    return out


def phase(index: int, fen: str) -> str:
    pieces = sum(c in "qrbnQRBN" for c in fen.split(" ")[0])
    return "final" if pieces <= 6 else "abertura" if index < 20 else "meio-jogo"


NEXT_LEVEL = "Experimente um adversário um nível acima."


def _advice(moves: List[Dict[str, Any]], color: str) -> str:
    phases = {"abertura": 0.0, "meio-jogo": 0.0, "final": 0.0}
    serious = 0
    for i, m in enumerate(moves):
        fb = m.get("feedback")
        if m["color"] != color or not fb:
            continue
        phases[phase(i, m["fen"])] += fb["loss"]
        serious += fb["code"] in ("mistake", "blunder")
    if serious == 0:
        return "Partida sólida, sem erros sérios. " + NEXT_LEVEL
    worst = max(phases, key=lambda p: phases[p])
    tip = {
        "abertura": "Pratique uma linha em Aberturas para sair jogando com segurança.",
        "meio-jogo": "Antes de cada lance, confira xeques, capturas e ameaças do adversário. "
        "Resolver problemas ajuda muito aqui.",
        "final": "Pratique as posições da seção Finais.",
    }[worst]
    erros = "1 erro sério" if serious == 1 else f"{serious} erros sérios"
    return f"Você cometeu {erros} e perdeu mais terreno na fase de {worst}. {tip}"


# --- Leitura da posição ---------------------------------------------------------


def features(board: chess.Board, color: chess.Color) -> Tuple[Dict[str, str], Dict[str, str]]:
    """Vantagens e problemas concretos de `color`, indexados por chave estável."""
    pros: Dict[str, str] = {}
    cons: Dict[str, str] = {}
    enemy = not color
    forward = 1 if color else -1

    balance = sum(VALUES[p.piece_type] * (1 if p.color == color else -1) for p in board.piece_map().values())
    if balance > 0:
        pros[f"mat{balance}"] = f"Material a mais ({balance} {'ponto' if balance == 1 else 'pontos'})."
    elif balance < 0:
        cons[f"mat{balance}"] = f"Material a menos ({-balance} {'ponto' if balance == -1 else 'pontos'})."

    for sq, p in board.piece_map().items():
        if p.piece_type == chess.KING or not board.is_attacked_by(not p.color, sq):
            continue
        attackers = [
            VALUES[board.piece_type_at(a)] or 100
            for a in board.attackers(not p.color, sq)
            if not board.is_pinned(not p.color, a) or sq in board.pin(not p.color, a)
        ]
        if not attackers:
            continue
        defended = board.is_attacked_by(p.color, sq)
        if (not defended) or min(attackers) < VALUES[p.piece_type]:
            name, where = NAMES[p.piece_type][1], chess.square_name(sq)
            verb = "atacada" if NAMES[p.piece_type][0] == "a" else "atacado"
            why = "por peça de menor valor" if defended else "e sem defesa"
            text = f"{name.capitalize()} em {where} {verb} {why}"
            if p.color == color:
                cons[f"hang{sq}"] = text + "."
            else:
                pros[f"hang{sq}"] = text + " (pode ser capturada)." if verb == "atacada" else text + " (pode ser capturado)."

    my_pawns = board.pieces(chess.PAWN, color)
    their_pawns = board.pieces(chess.PAWN, enemy)
    files = [chess.square_file(s) for s in my_pawns]
    for s in my_pawns:
        f, r = chess.square_file(s), chess.square_rank(s)
        blocked = any(
            abs(chess.square_file(t) - f) <= 1 and (chess.square_rank(t) - r) * forward > 0 for t in their_pawns
        )
        if not blocked:
            pros[f"passed{f}"] = f"Peão passado na coluna {chess.FILE_NAMES[f]}."
        if f - 1 not in files and f + 1 not in files:
            cons[f"iso{f}"] = f"Peão isolado na coluna {chess.FILE_NAMES[f]}."
    for f in set(files):
        if files.count(f) > 1:
            cons[f"dbl{f}"] = f"Peões dobrados na coluna {chess.FILE_NAMES[f]}."

    if len(board.pieces(chess.BISHOP, color)) >= 2 and len(board.pieces(chess.BISHOP, enemy)) < 2:
        pros["pair"] = "Par de bispos."
    for s in board.pieces(chess.ROOK, color):
        f = chess.square_file(s)
        if f not in files:
            kind = "semiaberta" if any(chess.square_file(t) == f for t in their_pawns) else "aberta"
            pros[f"file{f}"] = f"Torre na coluna {chess.FILE_NAMES[f]}, {kind}."

    minors = chess.SquareSet(board.pieces(chess.KNIGHT, color) | board.pieces(chess.BISHOP, color))
    back = 0 if color else 7
    home = sum(chess.square_rank(s) == back for s in minors)
    if board.fullmove_number >= 6 and home >= 2:
        cons["dev"] = f"{home} peças menores ainda na casa inicial."
    if board.pieces(chess.QUEEN, enemy):
        king = board.king(color)
        if chess.square_file(king) in (3, 4) and board.fullmove_number >= 9:
            cons["king"] = "Rei no centro com as damas no tabuleiro."
        elif chess.square_rank(king) == back and chess.square_file(king) in (1, 2, 6):
            shield = sum(
                bool(board.piece_at(s) and board.piece_at(s).piece_type == chess.PAWN and board.color_at(s) == color)
                for s in chess.SquareSet(chess.BB_KING_ATTACKS[king])
            )
            if shield >= 2:
                pros["king"] = "Rei protegido por peões."
            elif shield == 0:
                cons["shield"] = "Rei sem peões na frente."
    center = [
        s for s in (chess.D4, chess.E4, chess.D5, chess.E5) if board.color_at(s) == color
        and board.piece_type_at(s) == chess.PAWN
    ]
    if len(center) == 2:
        pros["center"] = "Dois peões no centro."
    return pros, cons


def explain_position(
    board: chess.Board, analysis: Dict[str, Any], threat: Optional[Dict[str, Any]], color: chess.Color, you: bool = True
) -> Dict[str, Any]:
    pros, cons = features(board, color)
    pct = mover_win(analysis["score"]["cp_equiv"], color)
    ahead = color if pct >= 50 else not color
    who = ("Você está" if ahead == color else "O adversário está") if you else f"As {plural(ahead)} estão"
    better = "melhor" if you else "melhores"
    lead = abs(pct - 50)
    if lead < 6:
        verdict = "A posição está equilibrada."
    elif lead < 18:
        verdict = f"{who} um pouco {better}."
    elif lead < 35:
        verdict = f"{who} claramente {better}."
    else:
        verdict = f"{who} com vantagem decisiva."
    out: Dict[str, Any] = {
        "verdict": verdict, "pros": list(pros.values())[:5], "cons": list(cons.values())[:5],
        "plan": None, "threat": None,
    }
    if analysis["game_over"]:
        out["verdict"] = "A partida terminou."
        return out
    line = analysis["lines"][0]
    best = chess.Move.from_uci(line["pv_uci"][0])
    if you:
        subject = "Seu melhor plano" if board.turn == color else "O adversário deve jogar"
    else:
        subject = f"Melhor plano das {plural(board.turn)}"
    out["plan"] = f"{subject}: {fig(board.san(best), board.turn)}, que {describe(board, best)}."
    out["line"] = figs(line["pv_san"][:6], board.turn)
    if threat and threat["lines"]:
        passed = board.copy(stack=False)
        passed.push(chess.Move.null())
        move = chess.Move.from_uci(threat["best_move"])
        gain, victim = capture_gain(passed, threat["lines"][0]["pv_uci"])
        mate = _mate_for(threat["score"], passed.turn)
        if (mate and mate > 0) or (victim and gain >= 1):
            out["threat"] = f"Ameaça {'do adversário' if you else 'das ' + plural(not color)}: {fig(passed.san(move), passed.turn)}, que {describe(passed, move)}." + (
                f" Leva a mate em {mate}." if mate and mate > 1 else ""
            )
    return out
