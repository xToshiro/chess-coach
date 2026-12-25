"""Testes da API com o Stockfish real. Uso: python -m unittest -v"""
import hashlib
import io
import json
import os
import re
import socket
import tempfile
import time
import unittest
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path
from unittest import mock

os.environ["CHESS_COACH_LAN"] = "127.0.0.1"
os.environ["CHESS_COACH_DATA"] = tempfile.mkdtemp()

import chess  # noqa: E402
import chess.polyglot  # noqa: E402
from fastapi import HTTPException  # noqa: E402

import iniciar  # noqa: E402
from app import books, bookstore, coach, content, engine, explorer, installer, lan, lessons, online, paths, prefs, rating, rivals, server as srv, store, updates  # noqa: E402
from scripts import tactics, texts, verify_files  # noqa: E402
from tests import check_colors  # noqa: E402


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
    def test_every_theme_and_board_is_readable(self):
        self.assertFalse(check_colors.main())

    def test_opening_lines_are_legal_and_known(self):
        for o in content.OPENINGS:
            board = chess.Board()
            for san in o["line"].split():
                board.push_san(san)
            self.assertIsNotNone(srv.eco_db.lookup_history([m.uci() for m in board.move_stack]), o["id"])

    def test_opening_ids_are_unique(self):
        self.assertEqual(len(srv.OPENING_BY_ID), len(content.OPENINGS))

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
            if p["theme"][4:].isdigit():  # mate1, mate2...
                self.assertTrue(board.is_checkmate(), p["id"])
                self.assertEqual((len(p["solution"]) + 1) // 2, int(p["theme"][4:]))
            self.assertEqual("mate" in srv.puzzle_types(p), board.is_checkmate(), p["id"])
            self.assertIn(p["theme"], srv.THEMES)
            self.assertEqual(p["tags"], tactics.find(p["fen"], p["solution"]), p["id"])

    def test_tactics_are_recognized(self):
        for theme, fen, solution in [
            ("fork", "4k3/8/8/3q4/8/2N5/8/4K3 w - - 0 1", "c3d5"),  # só captura: não é garfo
            ("fork", "r3k3/8/8/1N6/8/8/8/4K3 w - - 0 1", "b5c7 e8d7 c7a8"),
            ("skewer", "4q3/8/4k3/8/8/8/8/R5K1 w - - 0 1", "a1e1 e6d7 e1e8"),
            ("sacrifice", "6rk/6pp/8/6N1/2Q5/8/8/6K1 w - - 0 1", "c4g8 h8g8 g5e6"),
            ("smothered", "6rk/6pp/8/6N1/8/8/8/6K1 w - - 0 1", "g5f7"),
            ("backrank", "6k1/5ppp/8/8/8/8/8/R5K1 w - - 0 1", "a1a8"),
            ("promotion", "8/P6k/8/8/8/8/8/K7 w - - 0 1", "a7a8q"),
            ("discovered", "4k3/8/8/8/4N3/8/8/4RK2 w - - 0 1", "e4c5"),
        ]:
            self.assertEqual(theme in tactics.find(fen, solution.split()), solution != "c3d5", theme)

    def test_every_puzzle_type_can_be_trained(self):
        menu = srv.puzzle_menu()
        self.assertEqual([t["id"] for t in menu], list(srv.PUZZLE_TYPES))
        for t in menu:
            for level in [0] + [n for n, k in t["levels"].items() if k]:
                s = create(kind="puzzles", theme=t["id"], level=level, count=5)
                for p in store.load_session(s["id"])["queue"]:
                    self.assertIn(t["id"], srv.puzzle_types(p))
                    self.assertIn(p["level"], [level] if level else [1, 2, 3, 4])
        with self.assertRaises(srv.HTTPException):
            create(kind="puzzles", theme="inexistente")


class PlayTest(unittest.TestCase):
    def test_every_bot_replies(self):
        for bot in (b for b in content.BOTS if "engine" not in b):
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
        self.assertEqual(len(srv.api_home()["bots"]), len(content.BOTS))

    def test_session_id_cannot_escape_the_folder(self):
        with self.assertRaises(KeyError):
            store.load_session("../training")


class RatedTest(unittest.TestCase):
    def test_glicko_reference_example(self):
        """Exemplo do artigo de Glickman, aplicado um adversário por vez."""
        value, rd = rating.update(1500, 200, 1400, 30, 1)
        self.assertAlmostEqual(value, 1563.6, delta=1)
        self.assertAlmostEqual(rd, 175.2, delta=1)

    def rewind(self, s, seconds):
        raw = store.load_session(s["id"])
        raw["clock"]["since"] -= seconds
        store.save_session(raw)

    def versus(self, **kw):
        return create(**{"kind": "play", "bot": 1, "color": "white", "versus": True, "time": "3+2", **kw})

    def test_versus_has_no_help_and_changes_rating_once(self):
        s = play_out(self.versus(), ["f2f3", "e7e5"])
        played = store.load_training()["ratings"].get("blitz", {}).get("games", 0)
        for fn, req in (
            (srv.api_hint, srv.HintRequest()), (srv.api_coach, srv.PlyRequest(ply=1)),
            (srv.api_branch, srv.BranchRequest(ply=1)), (srv.api_eval, 1), (srv.api_undo, None),
        ):
            with self.assertRaises(HTTPException) as e:
                fn(s["id"]) if req is None else fn(s["id"], req)
            self.assertEqual(e.exception.status_code, 403)
        end = srv.api_resign(s["id"])
        self.assertEqual(end["rating"]["name"], "Blitz")
        self.assertLess(end["rating"]["after"], end["rating"]["before"])
        srv.api_session(s["id"])
        self.assertEqual(store.load_training()["ratings"]["blitz"]["games"], played + 1)
        with self.assertRaises(HTTPException):
            srv.api_undo(s["id"])

    def test_clock_stops_while_the_program_is_closed(self):
        s = self.versus()
        for uci in ("e2e4", "e7e5"):
            s = store.load_session(s["id"])
            before, board = srv.clock_view(s), srv.board_at(s)
            srv.add_move(s, board, chess.Move.from_uci(uci))
            srv.press_clock(s, before)
            store.save_session(s)
        raw = store.load_session(s["id"])
        raw["clock"].update(since=raw["clock"]["since"] - 9999, white=100.0)
        store.save_session(raw)
        with mock.patch.object(srv, "RUN", "outra abertura"):
            got = srv.api_session(s["id"])
            self.assertEqual((got["status"], got["clock_now"]["running"]), ("active", "white"))
            self.assertAlmostEqual(got["clock_now"]["white"], 100, delta=1)
            raw = store.load_session(s["id"])
            raw["clock"]["since"] -= 30  # de volta à partida, o tempo corre
            store.save_session(raw)
            self.assertAlmostEqual(srv.api_session(s["id"])["clock_now"]["white"], 70, delta=1)

    def test_clock_counts_and_flag_falls(self):
        s = self.versus(time="3+2")
        s = move(s, "e2e4")
        self.assertIsNone(s["clock_now"]["running"])
        s = srv.api_reply(s["id"])
        self.assertEqual(s["clock_now"]["running"], "white")
        self.rewind(s, 60)
        s = move(srv.api_session(s["id"]), "d2d3")
        self.assertAlmostEqual(s["clock_now"]["white"], 122, delta=1)
        s = srv.api_reply(s["id"])
        self.assertIn("%clk", srv.pgn_of(store.load_session(s["id"])))
        self.rewind(s, 500)
        end = srv.api_session(s["id"])
        self.assertEqual((end["status"], end["outcome"]["reason"], end["outcome"]["winner"]), ("finished", "tempo", "black"))

    def test_undo_gives_the_time_back(self):
        s = move(self.versus(versus=False), "e2e4")
        s = srv.api_reply(s["id"])
        self.rewind(s, 90)
        s = srv.api_reply(move(s, "d2d3")["id"])
        self.assertAlmostEqual(srv.api_undo(s["id"])["clock_now"]["white"], 180, delta=1)

    def test_chess960(self):
        s = create(kind="play", bot=1, color="white", chess960=True)
        self.assertNotEqual(s["initial_fen"], chess.STARTING_FEN)
        move(s, "a2a3")
        self.assertEqual(len(srv.api_reply(s["id"])["moves"]), 2)
        raw = create(kind="analysis", fen="4k3/8/8/8/8/8/8/1R2K1R1 w - - 0 1")
        data = store.load_session(raw["id"])
        data.update(chess960=True, initial_fen="4k3/8/8/8/8/8/8/1R2K1R1 w GB - 0 1")
        store.save_session(data)
        s = srv.api_session(raw["id"])
        self.assertIn("e1g1", [m["uci"] for m in s["position"]["legal"]["e1"]])
        s = move(s, "e1b1")
        self.assertEqual(s["moves"][0]["san"], "O-O-O")
        self.assertIn("Chess960", srv.pgn_of(store.load_session(raw["id"])))
        self.assertTrue(create(kind="analysis", pgn=srv.pgn_of(store.load_session(raw["id"])))["chess960"])
        r = srv.api_analyze(srv.AnalyzeRequest(fen=s["position"]["fen"], chess960=True, time_limit=0.1))
        self.assertTrue(r["analysis"]["best_move"])

    def test_opponents_are_in_order(self):
        ratings = [b["rating"] for b in content.BOTS]
        self.assertEqual(ratings, sorted(ratings))
        self.assertEqual(len({b["id"] for b in content.BOTS}), len(ratings))


class OnlineTest(unittest.TestCase):
    PGN = '[White "Ana"]\n[Black "Rival"]\n[Result "0-1"]\n\n1. f3 { [%clk 0:03:00] } e5 2. g4 Qh4# 0-1\n'

    def fetch(self, site, answers):
        """Troca a internet por respostas prontas, no formato de cada site."""
        def opened(url, accept):
            for part, answer in answers.items():
                if part in url:
                    if isinstance(answer, Exception):
                        raise answer
                    return json.dumps(answer).encode()
            raise AssertionError(url)

        with mock.patch.object(online, "_open", opened):
            return srv.api_online(srv.OnlineRequest(site=site, name="Ana"))

    def lichess(self):
        return self.fetch("lichess", {"api/games/user/Ana?": {
            "id": "abcd1234", "variant": "standard", "speed": "blitz", "status": "mate", "winner": "black",
            "createdAt": 1766000000000, "moves": "f3 e5 g4 Qh4#", "pgn": self.PGN,
            "players": {"white": {"user": {"name": "Ana"}}, "black": {"aiLevel": 3}}}})

    def test_chesscom_games(self):
        base = "https://api.chess.com/pub/player/ana/games/"
        game = {"url": "https://www.chess.com/game/live/1", "rules": "chess", "time_class": "rapid", "end_time": 1766000000,
                "pgn": self.PGN, "white": {"username": "Rival", "result": "timeout"}, "black": {"username": "Ana", "result": "win"}}
        games = self.fetch("chesscom", {
            "archives": {"archives": ["https://exemplo.com/2025/11", base + "2025/12"]},
            "2025/12": {"games": [{**game, "rules": "bughouse"}, game]}})
        self.assertEqual([(g["color"], g["winner"], g["reason"], g["speed"]) for g in games], [("black", "black", "tempo", "Rápida")])
        self.assertEqual(store.load_training()["accounts"]["chesscom"], "Ana")

    def test_import_review_and_mistakes(self):
        game = self.lichess()[0]
        self.assertEqual((game["black"], game["reason"], game["session"]), ("Stockfish nível 3", "xeque-mate", None))
        before = srv.api_home()["stats"]
        game.pop("session")
        s = srv.api_import(srv.ImportRequest(site="lichess", **game))
        self.assertEqual((s["status"], s["color"], len(s["moves"])), ("finished", "white", 4))
        # Não vira uma segunda cópia, nem conta como treino de hoje ou partida contra o app.
        self.assertEqual(srv.api_import(srv.ImportRequest(site="lichess", **game))["id"], s["id"])
        self.assertEqual(self.lichess()[0]["session"], s["id"])
        self.assertEqual(srv.api_home()["stats"], before)
        for ply in range(1, 5):
            srv.api_coach(s["id"], srv.PlyRequest(ply=ply))
        r = srv.api_review(s["id"])
        self.assertGreaterEqual(r["new_mistakes"], 1)
        self.assertTrue(srv.api_progress()["motifs"])
        self.assertIn("Ana", srv.pgn_of(store.load_session(s["id"])))
        self.assertEqual(create(kind="puzzles", source="mine", game=s["id"])["title"], "Meus erros")
        branch = srv.api_branch(s["id"], srv.BranchRequest(ply=2, kind="play"))
        self.assertEqual((branch["color"], branch["status"]), ("white", "active"))

    def test_friendly_errors(self):
        for error, text in [(urllib.error.HTTPError("", 404, "", None, None), "Não encontrei"),
                            (urllib.error.HTTPError("", 429, "", None, None), "pausa"),
                            (urllib.error.URLError("sem rede"), "internet"), (ValueError(), "resposta")]:
            with self.assertRaises(srv.HTTPException) as e:
                self.fetch("lichess", {"": error})
            self.assertIn(text, e.exception.detail)
        with self.assertRaises(srv.HTTPException):
            srv.api_online(srv.OnlineRequest(site="lichess", name="../account"))
        with self.assertRaises(srv.HTTPException):
            game = {**self.lichess()[0], "url": "https://exemplo.com/x"}
            srv.api_import(srv.ImportRequest(site="lichess", **{k: v for k, v in game.items() if k != "session"}))


class UpdateTest(unittest.TestCase):
    def ask(self, answer, current="2.9.0", now=True, exe=False, setup=None):
        res = mock.MagicMock()
        res.__enter__.return_value.read.return_value = json.dumps(answer).encode()
        with mock.patch.object(installer, "open_url", return_value=res) as self.get, mock.patch.object(updates, "FROZEN", exe), \
                mock.patch.object(updates, "INSTALL", setup or {}):
            return updates.check(current, now)

    def setUp(self):
        patch = mock.patch.object(updates, "_found", (0, None))
        patch.start()
        self.addCleanup(patch.stop)

    def test_newer_version(self):
        for tag, newer in (("v2.10.0", True), ("v2.9.0", False), ("v2.8.9", False)):
            got = self.ask({"tag_name": tag, "assets": []})
            self.assertEqual((got["latest"], got["newer"]), (tag[1:], newer))
        self.assertEqual(self.ask({}, now=False)["latest"], "2.8.9")  # não pergunta de novo
        self.get.assert_not_called()

    def test_exe_waits_for_the_file(self):
        self.assertFalse(self.ask({"tag_name": "v3.0.0", "assets": []}, exe=True)["newer"])
        exe = {"tag_name": "v3.0.0", "assets": [{"name": "ChessCoach.exe"}]}
        self.assertTrue(self.ask(exe, exe=True)["newer"])
        got = self.ask(exe, exe=True, setup={"data": "documents"})  # o instalado espera o instalador
        self.assertEqual((got["newer"], got["latest"]), (False, "2.9.0"))

    def test_no_answer_is_not_an_update(self):
        for answer in ({}, [], {"tag_name": "<b>9.9.9</b>", "assets": []}, {"message": "rate limit"}):
            self.assertEqual((self.ask(answer)["latest"], self.ask(answer)["newer"]), (None, False))
        with mock.patch.object(installer, "open_url", side_effect=OSError()):
            self.assertFalse(updates.check("2.9.0", True)["newer"])

    def test_store_version_never_asks(self):
        with mock.patch.object(updates, "STORE", True):
            got = self.ask({"tag_name": "v3.0.0", "assets": []})
        self.assertEqual((got["kind"], got["newer"]), ("store", False))
        self.get.assert_not_called()

    def test_version_of_the_program_is_a_number(self):
        self.assertTrue(updates.number(srv.app.version))


class ReleaseFilesTest(unittest.TestCase):
    def run_it(self, key, **answer):
        folder = Path(tempfile.mkdtemp())
        (folder / "a.exe").write_bytes(b"abc")
        res = mock.MagicMock()
        res.__enter__.return_value.read.return_value = b'{"data": {"id": "x"}}'
        with mock.patch.object(verify_files.urllib.request, "urlopen", **(answer or {"return_value": res})) as send, mock.patch("builtins.print"):
            verify_files.main([str(folder / "a.exe")], key)
        return send, (folder / "SHA256SUMS.txt").read_text(), (folder / "NOTAS.md").read_text(encoding="utf-8")

    def test_hashes_and_report(self):
        digest = hashlib.sha256(b"abc").hexdigest()
        send, sums, notes = self.run_it("")
        send.assert_not_called()
        self.assertEqual(sums, f"{digest}  a.exe\n")
        self.assertNotIn("virustotal.com", notes)
        send, _, notes = self.run_it("segredo")
        self.assertIn(b"\r\n\r\nabc\r\n--", send.call_args.args[0].data)
        self.assertIn(verify_files.REPORT + digest, notes)
        self.assertNotIn("segredo", notes)
        _, sums, notes = self.run_it("segredo", side_effect=OSError("fora do ar"))
        self.assertIn(digest, sums)
        self.assertNotIn("virustotal.com", notes)


class DataFolderTest(unittest.TestCase):
    """Onde o programa instalado guarda os dados, as preferências e a cópia no OneDrive."""

    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.home, self.docs, self.drive = (self.dir / n for n in ("home", "docs", "drive"))
        for path in (self.home, self.docs, self.drive):
            path.mkdir()
        env = {k: v for k, v in os.environ.items() if not k.startswith("OneDrive")}
        for patch in (
            mock.patch.multiple(paths, FROZEN=True, HOME_DIR=self.home, CONFIG_PATH=self.home / "config.json", _BESIDE=self.dir / "app",
                                INSTALL={}, DATA_DIR=self.docs / "Chess Coach", documents=lambda: self.docs),
            mock.patch.dict(os.environ, {**env, "OneDrive": str(self.drive)}, clear=True),
        ):
            patch.start()
            self.addCleanup(patch.stop)

    def games(self, folder, name="20260101-120000-abcdef"):
        (folder / "sessions").mkdir(parents=True, exist_ok=True)
        (folder / "sessions" / f"{name}.json").write_text("{}", encoding="utf-8")
        (folder / "mestres.db").write_text("cache", encoding="utf-8")

    def test_port(self):
        self.assertEqual(prefs.port(), 8765)
        for wrong in (80, 70000, 6667):
            with self.assertRaises(HTTPException):
                srv.api_port(srv.PortRequest(port=wrong))
        prefs.put("updates", False)
        self.assertEqual(srv.api_port(srv.PortRequest(port=9321))["port"], 9321)
        self.assertFalse(prefs.get("updates"))  # as outras escolhas ficam
        with mock.patch.object(iniciar, "CONFIG", paths.CONFIG_PATH):
            self.assertEqual(iniciar.chosen_port(), [9321])
            with mock.patch.object(iniciar.socket, "socket"), mock.patch.object(iniciar, "running", return_value=False):
                self.assertEqual(iniciar.pick_port(), 9321)
            busy = mock.MagicMock()  # aberto na porta antiga: volta para ela em vez de abrir outro
            busy.return_value.__enter__.return_value.bind.side_effect = lambda a: (_ for _ in ()).throw(OSError()) if a[1] == 8765 else None
            with mock.patch.object(iniciar.socket, "socket", busy), mock.patch.object(iniciar, "running", return_value=True):
                self.assertEqual(iniciar.pick_port(), -8765)
            paths.CONFIG_PATH.write_text('{"port": "x"}', encoding="utf-8")
            self.assertEqual((iniciar.chosen_port(), prefs.port()), ([], 8765))

    def test_where_the_data_goes(self):
        docs = self.docs / "Chess Coach"
        self.assertEqual(paths.locate({}), (self.home / "games", self.home, None))
        self.assertEqual(paths.locate({"data": "documents"}), (docs, self.home, None))
        self.assertEqual(paths.locate({"data": "program"}), (self.dir / "app" / "games", self.dir / "app", None))
        self.assertEqual(paths.locate({"data": str(self.dir / "x")}), (self.dir / "x", self.home, None))

    def test_old_games_come_along_once(self):
        docs = self.docs / "Chess Coach"
        self.games(self.home / "games")
        paths.locate({"data": "documents"})
        self.assertEqual([p.name for p in docs.iterdir()], ["sessions"])  # sem o que dá para baixar de novo
        self.assertTrue(paths.has_data(self.home / "games"))  # o original continua lá
        self.games(self.home / "games", "20260102-120000-abcdef")
        paths.locate({"data": "documents"})
        self.assertEqual(len(list((docs / "sessions").iterdir())), 1)
        # Ao escolher outra pasta, vem a usada por último.
        prefs._save(data=str(docs))
        paths.locate({"data": str(self.dir / "nova")})
        self.assertEqual(len(list((self.dir / "nova" / "sessions").iterdir())), 1)

    def test_blocked_folder(self):
        blocked = self.dir / "arquivo"
        blocked.write_text("", encoding="utf-8")
        self.assertEqual(paths.locate({"data": str(blocked)}), (self.home / "games", self.home, blocked))

    def test_preferences(self):
        self.assertEqual((prefs.get("updates"), prefs.get("backup")), (True, False))
        with mock.patch.object(paths, "INSTALL", {"updates": False, "backup": True}):
            self.assertEqual((prefs.get("updates"), prefs.get("backup")), (False, True))
            prefs.put("updates", True)
            self.assertTrue(prefs.get("updates"))
        with mock.patch.object(paths, "INSTALL", {"updates": True}):
            prefs.put("updates", False)
            self.assertFalse(prefs.get("updates"))
        # Escolher outra coisa ao instalar de novo vale mais do que a escolha antiga.
        with mock.patch.object(paths, "INSTALL", {"updates": False}):
            prefs.put("updates", True)
        with mock.patch.object(paths, "INSTALL", {"updates": True}):
            self.assertTrue(prefs.get("updates"))
        paths.CONFIG_PATH.write_text("quebrado", encoding="utf-8")
        self.assertTrue(prefs.get("updates"))

    def test_no_question_when_off(self):
        prefs.put("updates", False)
        with mock.patch.object(updates, "latest", return_value="99.0.0") as ask, mock.patch.object(updates, "_found", (0, None)):
            self.assertFalse(updates.check("2.0.0")["newer"])
            ask.assert_not_called()
            self.assertTrue(updates.check("2.0.0", now=True)["newer"])

    def test_copy_in_onedrive(self):
        self.assertIsNone(prefs.backup())  # ainda não há partidas
        self.games(paths.DATA_DIR)
        first = prefs.backup()
        with zipfile.ZipFile(first) as pack:
            self.assertEqual(pack.namelist(), ["sessions/20260101-120000-abcdef.json"])
        self.assertIsNone(prefs.backup())  # nada mudou
        for day in range(1, 10):
            old = first.with_name(first.name[:-14] + f"2020-01-{day:02}.zip")
            old.write_text("", encoding="utf-8")
        other = first.with_name("chess-coach-outro-2020-01-01.zip")
        other.write_text("", encoding="utf-8")
        later = time.time() + 60
        os.utime(paths.DATA_DIR / "sessions" / "20260101-120000-abcdef.json", (later, later))
        self.assertEqual(prefs.backup(), first)
        self.assertEqual((len(prefs.copies()), prefs.copies()[-1], other.exists()), (prefs.KEEP, first, True))
        with mock.patch.object(paths, "DATA_DIR", self.drive / "Documents" / "Chess Coach"):
            self.assertTrue(prefs.synced())
            self.games(paths.DATA_DIR)
            self.assertIsNone(prefs.backup())  # já está no OneDrive

    def test_installer_speaks_every_language(self):
        folder = Path(__file__).resolve().parent.parent / "scripts" / "installer"
        lines = (folder / "texts.iss").read_text(encoding="utf-8-sig").splitlines()
        keys = {l: {x.split("=")[0][3:] for x in lines if x.startswith(l + ".")} for l in ("en", "pt", "es", "fr", "de")}
        used = set(re.findall(r"CustomMessage\('(\w+)'\)|\{cm:(\w+)\}", (folder / "setup.iss").read_text(encoding="utf-8-sig")))
        for lang in keys:
            self.assertEqual(keys[lang], keys["en"])
            self.assertTrue({a or b for a, b in used} <= keys[lang])
            self.assertIn("PRIVACY", (folder / f"info.{lang}.txt").read_text(encoding="utf-8-sig"))


class FirstRunTest(unittest.TestCase):
    """A primeira abertura, quando ainda faltam o Stockfish e os livros."""

    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.listener = lan.Listener()
        self.url = self.listener.start(srv.app, "127.0.0.1")
        patch = mock.patch.object(srv, "polyglot_mgr", books.PolyglotManager(self.dir / "polyglot"))
        patch.start()
        self.addCleanup(patch.stop)
        self.addCleanup(self.listener.stop)

    def send(self, name, data, kind="application/octet-stream"):
        req = urllib.request.Request(f"{self.url}api/books?name={urllib.parse.quote(name)}", data=data, headers={"Content-Type": kind})
        try:
            with urllib.request.urlopen(req, timeout=20) as res:
                return res.status, json.loads(res.read())
        except urllib.error.HTTPError as e:
            with e:
                return e.code, json.loads(e.read())

    @staticmethod
    def book(uci):
        move = chess.Move.from_uci(uci)
        raw = move.to_square | move.from_square << 6
        return chess.polyglot.zobrist_hash(chess.Board()).to_bytes(8, "big") + raw.to_bytes(2, "big") + (10).to_bytes(2, "big") + bytes(4)

    def test_books(self):
        with urllib.request.urlopen(self.url + "api/books") as res:
            got = json.loads(res.read())
        self.assertEqual((got["books"], got["folder"]), ([], str(self.dir / "polyglot")))
        for name, data, kind, code in (("a.txt", self.book("e2e4"), None, 400), ("../a.bin", self.book("e2e4"), None, 400),
                                       ("a.bin", b"<html>", None, 400), ("a.bin", b"", None, 400),
                                       ("a.bin", self.book("e2e4"), "text/plain", 415)):
            self.assertEqual(self.send(name, data, kind or "application/octet-stream")[0], code, name)
        self.assertEqual(self.send("um livro.bin", self.book("e2e4"))[0], 200)
        got = self.send("Outro.bin", self.book("d2d4"))[1]["books"]
        self.assertEqual(got, [{"name": "Outro.bin", "active": True}, {"name": "um livro.bin", "active": False}])
        self.assertEqual(srv.polyglot_mgr.pick(chess.Board()), "d2d4")
        srv.polyglot_mgr.set_active("um livro.bin")
        again = books.PolyglotManager(self.dir / "polyglot")  # a escolha vale na próxima abertura
        self.assertEqual(again.pick(chess.Board()), "e2e4")

    def test_without_engine(self):
        def missing():
            raise engine.EngineMissing

        with mock.patch.object(srv, "find_stockfish", missing), mock.patch.object(engine, "find_stockfish", missing):
            req = urllib.request.Request(self.url + "api/sessions", data=b'{"kind": "play", "bot": 1}',
                                         headers={"Content-Type": "application/json"})
            with self.assertRaises(urllib.error.HTTPError) as caught:
                urllib.request.urlopen(req, timeout=20)
            with caught.exception as e:
                self.assertEqual(e.code, 503)
            self.assertFalse(engine.EngineManager().works())
            self.assertEqual(create(kind="puzzles")["kind"], "puzzles")  # o resto continua funcionando

    def test_book_with_a_stray_move_is_sorted(self):
        rows = [i.to_bytes(8, "big") + bytes(8) for i in range(2000)]
        rows[5], rows[1500] = rows[1500], rows[5]
        self.assertFalse(srv.polyglot_mgr.add("ruim.bin", b"".join(rows[:100])))
        rows = [i.to_bytes(8, "big") + bytes(8) for i in range(2000)]
        rows.append(rows.pop(700))
        self.assertTrue(srv.polyglot_mgr.add("quase.bin", b"".join(rows)))
        self.assertEqual((self.dir / "polyglot" / "quase.bin").read_bytes(), b"".join(sorted(rows)))

    def test_books_are_downloaded_from_the_page(self):
        files = {"gm2001.bin": self.book("e2e4"), "rodent.bin": b"trocado", "komodo.bin": self.book("d2d4")}
        catalog = [{**b, "sha256": hashlib.sha256(self.book("d2d4") if b["name"] == "rodent.bin" else files[b["name"]]).hexdigest()}
                   for b in bookstore.CATALOG]

        def open_url(url):
            res = mock.MagicMock(headers={})
            res.__enter__.return_value = res
            res.read = io.BytesIO(files[url.rsplit("/", 1)[1]]).read
            return res

        store_, shelf = bookstore.Bookstore(), srv.polyglot_mgr
        with mock.patch.object(bookstore, "CATALOG", catalog), mock.patch.object(installer, "open_url", open_url):
            store_.run(catalog, shelf)
            view = {b["name"]: b for b in store_.view(shelf)}
            self.assertEqual([view[n]["installed"] for n in files], [True, False, True])
            self.assertEqual(view["rodent.bin"]["error"], bookstore.ERRORS["corrupt"])
            self.assertEqual(shelf.pick(chess.Board()), "d2d4")  # o último baixado fica em uso
            with mock.patch.object(bookstore.threading, "Thread") as thread:
                store_.start(["gm2001.bin", "rodent.bin", "outro.bin"], shelf)
            self.assertEqual([b["name"] for b in thread.call_args.kwargs["args"][0]], ["rodent.bin"])
            self.assertEqual(store_.state["rodent.bin"]["status"], "waiting")
        with mock.patch.object(installer, "open_url", side_effect=OSError()):
            store_.run(catalog[1:2], shelf)
        self.assertEqual(store_.state["rodent.bin"]["error"], bookstore.ERRORS["network"])

    def test_engine_download(self):
        def run(works, download):
            setup = installer.EngineSetup(mock.Mock(works=mock.Mock(side_effect=works)))
            with mock.patch.object(setup, "_download", download):
                setup._run()
            return setup.view()

        self.assertEqual(run([True], None)["status"], "ready")
        self.assertEqual(run([False, True], mock.Mock())["status"], "ready")
        self.assertEqual(run([False, False], mock.Mock())["error"], installer.ERRORS["start"])
        self.assertEqual(run([False], mock.Mock(side_effect=OSError))["error"], installer.ERRORS["network"])
        self.assertEqual(run([False], mock.Mock(side_effect=installer.SetupError("disk")))["error"], installer.ERRORS["disk"])

    def test_corrupt_download_is_not_saved(self):
        res = mock.MagicMock(headers={"Content-Length": "4"})
        res.__enter__.return_value = res
        res.read.side_effect = [b"oops", b""]
        setup = installer.EngineSetup(mock.Mock())
        with mock.patch.object(installer, "open_url", return_value=res), mock.patch.object(installer, "ENGINE_DIR", self.dir), \
                mock.patch.object(installer, "BUILDS", mock.Mock(get=lambda _: ("a.zip", "0" * 64))):
            with self.assertRaises(installer.SetupError) as caught:
                setup._download()
        self.assertEqual(str(caught.exception), "corrupt")
        self.assertEqual(list(self.dir.iterdir()), [])

    def test_waiting_page(self):
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
        waiting = iniciar.Waiting(port)
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/") as res:
                self.assertIn(b"<progress>", res.read())
            self.assertTrue(iniciar.running(port))  # abrir de novo não começa outra instalação
            waiting.error = "sem internet"
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/users") as res:
                self.assertEqual(json.loads(res.read())["error"], "sem internet")
        finally:
            waiting.close()
        self.assertFalse(iniciar.running(port))


class LessonTest(unittest.TestCase):
    def test_moves_are_legal_and_sound(self):
        for lesson in lessons.LESSONS:
            steps = srv.api_lesson(lesson["id"])["steps"]
            for i, s in enumerate(steps):
                where = (lesson["id"], i)
                board = chess.Board(s["position"]["fen"])
                self.assertTrue(board.is_valid(), where)
                for a in s.get("arrows", []):
                    self.assertTrue({a[:2], a[2:]} <= set(chess.SQUARE_NAMES), where)
                if "find" not in s:
                    continue
                self.assertTrue(s["hint"] and s["done"], where)
                # Com mais de uma resposta, o passo seguinte não pode depender da escolhida.
                if len(s["find"]) > 1:
                    self.assertIn("fen", lesson["steps"][i + 1], where)
                best = srv.engine_mgr.analyze(board, depth=16, time_limit=1.0, multipv=1)["score"]["cp_equiv"]
                for uci in s["find"]:
                    after = chess.Board(s["after"][uci]["position"]["fen"])
                    got = srv.engine_mgr.analyze(after, depth=16, time_limit=1.0, multipv=1)["score"]["cp_equiv"]
                    loss = coach.mover_win(best, board.turn) - coach.mover_win(got, board.turn)
                    self.assertLess(loss, 6, (*where, uci))  # a ideia ensinada também é um bom lance

    def test_done_is_saved(self):
        srv.api_lesson_done("posto")
        self.assertEqual([x["id"] for x in srv.api_lessons() if x["done"]], ["posto"])
        self.assertEqual(srv.api_home()["lessons"]["done"], 1)
        with self.assertRaises(HTTPException):
            srv.api_lesson_done("nada")


class ExplorerTest(unittest.TestCase):
    RAW = {"white": 5, "draws": 3, "black": 2, "moves": [{"uci": "g1f3", "san": "Nf3", "averageRating": 2400, "white": 5, "draws": 3, "black": 1}],
           "topGames": [{"id": "abc", "winner": None, "year": 2020, "white": {"name": "A", "rating": 2700}, "black": {"name": "B", "rating": 2701}}]}

    def setUp(self):
        for patch in (mock.patch.object(explorer, "_pack", {}),
                      mock.patch.object(explorer, "SAVED_PATH", Path(tempfile.mkdtemp()) / "mestres.db")):
            patch.start()
            self.addCleanup(patch.stop)

    def answer(self):
        return mock.patch.object(online, "_open", return_value=json.dumps(self.RAW).encode())

    def test_position_is_asked_once(self):
        with self.answer() as get:
            for _ in range(2):
                r = srv.api_explorer("e2e4,e7e5")
            get.assert_called_once()
            quick = srv.api_explorer("d2d4", quick=True)
            get.assert_called_once()
            self.assertEqual((quick["masters"], quick["error"], quick["san"]), (None, "", ["d4"]))
            self.assertTrue(get.call_args.args[0].endswith("&play=e2e4,e7e5"))
        self.assertEqual((r["san"], r["masters"]["total"], r["masters"]["moves"][0]["total"]), (["e4", "e5"], 10, 9))
        with self.assertRaises(HTTPException):
            srv.api_explorer("e2e5")

    def test_visited_positions_work_offline(self):
        with self.answer():
            srv.api_explorer("e2e4,e7e5")
        with mock.patch.object(online, "_open", side_effect=OSError()) as get:
            self.assertEqual(srv.api_explorer("e2e4,e7e5")["masters"]["total"], 10)
            get.assert_not_called()
            # Dados antigos valem até haver internet de novo.
            with mock.patch.object(explorer, "FRESH", -1):
                self.assertEqual(srv.api_explorer("e2e4,e7e5")["masters"]["total"], 10)
                get.assert_called_once()
        explorer.SAVED_PATH.write_bytes(b"estragado" * 99)
        with self.answer():
            self.assertEqual(srv.api_explorer("e2e4,e7e5")["masters"]["total"], 10)

    def test_openings_come_ready(self):
        explorer._pack = None  # o arquivo que vem com o programa
        with mock.patch.object(online, "_open", side_effect=OSError()):
            for o in srv.OPENINGS:
                for n in range(len(o["moves"]) + 1):
                    self.assertIsNotNone(srv.api_explorer(",".join(o["moves"][:n]))["masters"], (o["id"], n))
        for epd, data in explorer.pack().items():
            explorer.expand(chess.Board(epd + " 0 1"), data)

    def test_offline_still_shows_the_position(self):
        for error in (OSError(), ValueError(), urllib.error.HTTPError("", 429, "", {}, None)):
            with mock.patch.object(online, "_open", side_effect=error):
                r = srv.api_explorer("e2e4")
            self.assertTrue(r["error"] and r["masters"] is None and r["position"]["legal"])


class RivalTest(unittest.TestCase):
    """Os outros motores, com o Stockfish fazendo o papel do arquivo baixado."""

    def setUp(self):
        self.data = engine.find_stockfish().read_bytes()
        self.file = ("https://exemplo/motor", hashlib.sha256(self.data).hexdigest(), 1)
        self.setup = rivals.RivalSetup("berserk", self.file)
        self.setup.target = Path(tempfile.mkdtemp()) / self.setup.target.name
        patch = mock.patch.dict(rivals.setups, {"berserk": self.setup}, clear=True)
        patch.start()
        self.addCleanup(patch.stop)
        self.addCleanup(self.setup.engine.close)

    def get(self, data):
        res = mock.MagicMock(headers={})
        res.__enter__.return_value = res
        res.read = io.BytesIO(data).read
        with mock.patch.object(installer, "open_url", return_value=res):
            self.setup._run()
        return srv.api_rivals()["berserk"]

    def test_download_and_play(self):
        self.assertTrue(next(b for b in srv.api_home()["bots"] if b["id"] == 11)["missing"])
        self.assertNotIn(12, [b["id"] for b in srv.api_home()["bots"]])  # sem versão para este computador
        with self.assertRaises(HTTPException):
            create(kind="play", bot=11, color="black")
        self.assertTrue(self.get(b"trocado")["error"])
        self.assertFalse(self.setup.target.exists())
        self.assertTrue(self.get(self.data)["installed"])
        s = create(kind="play", bot=11, color="black")
        self.assertEqual(len(srv.api_reply(s["id"])["moves"]), 1)

    def test_file_that_does_not_run_is_removed(self):
        with mock.patch.object(self.setup.engine, "works", return_value=False):
            self.assertEqual(self.get(self.data)["error"], rivals.ERRORS["start"])
        self.assertFalse(self.setup.target.exists())

    def test_suggestion_never_climbs_to_another_engine(self):
        def game(bot, won):
            return {"kind": "play", "status": "finished", "bot": bot, "color": "white", "outcome": {"winner": "white" if won else "black"}}
        profile = content.PROFILES["casual"]
        self.assertEqual(srv.suggested_bot([game(8, True)] * 2, profile), 8)
        self.assertEqual(srv.suggested_bot([game(11, False)], profile), 8)  # não está mais instalado


class LanguageTest(unittest.TestCase):
    LANGS = ("en", "es", "fr", "de")

    def test_every_text_is_translated(self):
        wanted = texts.js_texts() | texts.server_texts()
        self.assertGreater(len(wanted), 700)  # o leitor de textos continua achando tudo
        for lang in self.LANGS:
            self.assertEqual(sorted(wanted - set(texts.catalog(lang))), [], lang)

    def test_catalogs_agree(self):
        def gaps(text):
            return sorted(re.sub(r":\w+", "", g) for g in re.findall(r"\{[^}]+\}", text))

        keys = {lang: {k for k in texts.catalog(lang) if "|" not in k} for lang in self.LANGS}
        for lang in self.LANGS:
            self.assertEqual(keys[lang] ^ keys["en"], set(), lang)
            for source, translated in texts.catalog(lang).items():
                self.assertTrue(translated.strip(), source)
                if "|" not in source:
                    self.assertEqual(gaps(source), gaps(translated), f"{lang}: {source}")

    def test_opening_names(self):
        for lang, name in (("en", "Sicilian Defense"), ("es", "Defensa Siciliana"),
                           ("fr", "Défense sicilienne"), ("de", "Sizilianische Verteidigung")):
            self.assertEqual(srv.eco_db.names(lang)["Defesa Siciliana"], name)

    def test_launcher_texts(self):
        source = (texts.ROOT / "iniciar.py").read_text(encoding="utf-8")
        used = {"".join(re.findall(r'"([^"]*)"', m)) for m in re.findall(r'say\(((?:"[^"]*"\s*)+)', source)}
        self.assertEqual(used, set(iniciar.TEXTS))
        for text, others in iniciar.TEXTS.items():
            self.assertEqual({t.count("{}") for t in others}, {text.count("{}")}, text)


class OpeningReviewTest(unittest.TestCase):
    def drill(self, ref, day, errors=0, guided=False):
        return {"kind": "opening", "status": "finished", "ref": ref, "guided": guided, "errors": errors, "finished_at": day + "T10:00:00"}

    def test_schedule(self):
        plan = srv.opening_plan([self.drill("italiana", "2026-01-01", guided=True)])
        self.assertEqual(plan["italiana"]["due"], "2026-01-02")
        days = [self.drill("italiana", "2026-01-02"), self.drill("italiana", "2026-01-03")]
        self.assertEqual(srv.opening_plan(days)["italiana"]["due"], "2026-01-06")  # a segunda sem erro espera três dias
        days.append(self.drill("italiana", "2026-01-06", errors=2))
        self.assertEqual(srv.opening_plan(days)["italiana"]["due"], "2026-01-07")
        # Rever a explicação não adia a prática.
        days.append(self.drill("italiana", "2026-01-20", guided=True))
        self.assertEqual(srv.opening_plan(days)["italiana"]["due"], "2026-01-07")

    def test_most_missed_first(self):
        refs = [o["id"] for o in srv.OPENINGS[:3]]
        plan = srv.opening_plan([self.drill(refs[0], "2025-01-01"), self.drill(refs[1], "2025-02-01", errors=3),
                                 self.drill(refs[2], "2999-01-01")])
        self.assertEqual(srv.openings_due(plan), [refs[1], refs[0]])

    def test_missed_moves_are_listed(self):
        s = create(kind="opening", ref="italiana")
        move(s, "d2d4")
        r = move(s, "d2d4")
        self.assertEqual((r["errors"], r["missed"]), (2, ["1. e4"]))
        while s["status"] == "active":
            s = move(s, s["line"][len(s["moves"])])
            s = srv.api_reply(s["id"])
        tomorrow = (srv.date.today() + srv.timedelta(days=1)).isoformat()
        self.assertEqual(s["due"], tomorrow)


class RushTest(unittest.TestCase):
    def solve(self, s, right=True):
        raw = store.load_session(s["id"])
        item, board = raw["queue"][raw["index"]], srv.puzzle_board(raw)
        uci = item["solution"][raw["step"]]
        if not right:
            for m in board.legal_moves:
                after = board.copy()
                after.push(m)
                if m.uci() != uci and not after.is_checkmate():
                    uci = m.uci()
                    break
        return srv.api_solve(s["id"], srv.MoveRequest(uci=uci, ply=raw["step"]))

    def test_score_lives_and_review(self):
        s = create(kind="puzzles", rush=180)
        for _ in range(12):
            s = self.solve(s)
            self.assertTrue(s["correct"])
        solved = sum(r["ok"] for r in s["results"])
        self.assertGreaterEqual(solved, 8)
        while s["step"]:
            s = self.solve(s)
        solved = sum(r["ok"] for r in s["results"])
        for _ in range(3):
            s = self.solve(s, right=False)
        self.assertEqual(s["status"], "finished")
        self.assertGreater(s["clock_now"]["white"], 100)
        self.assertEqual(srv.api_home()["stats"]["rush"]["180"], solved)
        self.assertEqual(len(create(kind="puzzles", source="missed", game=s["id"])["results"]), 0)

    def test_time_runs_out(self):
        s = create(kind="puzzles", rush=300)
        for fn, req in ((srv.api_hint, srv.HintRequest()), (srv.api_reveal, None)):
            with self.assertRaises(HTTPException):
                fn(s["id"], req) if req else fn(s["id"])
        raw = store.load_session(s["id"])
        raw["rush"]["started"] -= 301
        store.save_session(raw)
        self.assertEqual(self.solve(s)["results"], [])
        self.assertEqual(srv.api_session(s["id"])["status"], "finished")


class UsersTest(unittest.TestCase):
    """Pelo servidor de verdade, porque o usuário vem do cookie de cada requisição."""

    def setUp(self):
        self.listener = lan.Listener()
        self.url = self.listener.start(srv.app, "127.0.0.1")

    def tearDown(self):
        srv.close_room()
        self.listener.stop()
        for u in store.load_users():
            if u["id"] != store.FIRST_USER:
                store.delete_user_data(u["id"])
        store.USERS_PATH.unlink(missing_ok=True)

    def call(self, path, body=None, user=None, method=None):
        req = urllib.request.Request(
            self.url + "api/" + path, method=method,
            data=None if body is None else json.dumps(body).encode(),
            headers={"Content-Type": "application/json", "Cookie": f"{srv.USER_COOKIE}={user or ''}"},
        )
        try:
            with urllib.request.urlopen(req, timeout=20) as res:
                return res.status, json.loads(res.read())
        except urllib.error.HTTPError as e:
            with e:
                return e.code, json.loads(e.read())

    def test_each_user_has_their_own_training(self):
        mine = create(kind="play", bot=1)["id"]  # sem usuários, como nas versões antigas
        self.assertTrue((store.DATA_DIR / "sessions" / f"{mine}.json").exists())
        self.assertEqual(self.call("home")[1]["user"]["id"], store.FIRST_USER)
        bia = self.call("users", {"name": " Bia ", "piece": "Q"})[1]
        self.assertEqual(bia["name"], "Bia")
        self.assertEqual(self.call("home")[0], 401)  # agora é preciso escolher
        self.assertEqual(self.call("home", user="../x")[0], 401)
        self.assertEqual(self.call("sessions", user=bia["id"])[1], [])
        self.assertEqual(self.call(f"sessions/{mine}", user=bia["id"])[0], 404)
        self.assertEqual(self.call(f"sessions/{mine}", user=store.FIRST_USER)[0], 200)
        self.call("profile", {"profile": "avancado"}, bia["id"])
        goals = {"puzzles": 0, "openings": 0, "games": 2, "days": 3}
        self.assertEqual(self.call("goals", {**goals, "games": 0}, bia["id"])[0], 400)
        self.assertEqual(self.call("goals", goals, bia["id"])[0], 200)
        home = self.call("home", user=bia["id"])[1]
        self.assertEqual((home["profile"], home["stats"]["goals"]), ("avancado", goals))
        self.assertEqual(self.call("home", user=store.FIRST_USER)[1]["stats"]["goals"], store.GOALS)

    def test_each_user_has_their_own_look(self):
        bia = self.call("users", {"name": "Bia"})[1]["id"]
        self.assertEqual(self.call("look", {"theme": "claro", "board": "madeira"}, bia)[0], 200)
        self.assertEqual(self.call("look", {"theme": "x\"y", "board": "madeira"}, bia)[0], 422)
        self.call(f"users/{bia}", {"name": "Bia Lima"}, bia)  # editar o nome mantém a aparência
        users = {u["id"]: u for u in self.call("users")[1]["users"]}
        self.assertEqual((users[bia]["name"], users[bia]["theme"], users[bia]["board"]), ("Bia Lima", "claro", "madeira"))
        self.assertNotIn("theme", users[store.FIRST_USER])

    def test_about(self):
        self.assertEqual(self.call("about")[1]["version"], srv.app.version)

    def test_first_setup(self):
        first = {"name": "Bia", "piece": "Q", "profile": "iniciante", "aim": "tatica", "lang": "es"}
        for wrong in ({"name": "  "}, {"piece": "x"}, {"profile": "x"}, {"aim": "x"}, {"lang": "x"}):
            self.assertIn(self.call("setup", {**first, **wrong})[0], (400, 422))
        self.assertEqual(self.call("users")[1]["users"][0]["name"], "Jogador")  # um pedido errado não muda nada
        bia = self.call("users", {"name": "Ana"})[1]["id"]
        self.assertEqual(self.call("setup", first, bia)[0], 200)
        home = self.call("home", user=bia)[1]
        self.assertEqual((home["user"]["name"], home["user"]["piece"], home["user"]["lang"]), ("Bia", "Q", "es"))
        self.assertEqual((home["profile"], home["stats"]["goals"]), ("iniciante", content.AIMS["tatica"]["goals"]))

    def test_aims_say_their_goals(self):
        for aim in content.AIMS.values():
            shown = sorted(int(n) for n in re.findall(r"\d+", aim["about"]))
            goals = {k: v for k, v in aim["goals"].items() if v and (k != "days" or "semana" in aim["about"])}
            self.assertEqual(shown, sorted(goals.values()), aim["name"])
            srv.GoalsRequest(**aim["goals"])

    def test_language(self):
        self.call("profile", {"profile": "casual"})
        self.assertEqual(self.call("users")[1]["lang"], "pt")  # treinava antes de haver idiomas
        bia = self.call("users", {"name": "Bia"})[1]["id"]
        self.assertIsNone(self.call("users", user=bia)[1]["lang"])  # a tela escolhe pelo navegador
        self.call("look", {"theme": "claro", "board": "madeira", "lang": "fr"}, bia)
        self.call("profile", {"profile": "casual"}, bia)
        self.call("look", {"theme": "indigo", "board": "azul"}, bia)  # sem idioma, mantém o escolhido
        self.assertEqual(self.call("users", user=bia)[1]["lang"], "fr")
        self.assertEqual(self.call("openings/es")[1]["Defesa Siciliana"], "Defensa Siciliana")

    def test_delete_keeps_the_other_users(self):
        self.assertEqual(self.call(f"users/{store.FIRST_USER}", method="DELETE")[0], 409)
        bia = self.call("users", {"name": "Bia"})[1]["id"]
        kept = self.call("sessions", {"kind": "play", "bot": 1}, bia)[1]["id"]
        create(kind="play", bot=1)
        self.assertEqual(self.call(f"users/{store.FIRST_USER}", method="DELETE")[0], 200)
        self.assertEqual(list((store.DATA_DIR / "sessions").glob("*.json")), [])
        self.assertEqual([s["id"] for s in self.call("sessions")[1]], [kept])

    def test_friend_plays_with_the_host_who_invited(self):
        bia = self.call("users", {"name": "Bia"})[1]["id"]
        s = self.call("friend", {"name": "Bia", "color": "black"}, bia)[1]
        self.assertEqual(self.call("friend/addresses", user=store.FIRST_USER)[0], 200)  # outro usuário entrou
        base = srv.ROOM.url.split("#")[0] + "api/"
        headers = {"Content-Type": "application/json"}
        body = json.dumps({"code": srv.ROOM.code, "name": "Leo"}).encode()
        with urllib.request.urlopen(urllib.request.Request(base + "join", body, headers), timeout=10) as res:
            headers["X-Guest"] = json.loads(res.read())["token"]
        body = json.dumps({"uci": "e2e4", "ply": 0}).encode()
        with urllib.request.urlopen(urllib.request.Request(base + "move", body, headers), timeout=10) as res:
            self.assertEqual(res.status, 200)
        self.assertEqual(len(self.call(f"sessions/{s['id']}", user=bia)[1]["moves"]), 1)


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

    def test_clock_and_chess960_with_a_friend(self):
        self.s = srv.api_friend(srv.FriendRequest(name="Ana", color="white", time="5+0", chess960=True))
        self.sid = self.s["id"]
        self.join()
        move(self.s, "a2a3")
        state = self.guest("api/move", {"uci": "a7a6", "ply": 1})[1]
        self.assertEqual((state["clock_now"]["running"], state["initial_fen"]), ("white", self.s["initial_fen"]))
        raw = store.load_session(self.sid)
        raw["clock"]["since"] -= 400
        store.save_session(raw)
        self.assertEqual(self.guest("api/state")[1]["outcome"]["winner"], "black")
        again = srv.api_friend_rematch(self.sid)
        self.assertEqual((again["time"], again["chess960"], again["color"]), ("5+0", True, "black"))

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
