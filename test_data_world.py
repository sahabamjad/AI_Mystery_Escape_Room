import tempfile
from pathlib import Path
from unittest import mock

import numpy as np
import pandas as pd

from escape_room import data_loader
from escape_room.mansion import Mansion
from escape_room.navigation import flood_distance
from escape_room.search import bfs
from escape_room.world import generate_world

from .helpers import DATA, GameTest


class DataTests(GameTest):
    def test_load(self):
        """TC01 All CSV and JSON files load with Pandas
        Expected: 8 rooms, 5 puzzles, 6 endings"""
        self.assertEqual((len(DATA.rooms), len(DATA.puzzle_config["puzzles"]), len(DATA.endings)), (8, 5, 6))
        self.note(f"{len(DATA.rooms)} rooms, {len(DATA.objects)} objects, {len(DATA.spots)} hiding places, {len(DATA.endings)} endings")

    def test_cleaning(self):
        """TC02 Cleaning removes empty and duplicate rows and trims spaces
        Expected: 4 dirty rows become 2 clean rows"""
        report = []
        dirty = pd.DataFrame({"id": [" Foyer ", "foyer", "", "hall"], "name": ["  A ", "B", "C", None]})
        clean = data_loader.clean_frame(dirty, "id", "demo", report)
        self.assertEqual(clean["id"].tolist(), ["foyer", "hall"])
        self.assertEqual(clean["name"].tolist(), ["A", ""])
        self.note(f"{report[0]['rows_read']} rows read, {report[0]['rows_kept']} kept")

    def test_bad_reference(self):
        """TC03 A wrong room name in a data file is reported
        Expected: DataValidationError"""
        with tempfile.TemporaryDirectory() as folder:
            for f in data_loader.DATA_DIR.iterdir():
                (Path(folder) / f.name).write_text(f.read_text(encoding="utf-8").replace("foyer,library,Walk", "foyer,libary,Walk"), encoding="utf-8")
            with mock.patch.object(data_loader, "DATA_DIR", Path(folder)):
                with self.assertRaises(data_loader.DataValidationError) as error:
                    data_loader.load_game_data()
        self.note(str(error.exception))

    def test_missing_file(self):
        """TC04 A missing data file is reported
        Expected: DataValidationError"""
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(data_loader, "DATA_DIR", Path(folder)):
            with self.assertRaises(data_loader.DataValidationError):
                data_loader.load_game_data()


class MapTests(GameTest):
    def test_everything_reachable(self):
        """TC05 Every object can be reached on foot when all doors are open
        Expected: all objects reachable"""
        m = Mansion(DATA)
        facts = {"flag:cellar_open", "flag:passage"}
        dist = flood_distance(m.walkable(facts), (22, 24))
        for name in DATA.objects:
            self.assertTrue(any(np.isfinite(dist[y, x]) for x, y in m.access_tiles(name, facts)), name)
        self.note(f"{len(DATA.objects)} of {len(DATA.objects)} objects reachable")

    def test_doors_follow_rules(self):
        """TC06 The cellar and the secret passage are closed until their rule is true
        Expected: tiles blocked before, open after"""
        m = Mansion(DATA)
        for tile, fact in (((37, 20), "flag:cellar_open"), ((5, 10), "flag:passage")):
            self.assertFalse(m.walkable()[tile[1], tile[0]])
            self.assertTrue(m.walkable({fact})[tile[1], tile[0]])


class WorldTests(GameTest):
    def test_all_solvable(self):
        """TC07 300 random mansions can all be completed through the main door
        Expected: BFS finds a way out in every one"""
        for seed in range(300):
            w = generate_world(DATA, seed)
            self.assertTrue(bfs(w, w.start_state, ["end:front_door"]).found)
        self.note("300 of 300 solvable")

    def test_same_seed(self):
        """TC08 The same mansion number gives the same mansion
        Expected: identical snapshots"""
        self.assertEqual(generate_world(DATA, 77).snapshot(), generate_world(DATA, 77).snapshot())

    def test_variety(self):
        """TC09 Different numbers give different mansions
        Expected: at least 95 of 100 layouts differ"""
        worlds = [generate_world(DATA, s) for s in range(100)]
        layouts = len({str(w.loot) for w in worlds})
        self.assertGreaterEqual(layouts, 95)
        self.note(f"{layouts} different layouts, {len({tuple(w.code_digits) for w in worlds})} different safe codes in 100 mansions")
