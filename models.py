"""Core data classes of the game: Room, Item, Clue, Action, Player.

Every piece of knowledge in the game is stored as a *fact* string with a prefix:

    item:<name>      an object the player carries         (e.g. item:lantern)
    clue:<name>      a piece of knowledge in the notebook  (e.g. clue:digit_1)
    flag:<name>      something that happened in the world (e.g. flag:cellar_forced)
    searched:<spot>  a hiding place that was already searched
    end:<ending>     the game has ended with this ending

Using one simple notation lets the rule engine, the search algorithms and the
save system all work with the same data.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import FrozenSet, Set

# --------------------------------------------------------------------------
# Static world objects (loaded from the CSV / JSON data files)
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class Room:
    """A location of the mansion. x, y, w, h are its floor area in tiles."""
    room_id: str
    name: str
    x: int
    y: int
    w: int
    h: int
    floor: str
    dark: bool
    description: str

    def contains(self, tx: int, ty: int) -> bool:
        return self.x <= tx < self.x + self.w and self.y <= ty < self.y + self.h


@dataclass(frozen=True)
class WorldObject:
    """A piece of furniture (or wall fitting) placed on the tile map."""
    object_id: str
    name: str
    room: str
    sprite: str
    x: int
    y: int
    w: int
    h: int
    solid: bool
    hide: bool               # the player can hide inside it
    riddle_target: bool      # can be offered as the answer of a riddle
    story: str

    def tiles(self):
        return [(x, y) for y in range(self.y, self.y + self.h) for x in range(self.x, self.x + self.w)]

    def distance(self, px: float, py: float) -> float:
        """Distance in tiles from a point to the edge of the object."""
        dx = max(self.x - px, 0, px - (self.x + self.w))
        dy = max(self.y - py, 0, py - (self.y + self.h))
        return (dx * dx + dy * dy) ** 0.5


@dataclass(frozen=True)
class Item:
    """A physical object the player can pick up and keep in the inventory."""
    fact_id: str          # e.g. "item:lantern"
    name: str
    icon: str
    description: str
    found_text: str

    @property
    def kind(self) -> str:
        return "item"


@dataclass(frozen=True)
class Clue:
    """A piece of knowledge written into the player's notebook.

    The text of a clue is a *template* because the numbers inside it are
    randomised for every new game (see world.py).
    """
    fact_id: str          # e.g. "clue:digit_1"
    name: str
    icon: str
    description: str
    template: str

    @property
    def kind(self) -> str:
        return "clue"

    def render(self, params: dict) -> str:
        """Fill the template with this game's random numbers."""
        try:
            return self.template.format(**params)
        except (KeyError, IndexError):
            return self.template


@dataclass(frozen=True)
class HidingSpot:
    """A piece of furniture that may hide an item or a clue."""
    spot_id: str
    object_id: str
    room: str
    label: str
    requires: FrozenSet[str]
    locked_text: str
    empty_text: str
    holds: str = ""               # fixed content ("" = random or empty)


@dataclass(frozen=True)
class Action:
    """One choice the player can make (a branch of the decision tree).

    ``requires`` are rules that are enforced while playing (items / clues / flags).
    ``knows`` are extra facts that only the *search* assumes the player has
    figured out (for example the digits of the code lock). A human may try to
    open the safe without them, but a computer cannot "guess" a code.
    """
    action_id: str
    room: str
    label: str
    type: str                     # move|search|look|puzzle|riddle|answer|open|risky|trap|ending
    object_id: str = ""
    requires: FrozenSet[str] = frozenset()
    knows: FrozenSet[str] = frozenset()
    forbids: FrozenSet[str] = frozenset()
    gives: FrozenSet[str] = frozenset()
    dest: str = ""                # destination room for "move" actions
    puzzle_id: str = ""
    ending_id: str = ""
    alarm: int = 0
    time_penalty: int = 0         # seconds lost
    noise: int = 0                # how many tiles the sound travels
    hold: float = 1.0             # seconds the player must hold the key
    cost: int = 1                 # cost used by A* (risky choices are expensive)
    text: str = ""
    success_text: str = ""
    locked_text: str = ""
    spot_id: str = ""             # for "search" actions

    @property
    def useful_for_search(self) -> bool:
        """Traps and empty searches never help to escape, so A*/BFS skip them."""
        if self.type == "trap":
            return False
        if self.type == "search":
            return any(not g.startswith("searched:") for g in self.gives)
        return True


# --------------------------------------------------------------------------
# Dynamic object: the player
# --------------------------------------------------------------------------


@dataclass
class Player:
    """Everything about the player that changes during the night."""
    room: str = "foyer"
    x: float = 22.0
    y: float = 24.5
    facts: Set[str] = field(default_factory=set)
    alarms: int = 0               # strikes: caught by the caretaker, bells, broken doors
    times_caught: int = 0
    actions_done: int = 0
    elapsed: float = 0.0          # real seconds played
    penalty: float = 0.0          # extra seconds lost (hints, potion, being caught)
    hints_used: int = 0
    wrong_attempts: int = 0
    bottles: int = 1
    visited: Set[str] = field(default_factory=lambda: {"foyer"})

    def has(self, fact: str) -> bool:
        return fact in self.facts

    @property
    def inventory(self) -> list:
        return sorted(f for f in self.facts if f.startswith("item:"))

    @property
    def notebook(self) -> list:
        return sorted(f for f in self.facts if f.startswith("clue:"))

    def search_state(self) -> tuple:
        """Hashable snapshot used by the search algorithms."""
        return (self.room, frozenset(self.facts))
