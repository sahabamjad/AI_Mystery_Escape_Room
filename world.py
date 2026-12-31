"""World generation with NumPy randomisation and a solvability check.

For every new game a *seed* is turned into a random world:

* the 3-digit safe code (the stopped clock, a sum, the candle flames),
* which hiding place holds which clue / tool,
* which riddle is painted on the frame (one candidate per difficulty level),
* where glass bottles lie on the floor.

Random placement can create impossible games (for example the lantern hidden
inside a dark cellar crate that needs the lantern).  Therefore every world is
checked with Breadth-First Search; if no escape exists a new random world is
generated automatically.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional

import numpy as np

from .data_loader import GameData
from .mansion import Mansion
from .models import Action
from .rules import State
from .search import bfs


class WorldGenerationError(Exception):
    """No solvable world could be generated."""


@dataclass
class World:
    data: GameData
    seed: int
    loot: Dict[str, Optional[str]]          # spot_id -> fact (or None for empty spots)
    code_digits: List[int]
    clue_params: Dict[str, dict]
    riddles: Dict[str, str]                 # difficulty level -> riddle id
    bottles: List[List[int]]                # tiles with a glass bottle
    attempts: int = 1
    riddle_id: str = ""                     # the riddle that is active in this game
    all_actions: Dict[str, Action] = field(default_factory=dict)
    actions_by_room: Dict[str, List[Action]] = field(default_factory=dict)

    def __post_init__(self):
        self.riddle_id = self.riddle_id or self.riddles["2"]
        self._build_actions()

    def set_riddle(self, riddle_id: str) -> None:
        """Fix the riddle. The room of its answer changes, so the actions do too."""
        self.riddle_id = riddle_id
        self._build_actions()

    @property
    def riddle(self) -> dict:
        table = self.data.riddles
        return table[table["riddle_id"] == self.riddle_id].iloc[0].to_dict()

    # ------------------------------------------------------------------
    def _build_actions(self) -> None:
        actions = dict(self.data.base_actions)
        for spot in self.data.spots.values():
            loot = self.loot.get(spot.spot_id)
            gives = {f"searched:{spot.spot_id}"}
            if loot:
                gives.add(loot)
            actions[f"search_{spot.spot_id}"] = Action(
                action_id=f"search_{spot.spot_id}", room=spot.room, label=spot.label,
                type="search", object_id=spot.object_id, requires=spot.requires, gives=frozenset(gives),
                locked_text=spot.locked_text, spot_id=spot.spot_id)
        answer = self.data.objects[self.riddle["object_id"]]
        actions["answer_riddle"] = Action(
            action_id="answer_riddle", room=answer.room, object_id=answer.object_id,
            label=f"Answer the riddle: the {answer.name}", type="answer",
            requires=frozenset({"flag:riddle_read"}), gives=frozenset({"item:brass_key"}))
        self.all_actions = actions
        by_room: Dict[str, List[Action]] = {}
        for action in actions.values():
            by_room.setdefault(action.room, []).append(action)
        self.actions_by_room = by_room

    # ------------------------------------------------------------------
    @property
    def start_state(self) -> State:
        return ("foyer", frozenset())

    def clue_text(self, fact: str) -> str:
        return self.data.items[fact].render(self.clue_params.get(fact, {}))

    def fact_name(self, fact: str) -> str:
        if fact in self.data.items:
            return self.data.items[fact].name
        return fact.split(":", 1)[-1].replace("_", " ").title()

    def snapshot(self) -> dict:
        """Everything needed to rebuild this exact world later (for saving)."""
        return {"seed": self.seed, "loot": self.loot, "code_digits": self.code_digits,
                "clue_params": self.clue_params, "riddles": self.riddles,
                "bottles": self.bottles, "attempts": self.attempts, "riddle_id": self.riddle_id}

    @classmethod
    def from_snapshot(cls, data: GameData, snap: dict) -> "World":
        return cls(data, int(snap["seed"]), dict(snap["loot"]), list(snap["code_digits"]),
                   dict(snap["clue_params"]), dict(snap["riddles"]), [list(b) for b in snap["bottles"]],
                   int(snap.get("attempts", 1)), snap.get("riddle_id", ""))


# ----------------------------------------------------------------------


def _random_world(data: GameData, seed: int, attempt: int) -> World:
    rng = np.random.default_rng([seed, attempt])

    # --- the safe code: clock hour, a sum on a note, candle flames
    d1 = int(rng.integers(1, 10))
    d2 = int(rng.integers(2, 10))
    d3 = int(rng.integers(1, 10))
    a2 = int(rng.integers(1, d2))                 # a2 + b2 = d2
    clue_params = {"clue:digit_2": {"a": a2, "b": d2 - a2},
                   "clue:clock_hour": {"value": d1}, "clue:flames": {"value": d3}}

    # --- hide every loose item / clue in a random hiding place
    given_by_actions = {"item:brass_key"}         # reward of the riddle
    for action in data.base_actions.values():
        given_by_actions |= action.gives
    loot_list = [f for f in data.items if f not in given_by_actions]
    order = rng.permutation(len(loot_list))
    spot_ids = list(data.spots)
    loot: Dict[str, Optional[str]] = {s: data.spots[s].holds or None for s in spot_ids}
    loot_list = [f for f in loot_list if f not in loot.values()]
    order = rng.permutation(len(loot_list))
    for idx in order:
        fact = loot_list[int(idx)]
        free = [s for s in spot_ids if loot[s] is None and fact not in data.spots[s].requires]
        if not free:
            raise WorldGenerationError("not enough hiding places")
        loot[free[int(rng.integers(0, len(free)))]] = fact

    # --- one riddle per difficulty level, and bottles on free floor tiles
    riddles = {}
    for level in ("1", "2", "3"):
        pool = data.riddles.loc[data.riddles["tier"] == int(level), "riddle_id"].tolist()
        riddles[level] = pool[int(rng.integers(0, len(pool)))]
    mansion = Mansion(data)
    rooms = [r for r in data.rooms if r not in ("foyer", "cellar")]
    bottles = []
    for i in rng.permutation(len(rooms))[:data.puzzle_config["bottles_in_house"]]:
        tiles = mansion.free_tiles(rooms[int(i)])
        bottles.append(list(tiles[int(rng.integers(0, len(tiles)))]))

    return World(data, seed, loot, [d1, d2, d3], clue_params, riddles, bottles, attempt)


def is_solvable(world: World) -> bool:
    """True if BFS finds a way out through the main door for every riddle level."""
    for riddle_id in world.riddles.values():
        world.set_riddle(riddle_id)
        if not bfs(world, world.start_state, goals=["end:front_door"]).found:
            return False
    return True


def generate_world(data: GameData, seed: int, max_attempts: int = 200) -> World:
    """Create a random world and make sure it can be completed."""
    for attempt in range(1, max_attempts + 1):
        world = _random_world(data, seed, attempt)
        if is_solvable(world):
            world.set_riddle(world.riddles["2"])
            return world
    raise WorldGenerationError(f"No solvable world found for seed {seed}")
