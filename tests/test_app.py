"""Testes da API com o Stockfish real. Uso: python -m unittest -v"""
import json
import os
import tempfile
import unittest
import urllib.error
import urllib.request

os.environ["CHESS_COACH_LAN"] = "127.0.0.1"
os.environ["CHESS_COACH_DATA"] = tempfile.mkdtemp()

import chess  # noqa: E402
from fastapi import HTTPException  # noqa: E402

from app import coach, content, lan, server as srv, store  # noqa: E402


def tearDownModule():
    srv.close_room()
    srv.engine_mgr.close()


def create(**kw):
    return srv.api_create(srv.CreateRequest(**kw))


def move(s, uci):
    return srv.api_move(s["id"], srv.MoveRequest(uci=uci, ply=len(s["moves"])))


def play_out(s, ucis):
    """Força uma sequência completa numa partida, sem depender do adversário."""
    raw = store.load_session(s["id"])
    board = srv.board_at(raw)
    for u in ucis:
        srv.add_move(raw, board, chess.Move.from_uci(u))
    srv.finish_if_over(raw, board)
    store.save_session(raw)
    return srv.api_session(s["id"])


class ContentTest(unittest.TestCase):
    def test_opening_lines_are_legal_and_known(self):
        for o in content.OPENINGS:
            board = chess.Board()
            for san in o["line"].split():
                board.push_san(san)
            self.assertIsNotNone(srv.eco_db.lookup_history([m.uci() for m in board.move_stack]), o["id"])

    def test_endgames_have_the_stated_result(self):
        for e in content.ENDGAMES:
            board = chess.Board(e["fen"])
            self.assertTrue(board.is_valid(), e["id"])
            self.assertEqual(srv.side(board.turn), e["color"])
            a = srv.engine_mgr.analyze(board, depth=30, time_limit=2.0, multipv=1)
            pct = coach.mover_win(a["score"]["cp_equiv"], board.turn)
            if e["goal"] == "win":
                self.assertGreater(pct, 85, e["id"])
            else:
                self.assertTrue(40 < pct < 60, (e["id"], pct))

    def test_puzzles_are_legal(self):
        for p in srv.PACK.values():
            board = chess.Board(p["fen"])
            self.assertEqual(len(p["solution"]) % 2, 1)
            for uci in p["solution"]:
                self.assertIn(chess.Move.from_uci(uci), board.legal_moves)
                board.push_uci(uci)
            if p["theme"] in ("mate1", "mate2", "mate3"):
                self.assertTrue(board.is_checkmate(), p["id"])


class PlayTest(unittest.TestCase):
    def test_every_bot_replies(self):
        for bot in content.BOTS:
            s = create(kind="play", color="black", bot=bot["id"])
            s = srv.api_reply(s["id"])
            self.assertEqual(len(s["moves"]), 1)
            self.assertEqual(len(srv.api_reply(s["id"])["moves"]), 1)  # não joga duas vezes

    def test_illegal_and_stale_moves(self):
        s = create(kind="play")
        with self.assertRaises(HTTPException):
            move(s, "e2e5")
        move(s, "e2e4")
        with self.assertRaises(HTTPException) as cm:
            move(s, "e2e4")
        self.assertEqual(cm.exception.status_code, 409)

    def test_undo_returns_to_user_turn(self):
        s = create(kind="play")
        s = srv.api_reply(move(s, "e2e4")["id"])
        self.assertEqual(len(srv.api_undo(s["id"])["moves"]), 0)

    def test_blunder_is_explained_and_becomes_a_puzzle(self):
        s = create(kind="play", bot=1)
        # 4. Dxf7?? entrega a dama.
        s = play_out(s, ["e2e4", "e7e5", "d1h5", "b8c6", "h5f7", "e8f7"])
        fb = srv.api_coach(s["id"], srv.PlyRequest(ply=5))["feedback"]
        self.assertEqual(fb["code"], "blunder")
        self.assertIn("sua dama", fb["text"])
        for ply in range(1, 7):
            srv.api_coach(s["id"], srv.PlyRequest(ply=ply))
        r = srv.api_review(s["id"])
        self.assertEqual(r["new_mistakes"], 1)
        self.assertEqual(srv.api_review(s["id"])["new_mistakes"], 0)
        p = create(kind="puzzles", source="mine", game=s["id"])
        self.assertEqual(p["total"], 1)
        live = json.loads(srv.LIVE_STATE_PATH.read_text(encoding="utf-8"))
        self.assertEqual(live["session_id"], s["id"])

    def test_checkmate_finishes_game(self):
        s = play_out(create(kind="play"), ["e2e4", "e7e5", "f1c4", "b8c6", "d1h5", "g8f6", "h5f7"])
        self.assertEqual(s["outcome"], {"result": "1-0", "winner": "white", "reason": "xeque-mate"})
        fb = srv.api_coach(s["id"], srv.PlyRequest(ply=7))["feedback"]
        self.assertEqual(fb["code"], "best")
        with self.assertRaises(HTTPException):
            move(s, "a2a3")

    def test_checkpoint_and_variation_keep_the_original(self):
        s = play_out(create(kind="play", bot=2), ["e2e4", "e7e5", "g1f3", "b8c6"])
        s = srv.api_checkpoint(s["id"], srv.CheckpointRequest(ply=2, name="Aberta"))
        self.assertEqual(s["checkpoints"][0]["name"], "Aberta")
        v = srv.api_branch(s["id"], srv.BranchRequest(ply=2, move="f1c4"))
        self.assertEqual([m["san"] for m in v["moves"]], ["e4", "e5", "Bc4"])
        self.assertEqual(v["bot"], 2)
        self.assertEqual(len(srv.api_reply(v["id"])["moves"]), 4)
        original = srv.api_session(s["id"])
        self.assertEqual(len(original["moves"]), 4)
        self.assertEqual([x["id"] for x in original["variations"]], [v["id"]])

    def test_repetition_is_a_draw(self):
        s = play_out(create(kind="play"), ["g1f3", "g8f6", "f3g1", "f6g8"] * 2)
        self.assertEqual(s["outcome"]["reason"], "repetição")


class TrainingTest(unittest.TestCase):
    def test_opening_drill(self):
        s = create(kind="opening", ref="italiana")
        r = move(s, "d2d4")
        self.assertEqual((r["errors"], len(r["moves"])), (1, 0))
        self.assertEqual(r["wrong"]["uci"], "e2e4")
        while s["status"] == "active":
            s = move(s, s["line"][len(s["moves"])])
            s = srv.api_reply(s["id"])
        self.assertEqual(len(s["moves"]), len(s["line"]))

    @unittest.skipUnless(srv.PACK, "sem pacote de problemas")
    def test_solve_every_puzzle_type(self):
        for p in {x["theme"]: x for x in srv.PACK.values()}.values():
            s = create(kind="puzzles", count=1, level=p["level"])
            raw = store.load_session(s["id"])
            raw["queue"] = [p]
            store.save_session(raw)
            for ply in range(0, len(p["solution"]), 2):
                s = srv.api_solve(s["id"], srv.MoveRequest(uci=p["solution"][ply], ply=ply))
                self.assertTrue(s["correct"])
            self.assertTrue(s["results"][0]["ok"])
            self.assertEqual(srv.api_next(s["id"])["status"], "finished")

    def test_reveal_counts_as_failed(self):
        s = create(kind="puzzles", count=2, level=1)
        self.assertFalse(srv.api_reveal(s["id"])["results"][0]["ok"])

    def test_solved_after_a_hint_is_not_shown_as_wrong(self):
        s = create(kind="puzzles", count=1, level=1)
        srv.api_hint(s["id"], srv.HintRequest())
        uci = store.load_session(s["id"])["queue"][0]["solution"][0]
        r = srv.api_solve(s["id"], srv.MoveRequest(uci=uci, ply=0))["results"][0]
        self.assertEqual((r["ok"], r["how"]), (False, "helped"))

    def test_wrong_move_shows_the_reply_without_the_solution(self):
        for level in (1, 2, 3, 4):
            s = create(kind="puzzles", count=1, level=level)
            solution = store.load_session(s["id"])["queue"][0]["solution"][0]
            board = chess.Board(s["position"]["fen"])
            for wrong in [m.uci() for m in board.legal_moves if m.uci() != solution][:3]:
                r = srv.api_solve(s["id"], srv.MoveRequest(uci=wrong, ply=0))
                if r["correct"]:
                    break  # outro xeque-mate também vale
                line = chess.Board(s["position"]["fen"])
                for f in r["frames"]:
                    line.push_uci(f["uci"])
                    self.assertEqual(line.fen(), f["fen"])
                self.assertEqual(r["frames"][0]["uci"], wrong)
                self.assertNotIn("elhor era", r["text"])
                self.assertEqual(r["position"]["fen"], s["position"]["fen"])

    def test_explain(self):
        r = srv.api_explain(srv.ExplainRequest(fen="r1bqkbnr/pppp1ppp/2n5/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR b KQkq - 3 3", color="black"))
        self.assertIn("mate", r["threat"])

    def test_texts_follow_the_color(self):
        fen = "r1bqkbnr/pppp1ppp/2n5/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR b KQkq - 3 3"
        r = srv.api_explain(srv.ExplainRequest(fen=fen, color="black", you=False))
        self.assertIn("das brancas: ♕", r["threat"])
        self.assertIn("das pretas", r["plan"])
        self.assertNotIn("ocê", json.dumps(r, ensure_ascii=False))
        s = create(kind="analysis", moves=["e2e4", "e7e5", "d1h5", "b8c6", "h5f7", "e8f7"])
        text = srv.api_coach(s["id"], srv.PlyRequest(ply=5))["feedback"]["text"]
        self.assertIn("♚xf7 ganha a dama", text)
        self.assertRegex(text, "Melhor era [♔♕♖♗♘a-h]")
        self.assertEqual(srv.eco_db.lookup_history(["e2e4", "c7c5"])["name"], "Defesa Siciliana")

    def test_import_and_export(self):
        s = create(kind="analysis", pgn='[White "Ana"]\n[Black "Beto"]\n\n1. e4 e5 2. Nf3 *')
        self.assertEqual((s["title"], len(s["moves"])), ("Ana x Beto", 3))
        self.assertIn("2. Nf3", srv.api_pgn(s["id"]).body.decode())
        for text in ("isto não é pgn", "1. e4 e5 2. Ke3"):
            with self.assertRaises(HTTPException):
                create(kind="analysis", pgn=text)
        with self.assertRaises(HTTPException):
            create(kind="analysis", fen="8/8/8/8/8/8/8/8 w - - 0 1")

    def test_progress(self):
        s = create(kind="play", bot=1)
        s = play_out(s, ["e2e4", "e7e5", "d1h5", "b8c6", "h5f7", "e8f7", "a2a3", "g8f6", "a3a4", "f6e4", "h2h3", "d7d5"])
        for ply in range(1, 13):
            srv.api_coach(s["id"], srv.PlyRequest(ply=ply))
        srv.api_resign(s["id"])
        v = srv.api_branch(s["id"], srv.BranchRequest(ply=6))
        before = srv.api_progress()
        srv.api_resign(v["id"])  # variantes não mudam o placar nem repetem erros
        srv.api_note(srv.NoteRequest(date=s["created_at"][:10], text="Não sair com a dama cedo"))
        after = srv.api_progress()
        self.assertEqual(before["games"], after["games"])
        self.assertEqual(before["motifs"], after["motifs"])
        self.assertIn("hangs", [m["id"] for m in after["motifs"]])
        self.assertIn(s["id"], [t["id"] for t in after["trend"]])
        self.assertEqual(after["journal"][0]["note"], "Não sair com a dama cedo")

    def test_home(self):
        self.assertEqual(len(srv.api_home()["bots"]), 8)

    def test_session_id_cannot_escape_the_folder(self):
        with self.assertRaises(KeyError):
            store.load_session("../training")


class FriendTest(unittest.TestCase):
    """O convidado usa o servidor da rede de verdade, em 127.0.0.1."""

    def setUp(self):
        self.s = srv.api_friend(srv.FriendRequest(name="Ana", color="white"))
        self.sid, self.token = self.s["id"], ""

    def tearDown(self):
        srv.close_room()

    def guest(self, path, body=None):
        req = urllib.request.Request(
            srv.ROOM.url.split("#")[0] + path,
            data=None if body is None else json.dumps(body).encode(),
            headers={"X-Guest": self.token, "Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(req, timeout=10) as res:
                return res.status, json.loads(res.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read() or b"{}")

    def join(self, name="Bia"):
        self.token = self.guest("api/join", {"code": srv.ROOM.code, "name": name})[1]["token"]

    def refused(self, code, fn, *args):
        with self.assertRaises(HTTPException) as e:
            fn(*args)
        self.assertEqual(e.exception.status_code, code)

    def test_full_game_and_rematch(self):
        self.refused(409, move, self.s, "f2f3")  # ainda sem convidado
        self.join()
        s = move(self.s, "f2f3")
        self.assertEqual(s["title"], "Partida com Bia")
        self.refused(409, move, s, "e7e5")
        self.assertEqual(self.guest("api/state")[1]["position"]["turn"], "black")
        self.assertEqual(self.guest("api/move", {"uci": "e7e5", "ply": 1})[0], 200)
        self.assertEqual(self.guest("api/move", {"uci": "d2d4", "ply": 2})[0], 409)
        move(srv.api_session(self.sid), "g2g4")
        end = self.guest("api/move", {"uci": "d8h4", "ply": 3})[1]
        self.assertEqual((end["status"], end["outcome"]["winner"]), ("finished", "black"))
        self.assertIn('[Black "Bia"]', srv.pgn_of(store.load_session(self.sid)))
        again = srv.api_friend_rematch(self.sid)
        state = self.guest("api/state")[1]
        self.assertEqual((again["color"], state["id"], state["color"]), ("black", again["id"], "white"))
        for ply in range(1, 5):
            srv.api_coach(self.sid, srv.PlyRequest(ply=ply))
        advice = srv.api_review(self.sid)["summary"]["advice"]
        self.assertNotIn("nível acima", advice)

    def test_access_is_limited_to_the_game(self):
        for path in ("api/home", "api/sessions", f"api/sessions/{self.sid}", "api/live", "docs", "openapi.json"):
            self.assertEqual(self.guest(path)[0], 404, path)
        self.assertEqual(self.guest("api/state")[0], 401)
        self.assertEqual(self.guest("api/join", {"code": "AAAAAA", "name": "x"})[0], 403)
        self.join('B"ia]\n')
        self.assertEqual(self.guest("api/state")[1]["names"]["guest"], "B ia")
        self.assertEqual(self.guest("api/join", {"code": srv.ROOM.code, "name": "x"})[0], 409)
        srv.api_friend(srv.FriendRequest(session=self.sid))  # novo convite tira o acesso antigo
        self.assertEqual(self.guest("api/state")[0], 401)
        srv.ROOM.fails = lan.MAX_FAILS
        self.assertEqual(self.guest("api/join", {"code": srv.ROOM.code, "name": "x"})[0], 429)
        srv.api_friend_close()
        self.assertIsNone(srv.LISTENER.address)

    def test_no_engine_help_during_the_game(self):
        self.join()
        s = move(self.s, "e2e4")
        self.refused(403, srv.api_hint, self.sid, srv.HintRequest())
        self.refused(403, srv.api_coach, self.sid, srv.PlyRequest(ply=1))
        self.refused(403, srv.api_eval, self.sid, 1)
        self.refused(403, srv.api_branch, self.sid, srv.BranchRequest(ply=1))
        self.assertEqual(self.guest("api/eval/1")[0], 403)
        self.assertEqual(s["status"], "active")

    def test_draw_by_agreement(self):
        self.join()
        srv.api_friend_draw(self.sid)
        move(self.s, "e2e4")
        self.assertIsNone(srv.api_friend_status(self.sid)["draw"])
        self.guest("api/draw", {})
        self.assertEqual(srv.api_friend_draw(self.sid)["outcome"]["reason"], "acordo")

    def test_live_evaluation(self):
        s = create(kind="play", bot=1, color="white")
        self.assertIn("cp_equiv", srv.api_eval(s["id"], 0))
        s = play_out(s, ["f2f3", "e7e5", "g2g4", "d8h4"])
        self.assertLess(srv.api_eval(s["id"], 4)["cp_equiv"], -900)


if __name__ == "__main__":
    unittest.main()
