"""Shared helpers: a small robot that plays by calling the engine directly."""
import unittest

from escape_room.caretaker import Percepts
from escape_room.data_loader import load_game_data
from escape_room.engine import GameEngine
from escape_room.search import astar
from escape_room.world import generate_world

DATA = load_game_data()
FAR = {"cx": 7.0, "cy": 27.5}


def new_engine(seed=42, level=2):
    return GameEngine(generate_world(DATA, seed), level)


def stand_at(engine, object_id):
    """Put the player on a free tile beside an object."""
    x, y = engine.mansion.access_tiles(object_id, engine.player.facts)[0]
    engine.player.room = DATA.objects[object_id].room
    engine.player.x, engine.player.y = x + 0.5, y + 0.5


def solve_open_puzzle(engine):
    z = engine.active_puzzle
    answer = {"number": lambda: z.answer, "code": lambda: z.code, "fuse": lambda: ",".join(map(str, z.solution)),
              "melody": lambda: ",".join(map(str, z.notes))}[z.kind]()
    return engine.submit_puzzle(str(answer))


def play_to(engine, ending):
    """Follow the A* plan until the ending is reached."""
    for _ in range(80):
        if engine.ending:
            break
        plan = astar(engine.world, engine.player.search_state(), [f"end:{ending}"])
        action = next(a for a in plan.path if a.type != "move")
        stand_at(engine, action.object_id)
        if action.type == "answer":
            engine.answer_riddle(action.object_id)
        else:
            engine.perform(action.action_id)
            if engine.active_puzzle:
                solve_open_puzzle(engine)
    return engine.ending


def percepts(t=30.0, cx=20.5, cy=20.5, facing=0.0, px=24.5, py=20.5, **kw):
    return Percepts(t=t, cx=cx, cy=cy, facing=facing, px=px, py=py, **kw)


class GameTest(unittest.TestCase):
    def note(self, text):
        self._notes = getattr(self, "_notes", []) + [text]
