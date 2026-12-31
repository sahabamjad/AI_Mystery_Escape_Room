import json
import tempfile
from pathlib import Path

import numpy as np

from escape_room.bridge import GameBridge
from escape_room.puzzles import create_puzzle, generate_sequence
from escape_room.save_load import SaveError, engine_from_text, load_game, save_game

from .helpers import DATA, GameTest, new_engine, percepts, play_to, solve_open_puzzle, stand_at

ROOT = Path(__file__).resolve().parent.parent


class PuzzleTests(GameTest):
    def test_sequences(self):
        """TC31 Every number sequence fits on the three wheels
        Expected: 6 types x 300 answers between 0 and 999"""
        for kind in ("arithmetic", "geometric", "increasing_diff", "squares_plus", "fibonacci_like", "alternating_ops"):
            for s in range(300):
                terms, answer, _ = generate_sequence(kind, np.random.default_rng(s))
                self.assertTrue(0 <= answer <= 999 and len(terms) >= 5)

    def test_fuses(self):
        """TC32 The fuse box always has a solution
        Expected: solved for 3 levels x 100"""
        for level in (1, 2, 3):
            for s in range(100):
                z = create_puzzle("fuse_box", DATA.puzzle_config, level, np.random.default_rng(s), {}, [])
                self.assertTrue(z.check(",".join(map(str, z.solution))))

    def test_bad_input(self):
        """TC33 Badly formed answers are refused without a penalty
        Expected: message, no wrong attempt counted"""
        g = new_engine()
        for obj, action, bad in (("cabinet", "cabinet_dial", "abc"), ("fuse_box", "fuse_box_wire", "99"), ("piano", "play_piano", "9")):
            stand_at(g, obj)
            g.perform(action)
            self.assertFalse(g.submit_puzzle(bad).ok)
            g.close_puzzle()
        self.assertEqual(g.player.wrong_attempts, 0)

    def test_wrong_makes_noise(self):
        """TC34 A wrong answer is counted and makes a noise the caretaker can hear
        Expected: 1 wrong attempt, 1 noise"""
        g = new_engine()
        stand_at(g, "cabinet")
        g.perform("cabinet_dial")
        g.submit_puzzle("998")
        self.assertEqual((g.player.wrong_attempts, len(g.pending_noises)), (1, 1))

    def test_riddle(self):
        """TC35 The riddle is answered by touching the right object
        Expected: wrong object refused, right object gives the brass key"""
        g = new_engine()
        stand_at(g, "painting")
        g.perform("read_painting")
        right = g.puzzles["riddle_painting"].object_id
        wrong = "harp" if right != "harp" else "bust"
        stand_at(g, wrong)
        self.assertFalse(g.answer_riddle(wrong).ok)
        stand_at(g, right)
        self.assertTrue(g.answer_riddle(right).ok)
        self.assertIn("item:brass_key", g.player.facts)


class RuleTests(GameTest):
    def test_locked(self):
        """TC36 Locks open only with the right item
        Expected: desk, safe, crate and main door refuse at the start"""
        g = new_engine()
        g.player.facts.add("flag:cellar_open")
        for obj, action in (("desk", "search_writing_desk"), ("safe", "open_safe"), ("crate", "search_crate"), ("main_door", "exit_front")):
            stand_at(g, obj)
            self.assertFalse(g.perform(action).ok)
        g.player.facts.add("item:brass_key")
        stand_at(g, "desk")
        self.assertTrue(g.perform("search_writing_desk").ok)

    def test_distance(self):
        """TC37 An object cannot be used from another room
        Expected: refused"""
        g = new_engine()
        self.assertFalse(g.perform("search_globe").ok)

    def test_risky(self):
        """TC38 Risky choices help and hurt
        Expected: cellar open with one strike; passage open with noise; potion costs 40 s"""
        g = new_engine()
        for obj, action in (("cellar_door", "force_cellar"), ("lever", "pull_lever"), ("flask", "drink_flask")):
            stand_at(g, obj)
            g.perform(action)
        self.assertLessEqual({"flag:cellar_open", "flag:passage", "flag:potion"}, g.player.facts)
        self.assertEqual((g.player.alarms, g.player.penalty, len(g.pending_noises)), (1, 40, 2))


class EndingTests(GameTest):
    def _ending(self, name):
        for seed in range(10):
            g = new_engine(seed)
            self.assertEqual(play_to(g, name), name)
        self.note(f"10 of 10 games, last score {g.score}")

    def test_front(self):
        """TC39 Ending: Front Door Escape
        Expected: reached in 10 different mansions"""
        self._ending("front_door")

    def test_truth(self):
        """TC40 Ending: The Truth Revealed
        Expected: reached in 10 different mansions"""
        self._ending("truth")

    def test_tunnel(self):
        """TC41 Ending: Secret Tunnel Escape
        Expected: reached in 10 different mansions"""
        self._ending("tunnel")

    def test_peace(self):
        """TC42 Ending: Rest in Peace
        Expected: reached in 10 different mansions"""
        self._ending("peace")

    def test_caught(self):
        """TC43 Three catches on Normal end the night
        Expected: strike, back to the foyer, then ending caught"""
        g = new_engine()
        for n in range(3):
            for i in range(6):
                if g.ending:
                    break
                before = g.player.times_caught
                g.tick(percepts(t=g.player.elapsed + 20 + i * 0.3, cx=20.0, cy=20.5, px=20.6, py=20.5))
                if g.player.times_caught > before:
                    break
        self.assertEqual((g.ending, g.player.alarms, g.player.room), ("caught", 3, "foyer"))

    def test_time(self):
        """TC44 The night ends when the time is over
        Expected: ending out_of_time"""
        g = new_engine()
        g.tick(percepts(t=g.time_limit + 1, cx=2.5, cy=3.5))
        self.assertEqual(g.ending, "out_of_time")


class HintAndSaveTests(GameTest):
    def test_hint(self):
        """TC45 The hint button: first a room, then the exact step with a trail
        Expected: two different texts, a path, 30 s lost"""
        g = new_engine()
        a, b = g.get_hint().message, g.get_hint().message
        self.assertNotEqual(a, b)
        self.assertTrue(g.hint_path)
        self.assertEqual(g.player.penalty, 30)
        self.note(b)

    def test_save_load(self):
        """TC46 A game saved in the middle continues exactly
        Expected: same state, and it can still be won"""
        g = new_engine(5)
        stand_at(g, "fuse_box")
        g.perform("fuse_box_wire")
        solve_open_puzzle(g)
        g.tick(percepts(t=61))
        with tempfile.TemporaryDirectory() as folder:
            save_game(g, "test", Path(folder))
            h = load_game(DATA, "test", Path(folder))
        self.assertEqual(json.dumps(g.to_dict(), default=str), json.dumps(h.to_dict(), default=str))
        self.assertEqual(play_to(h, "front_door"), "front_door")

    def test_bad_saves(self):
        """TC47 Damaged, foreign or unsafe save files are refused
        Expected: SaveError, no crash"""
        good = new_engine().to_dict()
        damaged = {**good, "player": {"room": "nowhere"}}
        for text in ("not json", "[]", "{}", json.dumps(damaged), json.dumps({**good, "version": 1})):
            with self.assertRaises(SaveError):
                engine_from_text(DATA, text)
        with self.assertRaises(SaveError):
            save_game(new_engine(), "../evil")

    def test_history(self):
        """TC48 Every move is written down for the summary
        Expected: room, time, choice and number of options stored"""
        g = new_engine()
        g.move_to(22, 9)
        stand_at(g, "bookshelf")
        g.perform("search_bookshelf")
        self.assertEqual([h["type"] for h in g.history], ["move", "search"])
        self.assertGreater(g.history[0]["options"], 3)


class BridgeTests(GameTest):
    def test_once_and_in_order(self):
        """TC49 Repeated or merged browser messages are handled exactly once
        Expected: 1 hint counted after the same message arrives twice"""
        b = GameBridge(new_engine(), 1)
        message = {"game": 1, "client": "x", "events": [{"id": 2, "type": "hint", "t": 5}, {"id": 1, "type": "throw", "t": 4}]}
        self.assertEqual((b.receive(message), b.receive(message)), (2, 0))
        self.assertEqual((b.engine.player.hints_used, b.engine.player.bottles), (1, 0))

    def test_no_cheating(self):
        """TC50 The view for the browser never contains the puzzle answers
        Expected: no answer, code or solution fields"""
        g = new_engine()
        b = GameBridge(g, 1)
        for obj, action in (("cabinet", "cabinet_dial"), ("fuse_box", "fuse_box_wire")):
            stand_at(g, obj)
            g.perform(action)
            self.assertFalse({"answer", "solution", "code", "helper"} & set(b.view()["puzzle"]))
            g.close_puzzle()
        json.dumps(b.view())

    def test_page(self):
        """TC51 The complete Streamlit page starts without an error
        Expected: 5 tabs, save buttons, no exception"""
        from streamlit.testing.v1 import AppTest
        page = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60).run()
        self.assertFalse(page.exception)
        self.assertEqual([t.label for t in page.tabs], ["Play", "Decision trees", "Search lab", "Night report", "About the AI"])

    def test_search_lab(self):
        """TC52 The Search lab runs both algorithms from the page
        Expected: tables with BFS and A*, no exception"""
        from streamlit.testing.v1 import AppTest
        page = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60).run()
        page.button(key="lab_run").click().run()
        self.assertFalse(page.exception)
        self.assertEqual(page.dataframe[0].value["Algorithm"].tolist(), ["BFS", "A*"])
