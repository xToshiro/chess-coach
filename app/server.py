"""API do Chess Coach: sessões de treino, treinador e análise."""
from __future__ import annotations

import io
import json
import os
import random
import re
import secrets
import time
from contextlib import asynccontextmanager
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional

import chess
import chess.pgn
import chess.svg
from fastapi import Depends, FastAPI, Header, HTTPException, Request, Response
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from starlette.requests import cookie_parser
from pydantic import BaseModel, Field

from app import coach, explorer, lan, prefs, progress, rating, rivals, store, updates
from app.books import OpeningDatabase, PolyglotManager
from app.bookstore import Bookstore
from app import online
from app.content import AIMS, BOTS, ENDGAMES, OPENINGS, PROFILES, TIMES
from app.engine import EngineManager, EngineMissing, find_stockfish
from app.installer import EngineSetup
from app.lessons import LESSONS, LESSON_BY_ID
from app.version import VERSION

STATIC_DIR = Path(__file__).resolve().parent / "static"
PUZZLES_PATH = Path(__file__).resolve().parent / "data" / "puzzles.json"
LIVE_STATE_PATH = store.DATA_DIR / "live_state.json"
LIVE_PGN_PATH = store.DATA_DIR / "live_game.pgn"

eco_db = OpeningDatabase()
polyglot_mgr = PolyglotManager()
engine_mgr = EngineManager()
engine_setup = EngineSetup(engine_mgr)
bookstore = Bookstore()
PACK: Dict[str, Dict[str, Any]] = {
    p["id"]: p for p in (json.loads(PUZZLES_PATH.read_text(encoding="utf-8")) if PUZZLES_PATH.exists() else [])
}
TIME_BY_ID = {t["id"]: t for t in TIMES}
BOT_BY_ID = {b["id"]: b for b in BOTS}
OPENING_BY_ID = {o["id"]: o for o in OPENINGS}


def opening_family(line: List[str]) -> str:
    """Grupo da abertura na tela, pelos primeiros lances."""
    if line[0] == "e4":
        return {"e5": "e4-e5", "c5": "siciliana"}.get(line[1], "e4-outras")
    return "d4" if line[0] == "d4" else "flanco"


for _o in OPENINGS:  # posição final da linha, para a miniatura
    _b = chess.Board()
    for _san in _o["line"].split():
        _b.push_san(_san)
    _o["fen"], _o["moves"] = _b.fen(), [m.uci() for m in _b.move_stack]
    _o["family"] = opening_family(_o["line"].split())
ENDGAME_BY_ID = {e["id"]: e for e in ENDGAMES}

USER_COOKIE = "chess_coach_user"
MAX_BOOK = 200 << 20
PIECES = "KQRBNP"  # avatares
# Dias até rever um problema, conforme os acertos seguidos.
REVIEW_DAYS = [1, 3, 7, 16, 35]


@asynccontextmanager
async def lifespan(_: FastAPI):
    engine_setup.start()
    prefs.watch()
    yield
    close_room()
    engine_mgr.close()
    rivals.close()


class UserContext:
    """Define de quem são os dados durante cada requisição."""

    def __init__(self, inner: Any, pick: Any) -> None:
        self.inner, self.pick = inner, pick

    async def __call__(self, scope: Any, receive: Any, send: Any) -> None:
        if scope["type"] != "http":
            return await self.inner(scope, receive, send)
        token = store.USER.set(self.pick(dict(scope["headers"])))
        try:
            await self.inner(scope, receive, send)
        finally:
            store.USER.reset(token)


def user_from_cookie(headers: Dict[bytes, bytes]) -> Optional[str]:
    return store.pick_user(cookie_parser(headers.get(b"cookie", b"").decode("latin-1")).get(USER_COOKIE))


app = FastAPI(title="Chess Coach", version=VERSION, lifespan=lifespan)
app.add_middleware(UserContext, pick=user_from_cookie)
# Só aceita acesso desta máquina, mesmo se outro site tentar apontar para cá.
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])


@app.exception_handler(KeyError)
def not_found(_: Request, __: KeyError) -> JSONResponse:
    return JSONResponse({"detail": "Não encontrado."}, status_code=404)


@app.exception_handler(store.NoUser)
def no_user(_: Request, __: store.NoUser) -> JSONResponse:
    return JSONResponse({"detail": "Escolha quem vai treinar."}, status_code=401)


@app.exception_handler(EngineMissing)
def no_engine(_: Request, __: EngineMissing) -> JSONResponse:
    return JSONResponse({"detail": "O Stockfish ainda não está pronto. Espere o download terminar."}, status_code=503)


def bad(msg: str, code: int = 400) -> HTTPException:
    return HTTPException(status_code=code, detail=msg)


# --- Posições e partidas -------------------------------------------------------


def side(color: chess.Color) -> str:
    return "white" if color == chess.WHITE else "black"


def other_side(color: str) -> str:
    return "black" if color == "white" else "white"


def parse_fen(fen: str, chess960: bool = False) -> chess.Board:
    try:
        board = chess.Board(fen, chess960=chess960)
    except ValueError:
        raise bad("FEN inválido.")
    if not board.is_valid():
        raise bad("Essa posição não é possível no xadrez.")
    return board


def board_at(s: Dict[str, Any], ply: Optional[int] = None) -> chess.Board:
    board = chess.Board(s["initial_fen"], chess960=s.get("chess960", False))
    for m in s["moves"][:ply]:
        board.push_uci(m["uci"])
    return board


def setup_game(s: Dict[str, Any], time_id: str, chess960: bool) -> None:
    """Ritmo e posição inicial de uma partida nova."""
    pace = TIME_BY_ID.get(time_id)
    if not pace:
        raise bad("Ritmo de jogo desconhecido.")
    s["time"], s["chess960"] = time_id, chess960
    if chess960:
        number = random.choice([n for n in range(960) if n != 518])  # 518 é a posição clássica
        s["initial_fen"] = chess.Board.from_chess960_pos(number).fen()
    if "initial" in pace:
        s["clock"] = {"initial": pace["initial"], "inc": pace["inc"], "since": time.time(), "run": RUN,
                      "white": float(pace["initial"]), "black": float(pace["initial"])}
    s["label"] = ", ".join(([pace["name"]] if "initial" in pace else []) + (["Chess960"] if chess960 else []))


# --- Relógio -------------------------------------------------------------------

RUN = secrets.token_hex(8)  # esta abertura do programa: com ele fechado, o relógio para


def resume_clock(s: Dict[str, Any]) -> None:
    """Ao voltar a uma partida depois de fechar o programa, a vez recomeça com o tempo do último lance."""
    if s["status"] == "active" and s.get("clock") and s["clock"].get("run") != RUN:
        s["clock"].update(since=time.time(), run=RUN)
        store.save_session(s)


def clock_view(s: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Tempo restante agora. O relógio parte depois do primeiro lance de cada lado."""
    c = s.get("clock")
    if not c:
        return None
    out = {"white": c["white"], "black": c["black"], "running": None}
    absent = s["kind"] == "friend" and not (ROOM and ROOM.session == s["id"] and ROOM.guest)
    if s["status"] == "active" and len(s["moves"]) >= 2 and not absent:
        turn = other_side(s["moves"][-1]["color"])
        out[turn] = max(0.0, c[turn] - (time.time() - c["since"] if c.get("run") == RUN else 0))
        out["running"] = turn
    return out


def press_clock(s: Dict[str, Any], before: Optional[Dict[str, Any]]) -> None:
    """Registra o tempo depois de um lance; `before` é o relógio logo antes dele."""
    if not before:
        return
    c, mover = s["clock"], s["moves"][-1]["color"]
    c.update(white=before["white"], black=before["black"], since=time.time(), run=RUN)
    if before["running"]:
        c[mover] += c["inc"]
    s["moves"][-1]["clock"] = {"white": c["white"], "black": c["black"]}


def flag_fell(s: Dict[str, Any]) -> bool:
    """Encerra e grava a partida se o tempo de quem joga acabou."""
    c = clock_view(s)
    if not c or not c["running"] or c[c["running"]] > 0:
        return False
    winner = other_side(c["running"])
    if board_at(s).has_insufficient_material(winner == "white"):
        end = {"result": "1/2-1/2", "winner": None, "reason": "tempo, sem material para dar mate"}
    else:
        end = {"result": "1-0" if winner == "white" else "0-1", "winner": winner, "reason": "tempo"}
    s["clock"].update(white=c["white"], black=c["black"])
    finish(s, end)
    store.save_session(s)
    return True


def add_move(s: Dict[str, Any], board: chess.Board, move: chess.Move) -> None:
    entry = {"uci": move.uci(), "san": board.san(move), "color": side(board.turn)}
    board.push(move)
    entry["fen"] = board.fen()
    s["moves"].append(entry)


def outcome_of(board: chess.Board) -> Optional[Dict[str, Any]]:
    """Fim de jogo, com empates por repetição e 50 lances aplicados automaticamente."""
    o = board.outcome()
    reasons = {
        chess.Termination.CHECKMATE: "xeque-mate",
        chess.Termination.STALEMATE: "afogamento",
        chess.Termination.INSUFFICIENT_MATERIAL: "material insuficiente",
    }
    if o:
        return {
            "result": o.result(),
            "winner": None if o.winner is None else side(o.winner),
            "reason": reasons.get(o.termination, "empate"),
        }
    if board.is_repetition(3):
        return {"result": "1/2-1/2", "winner": None, "reason": "repetição"}
    if board.halfmove_clock >= 100:
        return {"result": "1/2-1/2", "winner": None, "reason": "regra dos 50 lances"}
    return None


def legal_map(board: chess.Board) -> Dict[str, List[Dict[str, Any]]]:
    out: Dict[str, List[Dict[str, Any]]] = {}
    if board.chess960:
        # O roque é "rei toma a própria torre". Aceita também a casa final do rei, se não houver dúvida.
        taken = {(m.from_square, m.to_square) for m in board.legal_moves}
        for m in board.generate_castling_moves():
            rank = chess.square_rank(m.from_square)
            goal = chess.square(6 if chess.square_file(m.to_square) > chess.square_file(m.from_square) else 2, rank)
            if goal != m.from_square and (m.from_square, goal) not in taken:
                out.setdefault(chess.square_name(m.from_square), []).append(
                    {"uci": m.uci(), "to": chess.square_name(goal), "promotion": None}
                )
    for m in board.legal_moves:
        out.setdefault(chess.square_name(m.from_square), []).append(
            {
                "uci": m.uci(),
                "to": chess.square_name(m.to_square),
                "promotion": chess.piece_symbol(m.promotion) if m.promotion else None,
            }
        )
    return out


def position(board: chess.Board) -> Dict[str, Any]:
    return {
        "fen": board.fen(),
        "turn": side(board.turn),
        "check": chess.square_name(board.king(board.turn)) if board.is_check() else None,
        "legal": legal_map(board),
    }


def finish_if_over(s: Dict[str, Any], board: chess.Board) -> None:
    if s["kind"] not in ("play", "endgame", "friend"):
        return
    end = outcome_of(board)
    if end:
        finish(s, end)


def finish(s: Dict[str, Any], end: Dict[str, Any]) -> None:
    s["status"] = "finished"
    s["finished_at"] = store.now()
    s["outcome"] = end
    if s["kind"] == "endgame":
        s["success"] = end["winner"] == s["color"] or (s["goal"] == "draw" and end["winner"] is None)
    if s.get("versus") and len(s["moves"]) >= 2:
        score = 0.5 if end["winner"] is None else float(end["winner"] == s["color"])
        key = rating.category(s.get("clock"), s.get("chess960", False))
        s["rating"] = rate(key, BOT_BY_ID[s["bot"]]["rating"], 60, score, s["id"])


def rate(key: str, rival: float, rival_rd: float, score: float, ref: str) -> Dict[str, Any]:
    training = store.load_training()
    profile = PROFILES.get(training["profile"] or "casual")
    start = BOT_BY_ID[profile["bot"]]["rating"]  # palpite inicial pelo nível escolhido
    change = rating.record(training["ratings"], key, start, rival, rival_rd, score, ref)
    store.save_training(training)
    return change


def pgn_of(s: Dict[str, Any]) -> str:
    game = chess.pgn.Game()
    you, bot = "Você", (BOT_BY_ID.get(s.get("bot")) or {}).get("name", "Adversário")
    names = {"white": "Brancas", "black": "Pretas"}
    if s["kind"] in ("play", "endgame"):
        names = {"white": you, "black": bot} if s["color"] == "white" else {"white": bot, "black": you}
    if s["kind"] in ("friend", "import"):
        names = {s["color"]: s["names"]["host"], other_side(s["color"]): s["names"]["guest"]}
    game.headers.update(
        {
            "Event": s["title"],
            "Site": "Chess Coach",
            "Date": s["created_at"][:10].replace("-", "."),
            "White": names["white"],
            "Black": names["black"],
            "Result": (s.get("outcome") or {}).get("result", "*"),
        }
    )
    if s.get("headers"):
        game.headers.update(s["headers"])
    if s["initial_fen"] != chess.STARTING_FEN:
        game.headers["FEN"] = s["initial_fen"]
        game.headers["SetUp"] = "1"
    if s.get("chess960"):
        game.headers["Variant"] = "Chess960"
    if s.get("clock"):
        game.headers["TimeControl"] = f"{s['clock']['initial']}+{s['clock']['inc']}"
    node: chess.pgn.GameNode = game
    for m in s["moves"]:
        node = node.add_variation(chess.Move.from_uci(m["uci"]))
        fb = m.get("feedback")
        if fb and fb["code"] in coach.BAD:
            node.comment = f"{fb['label']}. {fb['text']}"
        if m.get("clock"):
            node.set_clock(m["clock"][m["color"]])
    return str(game)


def opening_of(s: Dict[str, Any]) -> Optional[Dict[str, str]]:
    if s["initial_fen"] != chess.STARTING_FEN:
        return None
    return eco_db.lookup_history([m["uci"] for m in s["moves"]])


def view(s: Dict[str, Any], **extra: Any) -> Dict[str, Any]:
    """Sessão como o navegador a vê."""
    out = {k: v for k, v in s.items() if k != "queue"}
    if s["kind"] == "puzzles":
        out.update(puzzle_view(s))
    else:
        out["position"] = position(board_at(s))
        out["opening"] = opening_of(s)
        out["checkpoints"] = s.get("checkpoints", [])
        out["variations"] = variations(s["id"])
        out["clock_now"] = clock_view(s)
    if s["kind"] == "opening":
        line = s["line"]
        ply = len(s["moves"])
        out["next"] = line[ply] if s["guided"] and ply < len(line) else None
        out["idea"] = OPENING_BY_ID[s["ref"]]["idea"]
        if s["status"] == "finished":
            plan = opening_plan(store.all_sessions())
            out["due"] = plan[s["ref"]]["due"]
            out["due_next"] = next(iter(openings_due(plan)), None)
    if s["kind"] == "endgame":
        out["idea"] = ENDGAME_BY_ID[s["ref"]]["idea"]
    out.update(extra)
    return out


def variations(sid: str) -> List[Dict[str, Any]]:
    return [
        {**brief(s), "from_ply": s["parent"]["ply"]}
        for s in store.all_sessions()
        if (s.get("parent") or {}).get("id") == sid
    ]


def brief(s: Dict[str, Any]) -> Dict[str, Any]:
    out = {
        k: s.get(k)
        for k in ("id", "kind", "title", "status", "color", "created_at", "updated_at", "outcome", "success", "bot",
                  "parent", "label", "versus")
    }
    out["view"] = s.get("color") or "white"  # lado de baixo na miniatura
    out["plies"] = len(s["moves"])
    out["checkpoints"] = len(s.get("checkpoints", []))
    out["fen"] = s["moves"][-1]["fen"] if s["moves"] else s["initial_fen"]
    if s.get("summary") and s.get("color"):
        out["accuracy"] = s["summary"][s["color"]]["accuracy"]
    if s["kind"] == "puzzles":
        out["solved"] = sum(r["ok"] for r in s["results"])
        out["total"] = len(s["results"]) if s.get("rush") else len(s["queue"])
        out["rush"] = bool(s.get("rush"))
        if s.get("rush") and s["status"] == "active" and rush_left(s) <= 0:
            out["status"] = "finished"
        out["fen"] = s["queue"][min(s["index"], len(s["queue"]) - 1)]["fen"]
        out["view"] = side(chess.Board(out["fen"]).turn)
    return out


def write_live(s: Dict[str, Any], analysis: Dict[str, Any]) -> None:
    """Grava a posição atual em games/ para coach_cli.py e outras ferramentas."""
    board = board_at(s)
    values = {p: v for p, v in coach.VALUES.items() if v}
    white, black = (
        sum(len(board.pieces(p, c)) * v for p, v in values.items()) for c in (chess.WHITE, chess.BLACK)
    )
    pgn = pgn_of(s)
    end = outcome_of(board)
    feedback = s["moves"][-1].get("feedback") if s["moves"] else None
    live = {
        "updated_at": store.now(),
        "session_id": s["id"],
        "session_kind": s["kind"],
        "user_color": s.get("color"),
        "fen": board.fen(),
        "initial_fen": s["initial_fen"],
        "turn": side(board.turn),
        "fullmove_number": board.fullmove_number,
        "in_check": board.is_check(),
        "game_over": end is not None,
        "result": end["result"] if end else "*",
        "material": {"white": white, "black": black, "balance": white - black},
        "opening": opening_of(s),
        "book_moves": polyglot_mgr.lookup(board),
        "uci_moves": [m["uci"] for m in s["moves"]],
        "san_moves": [m["san"] for m in s["moves"]],
        "pgn": pgn,
        "board_ascii": str(board),
        "analysis": analysis,
        "last_move_feedback": {"san": s["moves"][-1]["san"], **feedback} if feedback else None,
    }
    store.write_text(LIVE_STATE_PATH, json.dumps(live, ensure_ascii=False, indent=2))
    store.write_text(LIVE_PGN_PATH, pgn + "\n")


# --- Requisições ---------------------------------------------------------------


class CreateRequest(BaseModel):
    kind: str
    color: str = "white"  # white, black ou random
    bot: int = 3
    coach: bool = True
    ref: Optional[str] = None  # abertura ou final escolhido
    guided: bool = False
    fen: Optional[str] = None
    pgn: Optional[str] = None
    moves: List[str] = Field(default_factory=list)
    count: int = 5
    level: Optional[int] = None
    source: str = "mix"  # mix, mine ou missed (os perdidos na sessão `game` contra o relógio)
    theme: Optional[str] = None  # tipo de problema, de PUZZLE_TYPES
    rush: Optional[int] = None  # segundos, para resolver problemas contra o relógio
    time: str = "none"
    chess960: bool = False
    versus: bool = False  # sem ajuda e valendo rating
    game: Optional[str] = None  # só os erros desta partida


class OnlineRequest(BaseModel):
    site: str = Field(max_length=20)
    name: str = Field(max_length=60)


class ImportRequest(BaseModel):
    """Uma partida como veio de /api/online."""

    site: str = Field(max_length=20)
    url: str = Field(max_length=200)
    color: str = Field(pattern="^(white|black)$")
    white: str = Field(max_length=60)
    black: str = Field(max_length=60)
    winner: Optional[str] = Field(default=None, pattern="^(white|black)$")
    reason: str = Field(max_length=60)
    played_at: datetime
    speed: str = Field(max_length=40)
    pgn: str = Field(max_length=200_000)


class MoveRequest(BaseModel):
    uci: str
    ply: int


class PlyRequest(BaseModel):
    ply: int


class CheckpointRequest(BaseModel):
    ply: int
    name: str = Field(default="", max_length=60)


class BranchRequest(BaseModel):
    ply: int
    kind: str = "play"  # play continua contra um adversário; analysis abre no tabuleiro livre
    bot: Optional[int] = None
    color: Optional[str] = None
    move: Optional[str] = None  # primeiro lance da variante


class ExplainRequest(BaseModel):
    fen: str
    color: str = "white"
    chess960: bool = False
    you: bool = True  # falso na análise livre, em que ninguém é "você"


class FriendRequest(BaseModel):
    name: str = Field(default="", max_length=60)
    color: str = "random"
    eval_bar: bool = False
    time: str = "none"
    chess960: bool = False
    address: Optional[str] = None
    session: Optional[str] = None  # reabre o convite de uma partida já criada


class JoinRequest(BaseModel):
    code: str = Field(max_length=20)
    name: str = Field(default="", max_length=60)


class NoteRequest(BaseModel):
    date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    text: str = Field(max_length=2000)


class HintRequest(BaseModel):
    level: int = 1


class ProfileRequest(BaseModel):
    profile: str


class AnalyzeRequest(BaseModel):
    fen: str
    chess960: bool = False
    time_limit: float = 0.8


class PortRequest(BaseModel):
    port: int


class PrefsRequest(BaseModel):
    updates: Optional[bool] = None
    backup: Optional[bool] = None


class BooksRequest(BaseModel):
    names: List[str] = Field(max_length=10)


class BookRequest(BaseModel):
    name: str


class UserRequest(BaseModel):
    name: str = Field(max_length=60)
    piece: str = "K"


class SetupRequest(UserRequest):
    profile: str
    aim: str
    lang: str = Field(pattern=r"^[a-z]{2}$")


class LookRequest(BaseModel):
    theme: str = Field(pattern=r"^[a-z]{1,20}$")
    board: str = Field(pattern=r"^[a-z]{1,20}$")
    lang: Optional[str] = Field(default=None, pattern=r"^[a-z]{2}$")


class GoalsRequest(BaseModel):
    puzzles: int = Field(ge=0, le=30)
    openings: int = Field(ge=0, le=10)
    games: int = Field(ge=0, le=10)
    days: int = Field(ge=1, le=7)


# --- Usuários ------------------------------------------------------------------


def user_fields(req: UserRequest) -> Dict[str, str]:
    name = lan.clean_name(req.name, "")
    if not name:
        raise bad("Escreva um nome.")
    if req.piece not in tuple(PIECES):
        raise bad("Avatar desconhecido.")
    return {"name": name, "piece": req.piece}


def find_user(users: List[Dict[str, Any]], uid: str) -> Dict[str, Any]:
    for user in users:
        if user["id"] == uid:
            return user
    raise KeyError(uid)


def remember(response: Response, uid: str) -> None:
    response.set_cookie(USER_COOKIE, uid, max_age=365 * 86400, httponly=True, samesite="lax")


@app.get("/api/users")
def api_users() -> Dict[str, Any]:
    users, current = store.load_users(), store.USER.get()
    lang = next((u.get("lang") for u in users if u["id"] == current), None)
    if current and not lang and store.load_training()["profile"]:
        lang = "pt"  # já treinava quando só havia português
    return {"users": users, "current": current, "lang": lang}


@app.post("/api/users")
def api_user_create(req: UserRequest, response: Response) -> Dict[str, Any]:
    with store.LOCK:
        users = store.load_users()
        user = {"id": secrets.token_hex(4), **user_fields(req)}
        store.save_users(users + [user])
    remember(response, user["id"])
    return user


@app.post("/api/users/{uid}")
def api_user_edit(uid: str, req: UserRequest) -> Dict[str, Any]:
    with store.LOCK:
        users = store.load_users()
        user = find_user(users, uid)
        user.update(user_fields(req))
        store.save_users(users)
    return user


@app.post("/api/users/{uid}/enter")
def api_user_enter(uid: str, response: Response) -> Dict[str, Any]:
    user = find_user(store.load_users(), uid)
    remember(response, uid)
    return user


@app.delete("/api/users/{uid}")
def api_user_delete(uid: str) -> Dict[str, Any]:
    with store.LOCK:
        users = store.load_users()
        find_user(users, uid)
        if len(users) == 1:
            raise bad("Este é o único usuário.", 409)
        if ROOM and ROOM.owner == uid:
            close_room()
        store.save_users([u for u in users if u["id"] != uid])
        store.delete_user_data(uid)
    return {"ok": True}


@app.post("/api/look")
def api_look(req: LookRequest) -> Dict[str, Any]:
    """Tema, tabuleiro e idioma de quem está treinando. As opções ficam em look.js e i18n.js."""
    with store.LOCK:
        users = store.load_users()
        find_user(users, store.USER.get() or "").update(req.model_dump(exclude_none=True))
        store.save_users(users)
    return {"ok": True}


@app.post("/api/setup")
def api_setup(req: SetupRequest) -> Dict[str, Any]:
    """Configuração inicial: nome, avatar, idioma, nível e metas de uma vez."""
    fields = user_fields(req)
    if req.profile not in PROFILES:
        raise bad("Perfil desconhecido.")
    if req.aim not in AIMS:
        raise bad("Objetivo desconhecido.")
    with store.LOCK:
        users = store.load_users()
        find_user(users, store.USER.get() or "").update(fields, lang=req.lang)
        store.save_users(users)
        training = store.load_training()
        training.update(profile=req.profile, goals=dict(AIMS[req.aim]["goals"]))
        store.save_training(training)
    return {"ok": True}


@app.post("/api/goals")
def api_goals(req: GoalsRequest) -> Dict[str, Any]:
    if not (req.puzzles or req.openings or req.games):
        raise bad("Escolha pelo menos uma atividade por dia.")
    with store.LOCK:
        training = store.load_training()
        training["goals"] = req.model_dump()
        store.save_training(training)
    return training["goals"]


# --- Início e conteúdo ---------------------------------------------------------


def progress_overview(sessions: List[Dict[str, Any]], training: Dict[str, Any]) -> Dict[str, Any]:
    today = date.today()
    days = set()
    solved_today = opening_today = game_today = 0
    for s in sessions:
        done = s.get("finished_at")
        if s["kind"] == "puzzles":
            for r in s["results"]:
                days.add(r["at"][:10])
                solved_today += r["at"][:10] == today.isoformat()
        if done and s["kind"] not in ("puzzles", "import"):  # partidas de outro site não são treino de hoje
            days.add(done[:10])
            if done[:10] == today.isoformat():
                opening_today += s["kind"] == "opening"
                game_today += s["kind"] == "play"
    # A sequência continua valendo se o treino de hoje ainda não começou.
    cursor = today if today.isoformat() in days else today - timedelta(days=1)
    streak = 0
    while cursor.isoformat() in days:
        streak += 1
        cursor -= timedelta(days=1)
    goals = {**store.GOALS, **training["goals"]}
    monday = (today - timedelta(days=today.weekday())).isoformat()

    games = [s for s in sessions if s["kind"] == "play" and s["status"] == "finished" and not s.get("parent")]
    wins = sum(s["outcome"]["winner"] == s["color"] for s in games)
    draws = sum(s["outcome"]["winner"] is None for s in games)
    acc = [
        s["summary"][s["color"]]["accuracy"]
        for s in games
        if s.get("summary") and s["summary"][s["color"]]["accuracy"] is not None
    ][:10]
    results = [r for s in sessions if s["kind"] == "puzzles" and not s.get("rush") for r in s["results"]]
    due = [p for p in training["mine"] if is_due(training, p["id"])]
    return {
        "streak": streak,
        "games": len(games),
        "wins": wins,
        "draws": draws,
        "losses": len(games) - wins - draws,
        "accuracy": round(sum(acc) / len(acc), 1) if acc else None,
        "rush": {str(limit): rush_best(sessions, limit) for limit in RUSH_LIMITS},
        "puzzles_solved": sum(r["ok"] for r in results),
        "puzzles_tried": len(results),
        "mistakes_due": len(due),
        "openings_due": len(openings_due(opening_plan(sessions))),
        "today": {
            "puzzles": min(solved_today, goals["puzzles"]),
            "openings": min(opening_today, goals["openings"]),
            "games": min(game_today, goals["games"]),
        },
        "goals": goals,
        "week": sum(monday <= d <= today.isoformat() for d in days),
    }


def opening_plan(sessions: List[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    """Revisão espaçada das aberturas, a partir das linhas já concluídas.

    Quem aprende uma linha a pratica no dia seguinte. Sem erros, ela volta cada vez mais
    tarde; com erro, volta no dia seguinte.
    """
    plan: Dict[str, Dict[str, Any]] = {}
    drills = [s for s in sessions if s["kind"] == "opening" and s["status"] == "finished" and s["ref"] in OPENING_BY_ID]
    for s in sorted(drills, key=lambda s: s["finished_at"]):
        p = plan.setdefault(s["ref"], {"streak": 0, "errors": 0, "due": None})
        if s["guided"]:
            days = None if p["due"] else 1  # rever a explicação não adia a prática
        else:
            p["errors"] += s["errors"]
            p["streak"] = 0 if s["errors"] else p["streak"] + 1
            days = REVIEW_DAYS[min(p["streak"], len(REVIEW_DAYS)) - 1] if p["streak"] else 1
        if days:
            p["due"] = (date.fromisoformat(s["finished_at"][:10]) + timedelta(days=days)).isoformat()
    return plan


def openings_due(plan: Dict[str, Dict[str, Any]]) -> List[str]:
    """As que já venceram, começando pelas que você mais erra."""
    today = date.today().isoformat()
    return sorted((o for o, p in plan.items() if p["due"] <= today), key=lambda o: (-plan[o]["errors"], plan[o]["due"]))


def suggested_bot(sessions: List[Dict[str, Any]], profile: Dict[str, Any]) -> int:
    """Sobe após duas vitórias seguidas contra o mesmo adversário, desce após três derrotas."""
    games = [s for s in sessions if s["kind"] == "play" and s["status"] == "finished" and not s.get("parent")]
    if not games:
        return profile["bot"]
    bot = games[0]["bot"]
    streak = []
    for s in games:
        if s["bot"] != bot:
            break
        streak.append(s["outcome"]["winner"])
    colors = [s["color"] for s in games]
    order = [b["id"] for b in BOTS if "engine" not in b]
    if bot not in order:  # os outros motores são escolha do usuário; a escada termina no Stockfish
        return bot if rivals.installed(BOT_BY_ID[bot]) and not all(w and w != c for w, c in zip(streak[:3], colors)) else order[-1]
    if len(streak) >= 2 and all(w == c for w, c in zip(streak[:2], colors)):
        return order[min(len(order) - 1, order.index(bot) + 1)]
    if len(streak) >= 3 and all(w and w != c for w, c in zip(streak[:3], colors)):
        return order[max(0, order.index(bot) - 1)]
    return bot


@app.get("/api/about")
def api_about() -> Dict[str, Any]:
    return {"version": app.version}


@app.get("/api/update")
def api_update(now: bool = False) -> Dict[str, Any]:
    return updates.check(app.version, now)


@app.get("/api/prefs")
def api_prefs() -> Dict[str, Any]:
    return prefs.view()


@app.post("/api/prefs")
def api_prefs_set(req: PrefsRequest) -> Dict[str, Any]:
    for key, value in req.model_dump(exclude_none=True).items():
        prefs.put(key, value)
    if req.backup:
        try:
            prefs.backup()
        except OSError:
            raise bad("Não consegui gravar a cópia no OneDrive. Tente de novo.")
    return prefs.view()


@app.post("/api/port")
def api_port(req: PortRequest) -> Dict[str, Any]:
    if not 1024 <= req.port <= 65535:
        raise bad("Escolha uma porta entre 1024 e 65535.")
    if req.port in prefs.UNSAFE:
        raise bad("Os navegadores bloqueiam essa porta. Escolha outra.")
    prefs.put_port(req.port)
    return prefs.view()


@app.post("/api/folder")
def api_folder() -> Dict[str, Any]:
    """Abre a pasta dos dados no Windows; nos outros sistemas a tela só mostra o caminho."""
    if os.name != "nt":
        raise bad("Abra a pasta pelo caminho mostrado.")
    os.startfile(store.DATA_DIR)
    return {}


@app.get("/api/home")
def api_home() -> Dict[str, Any]:
    sessions = store.all_sessions()
    training = store.load_training()
    profile = PROFILES.get(training["profile"] or "casual")
    drilled: Dict[str, int] = {}
    mastered: List[str] = []
    for s in sessions:
        if s["kind"] == "opening" and s["status"] == "finished":
            drilled[s["ref"]] = drilled.get(s["ref"], 0) + 1
            if not s["guided"] and not s["errors"] and s["ref"] not in mastered:
                mastered.append(s["ref"])
    level = min(4, profile["puzzles"])
    fitting = [o for o in OPENINGS if o["level"] <= level]
    plan = opening_plan(sessions)
    due = openings_due(plan)
    next_opening = OPENING_BY_ID[due[0]] if due else min(
        fitting, key=lambda o: (o["id"] in mastered, drilled.get(o["id"], 0), -o["level"])
    )
    return {
        "user": find_user(store.load_users(), store.USER.get() or ""),
        "profile": training["profile"],
        "profiles": [{"id": k, **v} for k, v in PROFILES.items()],
        "aims": [{"id": k, **v} for k, v in AIMS.items()],
        "stats": progress_overview(sessions, training),
        "recent": [brief(s) for s in sessions[:6]],
        "resume": next(
            (brief(s) for s in sessions if s["status"] == "active" and s["kind"] != "analysis" and not s.get("rush")), None
        ),
        "suggest": {"bot": suggested_bot(sessions, profile), "opening": next_opening["id"], "puzzle_level": level},
        "bots": [{**b, "missing": not rivals.installed(b)} for b in BOTS if "engine" not in b or b["engine"] in rivals.setups],
        "lessons": {"done": len(set(training.get("lessons", {})) & set(LESSON_BY_ID)), "total": len(LESSONS)},
        "times": TIMES,
        "ratings": rating.table(training["ratings"]),
        "openings": [
            {**o, "drills": drilled.get(o["id"], 0), "mastered": o["id"] in mastered,
             "due": plan.get(o["id"], {}).get("due")} for o in OPENINGS
        ],
        "openings_due": due,
        "accounts": training.get("accounts", {}),
        "puzzle_types": puzzle_menu(),
        "endgames": [
            {**e, "done": any(s["kind"] == "endgame" and s["ref"] == e["id"] and s.get("success") for s in sessions)}
            for e in ENDGAMES
        ],
        "books": polyglot_mgr.list_books(),
    }


@app.post("/api/profile")
def api_profile(req: ProfileRequest) -> Dict[str, Any]:
    if req.profile not in PROFILES:
        raise bad("Perfil desconhecido.")
    with store.LOCK:
        training = store.load_training()
        training["profile"] = req.profile
        store.save_training(training)
    return {"ok": True}


@app.get("/api/progress")
def api_progress() -> Dict[str, Any]:
    def name(s: Dict[str, Any]) -> Optional[str]:
        return (opening_of(s) or {}).get("name")

    return progress.build(store.all_sessions(), store.load_training(), PACK, name)


@app.post("/api/note")
def api_note(req: NoteRequest) -> Dict[str, Any]:
    with store.LOCK:
        training = store.load_training()
        if req.text.strip():
            training["notes"][req.date] = req.text.strip()
        else:
            training["notes"].pop(req.date, None)
        store.save_training(training)
    return {"ok": True}


@app.get("/api/engine")
def api_engine() -> Dict[str, Any]:
    return engine_setup.view()


@app.post("/api/engine")
def api_engine_retry() -> Dict[str, Any]:
    engine_setup.start()
    return engine_setup.view()


def need_rival(bot: Dict[str, Any]) -> EngineManager:
    """O motor que joga por este adversário."""
    if "engine" not in bot:
        return engine_mgr
    if not rivals.installed(bot):
        raise bad("Este motor não está instalado. Baixe-o na página Jogar.", 409)
    return rivals.setups[bot["engine"]].engine


@app.get("/api/rivals")
def api_rivals() -> Dict[str, Any]:
    return {k: {**s.view(), **{f: rivals.RIVALS[k][f] for f in ("license", "home")}} for k, s in rivals.setups.items()}


@app.post("/api/rivals/{key}")
def api_rival_download(key: str) -> Dict[str, Any]:
    rivals.setups[key].start()
    return api_rivals()


@app.get("/api/explorer")
def api_explorer(play: str = "", quick: bool = False) -> Dict[str, Any]:
    """Posição depois dos lances e o que os mestres jogaram nela."""
    moves = [m for m in play.split(",") if m][:60]
    board = chess.Board()
    line = []
    for uci in moves:
        try:
            line.append(board.san(board.parse_uci(uci)))
            board.push_uci(uci)
        except ValueError:
            raise bad("Lance ilegal na sequência.")
    out = {"moves": moves, "san": line, "position": position(board), "opening": eco_db.lookup_history(moves),
           "book": polyglot_mgr.lookup(board), "masters": None, "error": ""}
    if quick:  # só a posição, para mostrar enquanto as partidas são buscadas
        return out
    try:
        out["masters"] = explorer.masters(board)
    except online.OnlineError as exc:
        out["error"] = str(exc)
    return out


@app.get("/api/lessons")
def api_lessons() -> List[Dict[str, Any]]:
    done = store.load_training().get("lessons", {})
    return [{**{k: v for k, v in x.items() if k != "steps"}, "steps": len(x["steps"]), "done": x["id"] in done,
             "fen": next(s["fen"] for s in x["steps"][::-1] if "fen" in s)} for x in LESSONS]


@app.get("/api/lessons/{lid}")
def api_lesson(lid: str) -> Dict[str, Any]:
    """Os passos com as posições prontas para o tabuleiro."""
    lesson = LESSON_BY_ID[lid]
    board, steps = chess.Board(), []
    for s in lesson["steps"]:
        if "fen" in s:
            board = chess.Board(s["fen"])
        step = {k: s[k] for k in ("text", "arrows", "find", "hint", "done", "reply") if k in s}
        step["position"] = position(board)
        if "find" in s:
            step["after"] = {}
            for uci in s["find"]:
                played = board.copy()
                san = [played.san(chess.Move.from_uci(uci))]
                played.push_uci(uci)
                after = {"san": san[0], "position": position(played)}
                if "reply" in s:
                    after["reply_san"] = played.san(chess.Move.from_uci(s["reply"]))
                    played.push_uci(s["reply"])
                    after["replied"] = position(played)
                step["after"][uci] = after
                if uci == s["find"][0]:
                    following = played
            board = following
        steps.append(step)
    order = [x["id"] for x in LESSONS]
    later = order[order.index(lid) + 1:]
    return {**lesson, "steps": steps, "next": later[0] if later else None}


@app.post("/api/lessons/{lid}")
def api_lesson_done(lid: str) -> Dict[str, Any]:
    if lid not in LESSON_BY_ID:
        raise bad("Não encontrado.", 404)
    with store.LOCK:
        training = store.load_training()
        training.setdefault("lessons", {}).setdefault(lid, store.now())
        store.save_training(training)
    return {"ok": True}


def books_view() -> Dict[str, Any]:
    return {"books": polyglot_mgr.list_books(), "folder": str(polyglot_mgr.book_dir), "store": bookstore.view(polyglot_mgr)}


@app.get("/api/books")
def api_books() -> Dict[str, Any]:
    polyglot_mgr.scan()
    return books_view()


@app.post("/api/books")
async def api_book_add(name: str, request: Request) -> Dict[str, Any]:
    """Recebe o arquivo .bin no corpo da requisição."""
    # Este tipo obriga outros sites a pedir permissão ao navegador, que não é dada.
    if request.headers.get("content-type") != "application/octet-stream":
        raise bad("Envie o arquivo do livro.", 415)
    if not re.fullmatch(r"[\w()-][\w .()-]{0,80}\.bin", name, re.IGNORECASE):
        raise bad("O livro precisa ser um arquivo .bin.")
    data = bytearray()
    async for chunk in request.stream():
        data += chunk
        if len(data) > MAX_BOOK:
            raise bad("Esse arquivo é grande demais. O limite é 200 MB.", 413)
    if not polyglot_mgr.add(name, bytes(data)):
        raise bad("Esse arquivo não é um livro Polyglot. Ele pode ter vindo incompleto.")
    return books_view()


@app.post("/api/books/download")
def api_books_download(req: BooksRequest) -> Dict[str, Any]:
    """Começa a baixar em segundo plano; o andamento aparece em /api/books."""
    bookstore.start(req.names, polyglot_mgr)
    return books_view()


@app.post("/api/book")
def api_book(req: BookRequest) -> Dict[str, Any]:
    if not polyglot_mgr.set_active(req.name):
        raise bad("Livro não encontrado.", 404)
    return books_view()


# --- Sessões -------------------------------------------------------------------


@app.get("/api/sessions")
def api_sessions() -> List[Dict[str, Any]]:
    return [brief(s) for s in store.all_sessions()]


@app.get("/api/sessions/{sid}")
def api_session(sid: str) -> Dict[str, Any]:
    with store.LOCK:
        s = store.load_session(sid)
        resume_clock(s)
        flag_fell(s)
        rush_over(s)
        return view(s)


@app.delete("/api/sessions/{sid}")
def api_delete(sid: str) -> Dict[str, Any]:
    s = store.load_session(sid)
    if s.get("versus") and s["status"] == "active" and len(s["moves"]) >= 2:
        give_up(sid)  # apagar não livra da derrota
    if ROOM and ROOM.session == sid:
        close_room()
    store.delete_session(sid)
    return {"ok": True}


@app.get("/api/sessions/{sid}/pgn")
def api_pgn(sid: str) -> PlainTextResponse:
    s = store.load_session(sid)
    if s["kind"] == "puzzles":
        raise bad("Sessões de problemas não têm PGN.")
    return PlainTextResponse(
        pgn_of(s) + "\n", headers={"Content-Disposition": f'attachment; filename="chess-coach-{sid}.pgn"'}
    )


@app.post("/api/sessions")
def api_create(req: CreateRequest) -> Dict[str, Any]:
    if req.color not in ("white", "black", "random"):
        raise bad("Cor inválida.")
    if req.kind in ("play", "endgame"):
        find_stockfish()  # o treinador precisa dele, mesmo contra outro motor
    color = random.choice(["white", "black"]) if req.color == "random" else req.color
    s: Dict[str, Any] = {
        "id": store.new_id(),
        "kind": req.kind,
        "created_at": store.now(),
        "status": "active",
        "initial_fen": chess.STARTING_FEN,
        "moves": [],
        "color": color,
        "coach": req.coach,
    }
    if req.kind == "play":
        bot = BOT_BY_ID.get(req.bot)
        if not bot:
            raise bad("Adversário desconhecido.")
        need_rival(bot)
        s.update(title=f"Partida contra {bot['name']}", bot=req.bot, versus=req.versus)
        s["coach"] = req.coach and not req.versus
        setup_game(s, req.time, req.chess960)
        replay(s, req.moves)
    elif req.kind == "endgame":
        e = ENDGAME_BY_ID[req.ref or ""]
        s.update(title=e["name"], ref=e["id"], goal=e["goal"], color=e["color"], initial_fen=e["fen"], bot=8)
    elif req.kind == "opening":
        o = OPENING_BY_ID[req.ref or ""]
        board = chess.Board()
        line = [board.push_san(san).uci() for san in o["line"].split()]
        s.update(title=o["name"], ref=o["id"], color=o["color"], line=line, guided=req.guided, errors=0)
    elif req.kind == "analysis":
        s["color"] = None
        s["title"] = "Análise"
        if req.pgn:
            import_pgn(s, req.pgn)
        else:
            if req.fen:
                s["initial_fen"] = parse_fen(req.fen).fen()
            replay(s, req.moves)
    elif req.kind == "puzzles":
        build_rush(s, req.rush) if req.rush else build_queue(s, req)
    else:
        raise bad("Tipo de sessão desconhecido.")
    store.save_session(s)
    return view(s)


def replay(s: Dict[str, Any], moves: List[str], board: Optional[chess.Board] = None) -> None:
    board = board or board_at(s, 0)
    for uci in moves:
        try:
            move = chess.Move.from_uci(uci)
        except ValueError:
            raise bad("Lance inválido.")
        if move not in board.legal_moves:
            raise bad("Lance ilegal na sequência.")
        add_move(s, board, move)


def import_pgn(s: Dict[str, Any], text: str) -> None:
    game = chess.pgn.read_game(io.StringIO(text))
    if game is None or game.errors or (not game.variations and "[" not in text):
        raise bad("Não consegui ler esse PGN. Confira se ele está completo.")
    board = game.board()
    s["initial_fen"], s["chess960"] = board.fen(), board.chess960
    for move in game.mainline_moves():
        add_move(s, board, move)
    white, black = game.headers.get("White", "?"), game.headers.get("Black", "?")
    if (white, black) != ("?", "?"):
        s["title"] = f"{white} x {black}"
    s["headers"] = {k: game.headers[k] for k in ("White", "Black", "Date", "Result") if k in game.headers}


@app.post("/api/online")
def api_online(req: OnlineRequest) -> List[Dict[str, Any]]:
    """Lista as últimas partidas públicas de um jogador. Nada é salvo além do nome."""
    name = req.name.strip()
    try:
        games = online.fetch(req.site, name)
    except online.OnlineError as exc:
        raise bad(str(exc))
    with store.LOCK:
        training = store.load_training()
        training.setdefault("accounts", {})[req.site] = name
        store.save_training(training)
    known = {s["url"]: s["id"] for s in store.all_sessions() if s["kind"] == "import"}
    return [{**g, "session": known.get(g["url"])} for g in games]


@app.post("/api/import")
def api_import(req: ImportRequest) -> Dict[str, Any]:
    """Guarda uma partida de outro site, para o treinador revisar como se fosse daqui."""
    if req.site not in online.SITES or not req.url.startswith(online.URLS[req.site]):
        raise bad("Partida de um site desconhecido.")
    played = req.played_at.replace(tzinfo=None).isoformat(timespec="seconds")
    foe = req.black if req.color == "white" else req.white
    with store.LOCK:
        for old in store.all_sessions():
            if old["kind"] == "import" and old["url"] == req.url:
                return view(old)
        s: Dict[str, Any] = {
            "id": store.new_id(),
            "kind": "import",
            "created_at": played,
            "finished_at": played,
            "status": "finished",
            "initial_fen": chess.STARTING_FEN,
            "moves": [],
            "color": req.color,
            "coach": True,
            "url": req.url,
            "names": {"host": req.white if req.color == "white" else req.black, "guest": foe},
            "label": f"{online.SITES[req.site]}, {req.speed.lower()}",
            "outcome": {
                "result": {"white": "1-0", "black": "0-1", None: "1/2-1/2"}[req.winner],
                "winner": req.winner,
                "reason": req.reason,
            },
        }
        import_pgn(s, req.pgn)
        if not s["moves"]:
            raise bad("Esta partida não tem lances.")
        s["title"] = f"Partida contra {foe}"
        store.save_session(s)
    return view(s)


def editable(sid: str) -> Dict[str, Any]:
    s = store.load_session(sid)
    if s["status"] != "active":
        raise bad("Esta sessão já terminou.", 409)
    return s


@app.post("/api/sessions/{sid}/move")
def api_move(sid: str, req: MoveRequest) -> Dict[str, Any]:
    return make_move(sid, req)


def make_move(sid: str, req: MoveRequest, guest: bool = False) -> Dict[str, Any]:
    with store.LOCK:
        s = editable(sid)
        if s["kind"] == "friend":
            if not (ROOM and ROOM.session == sid and ROOM.guest):
                raise bad("Espere seu amigo entrar na partida.", 409)
            ROOM.draw = None  # jogar recusa ou retira a proposta de empate
        if s["kind"] == "puzzles":
            raise bad("Use a rota de problemas.")
        if flag_fell(s):
            return view(s)
        if req.ply != len(s["moves"]):
            raise bad("A posição mudou. Recarregue a sessão.", 409)
        before = clock_view(s)
        board = board_at(s)
        try:
            move = chess.Move.from_uci(req.uci)
        except ValueError:
            raise bad("Lance inválido.")
        if move not in board.legal_moves:
            raise bad("Lance ilegal nesta posição.")
        mover = other_side(s["color"]) if guest else s["color"]
        if s["kind"] != "analysis" and side(board.turn) != mover:
            raise bad("Não é a sua vez.", 409)
        if s["kind"] == "opening":
            expected = chess.Move.from_uci(s["line"][len(s["moves"])])
            if move != expected:
                s["errors"] += 1
                missed = s.setdefault("missed", [])
                number = f"{board.fullmove_number}{'.' if board.turn else '...'}"
                name = f"{number} {coach.fig(board.san(expected), board.turn)}"
                if name not in missed:
                    missed.append(name)
                store.save_session(s)
                return view(
                    s,
                    wrong={
                        "text": f"{coach.fig(board.san(move), board.turn)} não é o lance desta linha. "
                        f"A linha segue com {coach.fig(board.san(expected), board.turn)}, que {coach.describe(board, expected)}.",
                        "uci": expected.uci(),
                    },
                )
            add_move(s, board, move)
            close_opening(s)
        else:
            add_move(s, board, move)
            press_clock(s, before)
            finish_if_over(s, board)
        store.save_session(s)
        return view(s)


def close_opening(s: Dict[str, Any]) -> None:
    if len(s["moves"]) >= len(s["line"]):
        s["status"] = "finished"
        s["finished_at"] = store.now()


@app.post("/api/sessions/{sid}/reply")
def api_reply(sid: str) -> Dict[str, Any]:
    """Lance do adversário (ou da linha de abertura)."""
    s = store.load_session(sid)
    board = board_at(s)
    if s["status"] != "active" or s["kind"] not in ("play", "endgame", "opening") or side(board.turn) == s["color"]:
        return view(s)
    if s["kind"] == "opening":
        uci = s["line"][len(s["moves"])]
    else:
        bot = BOT_BY_ID[s["bot"]]
        book_until = 0 if s["kind"] == "endgame" else (2 if bot["id"] <= 2 else 4 if bot["id"] <= 4 else 8)
        uci = polyglot_mgr.pick(board) if board.fullmove_number <= book_until and not board.chess960 else None
        uci = uci or need_rival(bot).bot_move(board, bot)
    with store.LOCK:
        fresh = store.load_session(sid)
        # O usuário pode ter desfeito ou desistido enquanto o motor pensava.
        if fresh["status"] != "active" or [m["uci"] for m in fresh["moves"]] != [m["uci"] for m in s["moves"]]:
            return view(fresh)
        if flag_fell(fresh):
            return view(fresh)
        before = clock_view(fresh)
        add_move(fresh, board, chess.Move.from_uci(uci))
        press_clock(fresh, before)
        if fresh["kind"] == "opening":
            close_opening(fresh)
        finish_if_over(fresh, board)
        store.save_session(fresh)
        return view(fresh)


@app.post("/api/sessions/{sid}/coach")
def api_coach(sid: str, req: PlyRequest) -> Dict[str, Any]:
    """Avalia o lance de número `ply` (1 = primeiro) e guarda o comentário."""
    s = store.load_session(sid)
    fair_play(s)
    if s["kind"] == "puzzles" or not 1 <= req.ply <= len(s["moves"]):
        raise bad("Lance inexistente.", 409)
    entry = s["moves"][req.ply - 1]
    board = board_at(s, req.ply - 1)
    move = chess.Move.from_uci(entry["uci"])
    before = engine_mgr.analyze(board)
    after_board = board.copy()
    after_board.push(move)
    after = engine_mgr.analyze(after_board)
    end = outcome_of(after_board)
    if end and not end["winner"] and not after["game_over"]:
        # Empate por repetição ou 50 lances: o motor não o vê só pela posição.
        after = {**after, "score": {"type": "cp", "value": 0, "cp_equiv": 0, "display": "0.00"}, "game_over": True}
    in_book = s["initial_fen"] == chess.STARTING_FEN and req.ply <= 30 and eco_db.lookup(after_board) is not None
    feedback = coach.judge(board, move, before, after, in_book, you=s["color"] is not None)
    with store.LOCK:
        s = store.load_session(sid)
        if req.ply > len(s["moves"]) or s["moves"][req.ply - 1]["fen"] != entry["fen"]:
            raise bad("O lance foi desfeito.", 409)
        s["moves"][req.ply - 1].update(feedback=feedback, eval=after["score"])
        store.save_session(s)
        if req.ply == len(s["moves"]):
            write_live(s, after)
    return {"ply": req.ply, "feedback": feedback, "eval": after["score"]}


@app.post("/api/sessions/{sid}/hint")
def api_hint(sid: str, req: HintRequest) -> Dict[str, Any]:
    s = editable(sid)
    fair_play(s)
    if s.get("rush"):
        raise bad("Contra o relógio não há dicas.", 403)
    if s["kind"] == "puzzles":
        item = s["queue"][s["index"]]
        board = chess.Board(item["fen"])
        for uci in item["solution"][: s["step"]]:
            board.push_uci(uci)
        best = chess.Move.from_uci(item["solution"][s["step"]])
        with store.LOCK:
            s = editable(sid)
            s["failed"] = True  # com dica, o problema volta para revisão
            store.save_session(s)
        name = coach.your(board.piece_type_at(best.from_square))
        square = chess.square_name(best.from_square)
        return {
            "text": f"{coach.fig(board.san(best), board.turn)} {coach.describe(board, best)}." if req.level >= 2
            else f"Olhe para {name} em {square}.",
            "from": square,
            "uci": best.uci() if req.level >= 2 else None,
        }
    board = board_at(s)
    if outcome_of(board) or (s["kind"] != "analysis" and side(board.turn) != s["color"]):
        raise bad("Não é a sua vez.", 409)
    return coach.hint(board, engine_mgr.analyze(board), req.level)


@app.post("/api/sessions/{sid}/undo")
def api_undo(sid: str) -> Dict[str, Any]:
    """Volta ao último momento em que era a vez do usuário."""
    with store.LOCK:
        s = store.load_session(sid)
        if s.get("versus"):
            raise bad("No modo versus não dá para voltar lances.", 403)
        if s["kind"] not in ("play", "endgame", "analysis") or not s["moves"]:
            raise bad("Não há lance para desfazer.")
        if s["kind"] == "analysis":
            s["moves"].pop()
        else:
            if not any(m["color"] == s["color"] for m in s["moves"]):
                raise bad("Não há lance para desfazer.")
            while s["moves"].pop()["color"] != s["color"]:
                pass
            s["takebacks"] = s.get("takebacks", 0) + 1
            s["status"] = "active"
            for key in ("outcome", "success", "finished_at", "summary"):
                s.pop(key, None)
            if s.get("clock"):
                full = s["clock"]["initial"]
                last = s["moves"][-1].get("clock") if s["moves"] else None
                s["clock"].update(last or {"white": full, "black": full}, since=time.time(), run=RUN)
        s["checkpoints"] = [c for c in s.get("checkpoints", []) if c["ply"] <= len(s["moves"])]
        store.save_session(s)
        return view(s)


@app.post("/api/sessions/{sid}/resign")
def api_resign(sid: str) -> Dict[str, Any]:
    return give_up(sid)


def give_up(sid: str, guest: bool = False) -> Dict[str, Any]:
    with store.LOCK:
        s = editable(sid)
        if s["kind"] not in ("play", "endgame", "friend"):
            raise bad("Esta sessão não permite desistir.")
        if flag_fell(s):
            return view(s)
        winner = s["color"] if guest else other_side(s["color"])
        finish(s, {"result": "1-0" if winner == "white" else "0-1", "winner": winner, "reason": "desistência"})
        store.save_session(s)
        return view(s)


@app.post("/api/sessions/{sid}/review")
def api_review(sid: str) -> Dict[str, Any]:
    """Fecha a revisão depois que todos os lances foram avaliados."""
    with store.LOCK:
        s = store.load_session(sid)
        if s["kind"] == "puzzles" or not s["moves"]:
            raise bad("Não há lances para revisar.")
        if any("feedback" not in m for m in s["moves"]):
            raise bad("Ainda há lances sem avaliação.", 409)
        s["summary"] = coach.summarize(s["moves"], s["color"])
        if s["kind"] in ("friend", "import"):
            s["summary"]["advice"] = s["summary"]["advice"].replace(coach.NEXT_LEVEL, "").strip()
        added = collect_mistakes(s) if s["kind"] in ("play", "friend", "import") else 0
        store.save_session(s)
        return view(s, new_mistakes=added)


# --- Checkpoints e variantes ---------------------------------------------------


@app.post("/api/sessions/{sid}/checkpoints")
def api_checkpoint(sid: str, req: CheckpointRequest) -> Dict[str, Any]:
    with store.LOCK:
        s = store.load_session(sid)
        if s["kind"] == "puzzles" or not 0 <= req.ply <= len(s["moves"]):
            raise bad("Não dá para marcar esta posição.")
        points = [c for c in s.get("checkpoints", []) if c["ply"] != req.ply]
        number = req.ply // 2 + 1
        points.append({"ply": req.ply, "name": req.name.strip() or f"Lance {number}", "at": store.now()})
        s["checkpoints"] = sorted(points, key=lambda c: c["ply"])
        store.save_session(s)
        return view(s)


@app.delete("/api/sessions/{sid}/checkpoints/{ply}")
def api_checkpoint_delete(sid: str, ply: int) -> Dict[str, Any]:
    with store.LOCK:
        s = store.load_session(sid)
        s["checkpoints"] = [c for c in s.get("checkpoints", []) if c["ply"] != ply]
        store.save_session(s)
        return view(s)


@app.post("/api/sessions/{sid}/branch")
def api_branch(sid: str, req: BranchRequest) -> Dict[str, Any]:
    """Abre uma variante a partir de um lance; a sessão original não muda."""
    src = store.load_session(sid)
    fair_play(src)
    if src["kind"] == "puzzles" or not 0 <= req.ply <= len(src["moves"]):
        raise bad("Lance inexistente.")
    if req.kind not in ("play", "analysis"):
        raise bad("Tipo de variante desconhecido.")
    board = board_at(src, req.ply)
    color = req.color or src.get("color") or side(board.turn)
    if color not in ("white", "black"):
        raise bad("Cor inválida.")
    if outcome_of(board):
        raise bad("A partida já terminou nesta posição.")
    s: Dict[str, Any] = {
        "id": store.new_id(),
        "kind": req.kind,
        "created_at": store.now(),
        "status": "active",
        "initial_fen": src["initial_fen"],
        "moves": src["moves"][: req.ply],
        "color": color if req.kind == "play" else None,
        "coach": src.get("coach", True) or bool(src.get("versus")),
        "chess960": src.get("chess960", False),
        "title": f"Variante de {(src.get('parent') or {}).get('title') or src['title']}",
        "parent": {"id": sid, "ply": req.ply, "title": (src.get("parent") or {}).get("title") or src["title"]},
    }
    if req.kind == "play":
        s["bot"] = req.bot or src.get("bot") or 3
        if s["bot"] not in BOT_BY_ID:
            raise bad("Adversário desconhecido.")
        need_rival(BOT_BY_ID[s["bot"]])
    if req.move:
        replay(s, [req.move], board)
        finish_if_over(s, board)
    store.save_session(s)
    return view(s)


@app.get("/api/sessions/{sid}/eval/{ply}")
def api_eval(sid: str, ply: int) -> Dict[str, Any]:
    """Avaliação rápida de uma posição, para a barra em tempo real."""
    s = store.load_session(sid)
    if s["kind"] == "puzzles" or not 0 <= ply <= len(s["moves"]):
        raise bad("Lance inexistente.", 409)
    if s["status"] == "active" and (s.get("versus") or (s["kind"] == "friend" and not s["eval_bar"])):
        raise bad("Esta partida é sem barra de avaliação.", 403)
    if ply and s["moves"][ply - 1].get("eval"):
        return s["moves"][ply - 1]["eval"]
    board = board_at(s, ply)
    end = outcome_of(board)
    if end and not end["winner"]:
        return {"type": "cp", "value": 0, "cp_equiv": 0, "display": "0.00"}
    return engine_mgr.analyze(board, time_limit=0.25, multipv=1)["score"]


@app.post("/api/explain")
def api_explain(req: ExplainRequest) -> Dict[str, Any]:
    """Vantagens, problemas, ameaça e plano na posição, do ponto de vista de `color`."""
    board = parse_fen(req.fen, req.chess960)
    color = req.color != "black"
    threat = None
    if board.turn == color and not board.is_check() and not board.is_game_over():
        passed = board.copy(stack=False)
        passed.push(chess.Move.null())
        if passed.is_valid():
            threat = engine_mgr.analyze(chess.Board(passed.fen(), chess960=req.chess960), time_limit=0.2, multipv=1)
    return coach.explain_position(board, engine_mgr.analyze(board), threat, color, req.you)


# --- Problemas -----------------------------------------------------------------


def collect_mistakes(s: Dict[str, Any]) -> int:
    """Transforma os erros do usuário em problemas para revisão espaçada."""
    training = store.load_training()
    known = {p["fen"] for p in training["mine"]}
    fen = s["initial_fen"]
    added = 0
    for i, m in enumerate(s["moves"]):
        fb = m["feedback"]
        if m["color"] == s["color"] and fb["code"] in ("mistake", "blunder") and fen not in known and (
            not s.get("chess960") or fen.split()[2] == "-"  # problemas usam o roque clássico
        ):
            training["mine"].append(
                {
                    "id": f"m-{s['id']}-{i + 1}",
                    "fen": fen,
                    "solution": [fb["best_uci"]],
                    "theme": "mine",
                    "level": 0,
                    "game": s["id"],
                    "played": m["san"],
                }
            )
            known.add(fen)
            added += 1
        fen = m["fen"]
    if added:
        store.save_training(training)
    return added


def is_due(training: Dict[str, Any], pid: str) -> bool:
    p = training["progress"].get(pid)
    return p is None or p["due"] <= date.today().isoformat()


def build_queue(s: Dict[str, Any], req: CreateRequest) -> None:
    training = store.load_training()
    seen = training["progress"]
    count = max(1, min(30, req.count))
    mine = [p for p in training["mine"] if not req.game or p["game"] == req.game]
    if req.game is None:
        mine = [p for p in mine if is_due(training, p["id"])]
    if req.source == "missed":
        source = store.load_session(req.game or "")
        queue = [PACK[r["id"]] for r in source.get("results", []) if not r["ok"] and r["id"] in PACK]
        if not queue:
            raise bad("Não há problemas perdidos nesta sessão.", 404)
        title = "Problemas perdidos"
    elif req.source == "mine":
        queue = mine[:count]
        if not queue:
            raise bad("Nenhum erro seu para rever agora.", 404)
        title = "Meus erros"
    else:
        if req.theme and req.theme not in PUZZLE_TYPES:
            raise bad("Tipo de problema desconhecido.")
        level = (None if req.theme else 2) if req.level is None else req.level or None  # 0 = todos
        pack = [p for p in PACK.values() if level in (None, p["level"]) and (not req.theme or req.theme in puzzle_types(p))]
        due = [p for p in pack if p["id"] in seen and is_due(training, p["id"])]
        new = [p for p in pack if p["id"] not in seen]
        random.shuffle(new)
        # Até um terço da sessão vem dos seus próprios erros; o resto, do nível escolhido.
        # Quem escolheu um tipo recebe só esse tipo.
        queue = ([] if req.theme else mine[: count // 3]) + due + new
        queue = queue[:count]
        if len(queue) < count:
            taken = {p["id"] for p in queue}
            rest = sorted(
                (p for p in pack if p["id"] not in taken), key=lambda p: seen.get(p["id"], {}).get("due", "")
            )
            queue += rest[: count - len(queue)]
        if not queue:
            raise bad("Não há problemas deste tipo neste nível.", 404)
        title = PUZZLE_TYPES[req.theme][0] if req.theme else "Problemas"
        title += f", nível {level}" if level else ""
    s.update(
        title=title,
        color=None,
        queue=[dict(p) for p in queue],
        theme=req.theme if req.source == "mix" else None,
        level=req.level,
        index=0,
        step=0,
        failed=False,
        solved_current=False,
        results=[],
        initial_fen=queue[0]["fen"],
    )


# --- Problemas contra o relógio -------------------------------------------------

RUSH_LIMITS = (180, 300)
RUSH_LIVES = 3
RUSH_STEPS = {1: 8, 2: 10, 3: 12}  # quantos de cada nível antes de subir


def build_rush(s: Dict[str, Any], limit: int) -> None:
    if limit not in RUSH_LIMITS:
        raise bad("Tempo inválido.")
    levels = {n: [p for p in PACK.values() if p["level"] == n] for n in (1, 2, 3, 4)}
    for group in levels.values():
        random.shuffle(group)
    queue = [p for n, k in RUSH_STEPS.items() for p in levels[n][:k]] + levels[4]
    queue += [p for n, k in reversed(list(RUSH_STEPS.items())) for p in levels[n][k:]]
    s.update(
        title=f"Contra o relógio, {limit // 60} min",
        color=None,
        queue=[dict(p) for p in queue],
        index=0,
        step=0,
        failed=False,
        solved_current=False,
        results=[],
        initial_fen=queue[0]["fen"],
        rush={"limit": limit, "started": time.time()},
    )


def rush_left(s: Dict[str, Any]) -> float:
    if "left" in s["rush"]:  # já terminou
        return s["rush"]["left"]
    return max(0.0, s["rush"]["limit"] - (time.time() - s["rush"]["started"]))


def rush_over(s: Dict[str, Any]) -> bool:
    """Encerra e grava a sessão contra o relógio quando o tempo acaba."""
    if not s.get("rush") or s["status"] != "active" or rush_left(s) > 0:
        return False
    s.update(status="finished", finished_at=store.now())
    store.save_session(s)
    return True


def rush_best(sessions: List[Dict[str, Any]], limit: int, skip: str = "") -> int:
    return max(
        (sum(r["ok"] for r in s["results"]) for s in sessions
         if (s.get("rush") or {}).get("limit") == limit and s["id"] != skip),
        default=0,
    )


def rush_solve(sid: str, req: MoveRequest) -> Dict[str, Any]:
    """Confere sem analisar: aqui cada segundo conta. Um erro passa ao próximo problema."""
    with store.LOCK:
        s = store.load_session(sid)
        if rush_over(s) or s["status"] != "active":
            return view(s, frames=[], correct=False)
        if req.ply != s["step"]:
            raise bad("A posição mudou. Recarregue a sessão.", 409)
        item, board = s["queue"][s["index"]], puzzle_board(s)
        try:
            move = chess.Move.from_uci(req.uci)
        except ValueError:
            raise bad("Lance inválido.")
        if move not in board.legal_moves:
            raise bad("Lance ilegal nesta posição.")
        expected = move.uci() == item["solution"][s["step"]]
        board.push(move)
        frames = [{"uci": move.uci(), "fen": board.fen()}]
        correct = expected or board.is_checkmate()
        s["step"] += 1
        if expected and s["step"] < len(item["solution"]):
            reply = item["solution"][s["step"]]
            board.push_uci(reply)
            frames.append({"uci": reply, "fen": board.fen()})
            s["step"] += 1
        else:
            s["results"].append(
                {"id": item["id"], "ok": correct, "how": "first" if correct else "missed", "at": store.now()}
            )
            lives = RUSH_LIVES - sum(not r["ok"] for r in s["results"])
            if lives <= 0 or s["index"] + 1 >= len(s["queue"]):
                s["rush"]["left"] = rush_left(s)
                s.update(status="finished", finished_at=store.now(), step=0)
            else:
                s.update(index=s["index"] + 1, step=0)
        store.save_session(s)
        return view(s, correct=correct, frames=frames)


THEMES = {
    "mate1": "Xeque-mate em 1",
    "mate2": "Xeque-mate em 2",
    "mate3": "Xeque-mate em 3",
    "material": "Ganhe material",
    "mate4": "Xeque-mate em 4",
    "mate5": "Xeque-mate em 5",
    "combo": "Combinação",
    "defense": "Salve a posição",
    "mine": "Corrija seu erro",
}

# Tipos que dá para escolher: nome e o que treina, na ordem da tela.
PUZZLE_TYPES = {
    "mate": ("Xeque-mate", "Termine a partida, em um lance ou mais."),
    "material": ("Ganhar material", "Encontre a peça que dá para ganhar."),
    "sacrifice": ("Sacrifício", "Entregue material para ganhar mais ou dar mate."),
    "long": ("Cálculo longo", "Quatro lances seus ou mais. Veja a linha inteira antes de jogar."),
    "fork": ("Garfo", "Uma peça ataca duas de uma vez."),
    "pin": ("Cravada", "A peça não pode sair, porque exporia o rei."),
    "skewer": ("Espeto", "A peça valiosa foge e a de trás cai."),
    "discovered": ("Ataque descoberto", "Uma peça sai da frente e abre o ataque de outra."),
    "quiet": ("Lance silencioso", "A chave não é um xeque nem uma captura."),
    "defense": ("Defesa", "Você está em apuros: ache o único lance que salva."),
    "trapped": ("Rei preso", "Mate do corredor ou sufocado: as próprias peças fecham a fuga."),
    "promotion": ("Promoção", "Leve o peão até o fim."),
    "endgame": ("Táticas de final", "Poucas peças no tabuleiro."),
}


def puzzle_types(p: Dict[str, Any]) -> set:
    main = {"mate": p["theme"][4:].isdigit(), "material": p["theme"] in ("material", "combo"),
            "defense": p["theme"] == "defense", "trapped": bool({"backrank", "smothered"} & set(p.get("tags", [])))}
    return {t for t, ok in main.items() if ok} | set(p.get("tags", []))


def puzzle_menu() -> List[Dict[str, Any]]:
    """Os tipos que têm problemas e quantos há em cada nível."""
    menu = []
    for pid, (name, about) in PUZZLE_TYPES.items():
        levels = [p["level"] for p in PACK.values() if pid in puzzle_types(p)]
        if levels:
            menu.append({"id": pid, "name": name, "about": about, "levels": {n: levels.count(n) for n in (1, 2, 3, 4)}})
    return menu


def puzzle_board(s: Dict[str, Any]) -> chess.Board:
    item = s["queue"][s["index"]]
    board = chess.Board(item["fen"])
    for uci in item["solution"][: s["step"]]:
        board.push_uci(uci)
    return board


def puzzle_view(s: Dict[str, Any]) -> Dict[str, Any]:
    item = s["queue"][s["index"]]
    board = puzzle_board(s)
    last = board.peek().uci() if board.move_stack else None
    return {
        "total": len(s["queue"]),
        "puzzle": {
            "id": item["id"],
            "theme": THEMES[item["theme"]],
            "types": [v[0] for t, v in PUZZLE_TYPES.items() if t not in ("mate", "material") and t in puzzle_types(item)] if s["solved_current"] else [],
            "moves": (len(item["solution"]) + 1) // 2,
            "played": coach.fig(item["played"], chess.Board(item["fen"]).turn) if item.get("played") else None,
            "color": side(chess.Board(item["fen"]).turn),
            "last": last,
        },
        "position": position(board),
        **({"clock_now": {"white": rush_left(s), "black": 0,
                          "running": "white" if s["status"] == "active" else None},
            "best": rush_best(store.all_sessions(), s["rush"]["limit"], s["id"])} if s.get("rush") else {}),
    }


def record_result(s: Dict[str, Any], how: str) -> None:
    """how: "first" (de primeira), "helped" (após erro ou dica) ou "shown" (viu a solução)."""
    ok = how == "first"
    item = s["queue"][s["index"]]
    pid = item["id"]
    if item["level"] and pid not in store.load_training()["progress"]:  # revisões não valem rating
        s["rating"] = rate("puzzles", rating.PUZZLE_LEVELS[item["level"]], 150, float(ok), s["id"])
    s["results"].append({"id": pid, "ok": ok, "how": how, "at": store.now()})
    training = store.load_training()
    p = training["progress"].get(pid, {"streak": 0, "tries": 0})
    p["tries"] += 1
    p["streak"] = p["streak"] + 1 if ok else 0
    days = REVIEW_DAYS[min(p["streak"], len(REVIEW_DAYS)) - 1] if ok else 1
    p["due"] = (date.today() + timedelta(days=days)).isoformat()
    training["progress"][pid] = p
    store.save_training(training)


@app.post("/api/sessions/{sid}/solve")
def api_solve(sid: str, req: MoveRequest) -> Dict[str, Any]:
    if store.load_session(sid).get("rush"):
        return rush_solve(sid, req)
    s = editable(sid)
    if s["kind"] != "puzzles" or s["solved_current"] or req.ply != s["step"]:
        raise bad("A posição mudou. Recarregue a sessão.", 409)
    item = s["queue"][s["index"]]
    board = puzzle_board(s)
    try:
        move = chess.Move.from_uci(req.uci)
    except ValueError:
        raise bad("Lance inválido.")
    if move not in board.legal_moves:
        raise bad("Lance ilegal nesta posição.")
    after = board.copy()
    after.push(move)
    expected = move.uci() == item["solution"][s["step"]]
    alternative = False
    refutation: Dict[str, Any] = {}
    if not expected:
        alternative = after.is_checkmate()
        if not alternative:
            before_a, after_a = engine_mgr.analyze(board), engine_mgr.analyze(after)
            fb = coach.judge(board, move, before_a, after_a)
            if item["theme"] == "mine" and fb["loss"] < 3 and fb["code"] not in coach.BAD:
                alternative = True
            else:
                refutation = coach.refute(board, move, after_a)
    with store.LOCK:
        fresh = editable(sid)
        if (fresh["index"], fresh["step"], fresh["solved_current"]) != (s["index"], s["step"], s["solved_current"]):
            raise bad("A posição mudou. Recarregue a sessão.", 409)
        s = fresh
        if not expected and not alternative:
            s["failed"] = True
            store.save_session(s)
            return view(s, correct=False, **refutation)
        frames = [{"uci": move.uci(), "fen": after.fen()}]
        if alternative:
            done = True
        else:
            s["step"] += 1
            done = s["step"] >= len(item["solution"])
            if not done:
                after.push_uci(item["solution"][s["step"]])
                frames.append({"uci": item["solution"][s["step"]], "fen": after.fen()})
                s["step"] += 1
        if done:
            s["solved_current"] = True
            record_result(s, "helped" if s["failed"] else "first")
        store.save_session(s)
        out = view(s, correct=True, frames=frames)
        if done:
            out["text"] = f"{coach.fig(board.san(move), board.turn)} {coach.describe(board, move)}."
            out["position"] = {**position(after), "legal": {}}
            out["puzzle"]["last"] = move.uci()
        return out


@app.post("/api/sessions/{sid}/reveal")
def api_reveal(sid: str) -> Dict[str, Any]:
    """Mostra a solução; conta como não resolvido."""
    with store.LOCK:
        s = editable(sid)
        if s["kind"] != "puzzles" or s["solved_current"] or s.get("rush"):
            raise bad("Não há solução para mostrar.", 409)
        item = s["queue"][s["index"]]
        board = puzzle_board(s)
        frames, sans = [], []
        for uci in item["solution"][s["step"] :]:
            sans.append(coach.fig(board.san(chess.Move.from_uci(uci)), board.turn))
            board.push_uci(uci)
            frames.append({"uci": uci, "fen": board.fen()})
        s["step"] = len(item["solution"])
        s["failed"] = s["solved_current"] = True
        record_result(s, "shown")
        store.save_session(s)
        out = view(s, frames=frames, text=" ".join(sans))
        out["position"]["legal"] = {}
        return out


@app.post("/api/sessions/{sid}/next")
def api_next(sid: str) -> Dict[str, Any]:
    with store.LOCK:
        s = editable(sid)
        if s["kind"] != "puzzles" or not s["solved_current"]:
            raise bad("Resolva o problema atual primeiro.", 409)
        if s["index"] + 1 >= len(s["queue"]):
            s["status"] = "finished"
            s["finished_at"] = store.now()
        else:
            s.update(index=s["index"] + 1, step=0, failed=False, solved_current=False)
        store.save_session(s)
        return view(s)


# --- Análise livre e arquivos --------------------------------------------------


@app.post("/api/analyze")
def api_analyze(req: AnalyzeRequest) -> Dict[str, Any]:
    board = parse_fen(req.fen, req.chess960)
    analysis = engine_mgr.analyze(board, depth=22, time_limit=max(0.1, min(5.0, req.time_limit)))
    return {
        "analysis": analysis,
        "book": polyglot_mgr.lookup(board, 5),
        "position": position(board),
    }


@app.get("/api/openings/{lang}")
def api_opening_names(lang: str) -> Dict[str, str]:
    """Nomes do catálogo de aberturas em outro idioma, a partir do nome em português."""
    return eco_db.names(lang)


@app.get("/api/live")
def api_live() -> JSONResponse:
    if not LIVE_STATE_PATH.exists():
        return JSONResponse({"exists": False, "message": "Nenhuma partida registrada ainda."})
    return JSONResponse(json.loads(LIVE_STATE_PATH.read_text(encoding="utf-8")))


@app.get("/pieces/{code}.svg")
def api_piece(code: str) -> Response:
    if len(code) != 2 or code[0] not in "wb" or code[1] not in "KQRBNP":
        raise bad("Peça desconhecida.", 404)
    symbol = code[1] if code[0] == "w" else code[1].lower()
    svg = chess.svg.piece(chess.Piece.from_symbol(symbol))
    return Response(svg, media_type="image/svg+xml", headers={"Cache-Control": "max-age=604800"})


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html", headers={"Cache-Control": "no-cache"})


class FreshFiles(StaticFiles):
    """Faz o navegador conferir se há versão nova, para atualizações valerem na hora."""

    def file_response(self, *args: Any, **kwargs: Any) -> Response:
        response = super().file_response(*args, **kwargs)
        response.headers["Cache-Control"] = "no-cache"
        return response


# --- Partida com um amigo na rede local ----------------------------------------

ROOM: Optional[lan.Room] = None
LISTENER = lan.Listener()


def close_room() -> None:
    global ROOM
    ROOM = None
    LISTENER.stop()


def fair_play(s: Dict[str, Any]) -> None:
    """Contra um amigo ou no modo versus, o motor só ajuda depois que a partida acaba."""
    if (s["kind"] == "friend" or s.get("versus")) and s["status"] == "active":
        raise bad("Nesta partida, o treinador só ajuda depois do fim.", 403)


def friend_session(
    color: str, eval_bar: bool, time_id: str, chess960: bool, host: str, guest: Optional[str] = None
) -> Dict[str, Any]:
    s = {
        "id": store.new_id(),
        "kind": "friend",
        "title": f"Partida com {guest or 'um amigo'}",
        "created_at": store.now(),
        "status": "active",
        "initial_fen": chess.STARTING_FEN,
        "moves": [],
        "color": color,
        "coach": False,
        "eval_bar": eval_bar,
        "names": {"host": host, "guest": guest or "Convidado"},
    }
    setup_game(s, time_id, chess960)
    return s


def room_of(sid: str) -> lan.Room:
    if not (ROOM and ROOM.session == sid):
        raise bad("O convite está fechado.", 409)
    return ROOM


def draw(sid: str, color: str) -> None:
    """Propõe empate ou aceita a proposta do outro jogador."""
    with store.LOCK:
        s, room = editable(sid), room_of(sid)
        if flag_fell(s):
            return
        if not room.guest:
            raise bad("Espere seu amigo entrar na partida.", 409)
        if room.draw == other_side(color):
            finish(s, {"result": "1/2-1/2", "winner": None, "reason": "acordo"})
            store.save_session(s)
            room.draw = None
        else:
            room.draw = color


@app.get("/api/friend/addresses")
def api_friend_addresses() -> Dict[str, Any]:
    return {"addresses": lan.addresses()}


@app.post("/api/friend")
def api_friend(req: FriendRequest) -> Dict[str, Any]:
    """Cria a partida (ou reabre o convite dela) e abre o acesso na rede local."""
    global ROOM
    if req.color not in ("white", "black", "random"):
        raise bad("Cor inválida.")
    options = lan.addresses()
    address = req.address or (options[0] if options else None)
    if not address or address not in options:
        raise bad("Não encontrei uma rede local. Conecte o computador ao Wi-Fi ou ao cabo e tente de novo.")
    if req.session:
        s = editable(req.session)
        if s["kind"] != "friend":
            raise bad("Esta sessão não é uma partida com amigo.")
    else:
        color = random.choice(["white", "black"]) if req.color == "random" else req.color
        s = friend_session(color, req.eval_bar, req.time, req.chess960, lan.clean_name(req.name, "Anfitrião"))
    try:
        url = LISTENER.start(guest_app, address)
    except OSError as exc:
        raise bad(f"Não consegui abrir a partida na rede: {exc}.", 500)
    code = lan.new_code()
    with store.LOCK:
        if not req.session:
            store.save_session(s)
        ROOM = lan.Room(session=s["id"], url=f"{url}#{code}", code=code,
                        owner=store.USER.get() or store.FIRST_USER)
    return view(s)


@app.delete("/api/friend")
def api_friend_close() -> Dict[str, Any]:
    close_room()
    return {"ok": True}


@app.get("/api/friend/{sid}")
def api_friend_status(sid: str) -> Dict[str, Any]:
    with store.LOCK:
        s = store.load_session(sid)
        flag_fell(s)
    room = ROOM if ROOM and ROOM.session == sid else None
    return {
        "open": room is not None,
        "url": room.url if room else None,
        "guest": room.guest if room else None,
        "online": bool(room and room.online),
        "draw": room.draw if room else None,
        "plies": len(s["moves"]),
        "status": s["status"],
    }


@app.post("/api/friend/{sid}/draw")
def api_friend_draw(sid: str) -> Dict[str, Any]:
    draw(sid, store.load_session(sid)["color"])
    return api_session(sid)


@app.post("/api/friend/{sid}/rematch")
def api_friend_rematch(sid: str) -> Dict[str, Any]:
    with store.LOCK:
        old, room = store.load_session(sid), room_of(sid)
        if old["status"] == "active" or not room.guest:
            raise bad("A revanche começa depois que a partida termina.", 409)
        s = friend_session(
            other_side(old["color"]), old["eval_bar"], old.get("time", "none"), old.get("chess960", False),
            old["names"]["host"], room.guest,
        )
        store.save_session(s)
        room.session, room.draw = s["id"], None
        return view(s)


# O convidado fala com este aplicativo à parte, que só conhece a partida em andamento.
guest_app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
guest_app.add_exception_handler(KeyError, not_found)
guest_app.add_exception_handler(EngineMissing, no_engine)
# Os dados da partida são do anfitrião, não importa quem esteja usando o programa.
guest_app.add_middleware(UserContext, pick=lambda _: ROOM.owner if ROOM else store.FIRST_USER)


def seated(x_guest: str = Header(default="")) -> lan.Room:
    room = ROOM
    if not room:
        raise bad("O anfitrião fechou a partida.", 410)
    if not room.token or not secrets.compare_digest(room.token.encode(), x_guest.encode()):
        raise bad("Entre de novo com o código da partida.", 401)
    room.seen = time.monotonic()
    return room


@guest_app.get("/")
def guest_index() -> FileResponse:
    return FileResponse(STATIC_DIR / "guest.html", headers={"Cache-Control": "no-cache"})


@guest_app.post("/api/join")
def guest_join(req: JoinRequest) -> Dict[str, Any]:
    with store.LOCK:
        room = ROOM
        if not room:
            raise bad("O anfitrião fechou a partida.", 410)
        if room.fails >= lan.MAX_FAILS:
            raise bad("Muitas tentativas. Peça um novo link.", 429)
        if not secrets.compare_digest(room.code.encode(), req.code.strip().upper().encode()):
            room.fails += 1
            raise bad("Código incorreto. Confira com seu amigo.", 403)
        if room.token:
            raise bad("Já tem alguém nesta partida. Peça um novo link.", 409)
        s = store.load_session(room.session)
        room.guest = lan.clean_name(req.name, "Convidado")
        room.token = secrets.token_urlsafe(24)
        room.seen = time.monotonic()
        s["names"]["guest"] = room.guest
        if s.get("clock"):
            s["clock"].update(since=time.time(), run=RUN)  # o tempo ficou parado enquanto não havia convidado
        s["title"] = f"Partida com {room.guest}"
        store.save_session(s)
        return {"token": room.token}


@guest_app.get("/api/state")
def guest_state(room: lan.Room = Depends(seated)) -> Dict[str, Any]:
    with store.LOCK:
        s = store.load_session(room.session)
        flag_fell(s)
    board, color = board_at(s), other_side(s["color"])
    pos = position(board)
    if s["status"] != "active" or side(board.turn) != color:
        pos["legal"] = {}
    return {
        "id": s["id"],
        "color": color,
        "names": s["names"],
        "status": s["status"],
        "outcome": s.get("outcome"),
        "opening": opening_of(s),
        "eval_bar": s["eval_bar"],
        "label": s.get("label"),
        "initial_fen": s["initial_fen"],
        "clock_now": clock_view(s),
        "draw": room.draw,
        "position": pos,
        "moves": [{k: m[k] for k in ("uci", "san", "color", "fen")} for m in s["moves"]],
    }


@guest_app.get("/api/eval/{ply}")
def guest_eval(ply: int, room: lan.Room = Depends(seated)) -> Dict[str, Any]:
    if not store.load_session(room.session)["eval_bar"]:
        raise bad("Esta partida é sem barra de avaliação.", 403)
    return api_eval(room.session, ply)


@guest_app.post("/api/move")
def guest_move(req: MoveRequest, room: lan.Room = Depends(seated)) -> Dict[str, Any]:
    make_move(room.session, req, guest=True)
    return guest_state(room)


@guest_app.post("/api/draw")
def guest_draw(room: lan.Room = Depends(seated)) -> Dict[str, Any]:
    draw(room.session, other_side(store.load_session(room.session)["color"]))
    return guest_state(room)


@guest_app.post("/api/resign")
def guest_resign(room: lan.Room = Depends(seated)) -> Dict[str, Any]:
    give_up(room.session, guest=True)
    return guest_state(room)


guest_app.get("/pieces/{code}.svg")(api_piece)
guest_app.get("/api/openings/{lang}")(api_opening_names)
guest_app.mount("/static", FreshFiles(directory=str(STATIC_DIR)), name="static")
app.mount("/static", FreshFiles(directory=str(STATIC_DIR)), name="static")
