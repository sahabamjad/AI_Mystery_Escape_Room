"""Mr. Harrow, the caretaker: an AI agent that hunts the player in real time.

About twice per second the game reports what is happening in the house and the
caretaker thinks once (sense -> decide -> plan):

1. SENSE   Can he see the player? (distance, viewing angle, walls, candle light)
           Can he hear something?  (sound spreads through the house with BFS)
2. DECIDE  A hand-made binary DECISION TREE picks one behaviour.
3. PLAN    A* on the tile map gives the walking route for that behaviour.

The browser only moves his body along the route. Every decision is made here.
"""
from __future__ import annotations

import math
import time
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Tuple

import numpy as np

from .mansion import Mansion
from .navigation import flood_distance, grid_astar, grid_bfs, line_of_sight

VIEW_ANGLE = math.radians(110)          # width of his field of view
CATCH_RANGE = 1.0


@dataclass
class Percepts:
    """One report from the running game. All positions are in tiles."""
    t: float
    cx: float
    cy: float
    facing: float
    px: float
    py: float
    light_on: bool = True
    hidden_in: str = ""                              # object id, "" = not hiding
    noises: List[Tuple[float, float, float]] = field(default_factory=list)   # x, y, radius


# ------------------------------------------------------------ decision tree --

@dataclass
class Leaf:
    behaviour: str


@dataclass
class Question:
    text: str
    test: Callable[["Caretaker"], bool]
    yes: object
    no: object


def build_brain() -> Question:
    """The decision tree. Read it from top to bottom like a flow chart."""
    return Question(
        "Do I see someone?", lambda c: c.sees_player,
        yes=Question("Am I sure?", lambda c: c.suspicion >= 1.0,
                     yes=Leaf("chase"), no=Leaf("inspect")),
        no=Question(
            "Did I just lose them?", lambda c: c.t - c.last_seen_t < c.memory,
            yes=Question("Did I watch them hide?", lambda c: bool(c.saw_hide),
                         yes=Leaf("drag_out"), no=Leaf("search")),
            no=Question("Did I hear something?", lambda c: c.heard is not None,
                        yes=Leaf("investigate"), no=Leaf("patrol"))))


def walk_tree(node, agent) -> Tuple[str, List[Tuple[str, bool]]]:
    """Follow the tree to a leaf. Returns the behaviour and the path taken."""
    trail = []
    while isinstance(node, Question):
        answer = bool(node.test(agent))
        trail.append((node.text, answer))
        node = node.yes if answer else node.no
    return node.behaviour, trail


# -------------------------------------------------------------------- agent --

class Caretaker:
    START = (7.0, 27.5)                       # conservatory, beside the memorial

    def __init__(self, mansion: Mansion, seed: int, grace: float = 20.0):
        self.mansion = mansion
        self.rng = np.random.default_rng([seed, 77])
        self.brain = build_brain()
        self.wake_time = float(grace)
        self.x, self.y = self.START
        self.t = 0.0
        self.memory = 6.0
        self.suspicion = 0.0                  # 0 = calm, 1 = certain
        self.sees_player = False
        self.last_seen: Optional[Tuple[float, float]] = None
        self.last_seen_t = -99.0
        self.saw_hide = ""                    # object he saw the player climb into
        self.heard: Optional[Tuple[float, float]] = None
        self.behaviour = "sleep"
        self.target: Optional[Tuple[int, int]] = None
        self.target_reason = ""
        self.search_points: List[Tuple[int, int]] = []
        self.checking = ""                    # hiding place he decided to open
        self.wait_until = 0.0
        self.room_seen: Dict[str, float] = {r: -60.0 for r in mansion.data.rooms}
        self.sightings = 0
        self.stats: List[dict] = []           # A* against BFS, for the report tab

    # ------------------------------------------------------------- 1. sense
    def _sense(self, p: Percepts, cfg: dict, facts) -> None:
        dt = min(0.6, max(0.0, p.t - self.t))      # a slow computer must not make him smarter
        self.t, self.x, self.y = p.t, p.cx, p.cy
        self.memory = cfg["memory"]
        room = self.mansion.room_at(p.cx, p.cy)
        if room:
            self.room_seen[room] = p.t

        # sight
        distance = math.hypot(p.px - p.cx, p.py - p.cy)
        reach = cfg["vision"] * (1.0 if p.light_on else 0.6)
        angle = abs((math.atan2(p.py - p.cy, p.px - p.cx) - p.facing + math.pi) % (2 * math.pi) - math.pi)
        in_view = distance < reach and (angle < VIEW_ANGLE / 2 or distance < 1.6)
        visible = in_view and line_of_sight(self.mansion.see_through(facts), p.cx, p.cy, p.px, p.py)
        was_seeing = self.sees_player
        if p.hidden_in:
            # climbing into a cupboard only helps when he is not looking
            if visible and was_seeing and self.suspicion >= 1.0:
                self.saw_hide = p.hidden_in
                self.last_seen_t = p.t
            visible = False
        else:
            self.saw_hide = ""
        self.sees_player = visible
        if visible:
            gain = 9.0 if distance < 2.5 else 0.7 + 2.2 * (1 - distance / reach)
            before = self.suspicion
            self.suspicion = min(1.0, self.suspicion + gain * max(dt, 0.1))
            if before < 1.0 <= self.suspicion:
                self.sightings += 1
            self.last_seen = (p.px, p.py)
            if self.suspicion >= 1.0:
                self.last_seen_t = p.t
        elif p.t - self.last_seen_t > self.memory:
            self.suspicion = max(0.0, self.suspicion - 0.25 * dt)

        # hearing: BFS from his position gives the real distance around the walls
        if p.noises:
            dist = flood_distance(self.mansion.walkable(facts), self._tile(p.cx, p.cy, facts))
            best = 0.0
            for nx, ny, radius in p.noises:
                tx, ty = self._tile(nx, ny, facts)
                loudness = radius * cfg["hearing"] - dist[ty, tx]
                if loudness > best:
                    best, self.heard = loudness, (nx, ny)
                    self.wait_until = 0.0

    def _tile(self, x: float, y: float, facts) -> Tuple[int, int]:
        return self.mansion.nearest_free(x, y, facts)

    # -------------------------------------------------------------- 3. plan
    def _choose_target(self, p: Percepts, cfg: dict, facts, next_room: Optional[str]) -> List[Tuple[int, int]]:
        here = self._tile(p.cx, p.cy, facts)
        mode = self.behaviour
        if mode in ("chase", "inspect"):
            self.target_reason = "going to the intruder"
            return [self._tile(*self.last_seen, facts)]
        if mode == "drag_out":
            self.target_reason = "I saw where you went"
            return self.mansion.access_tiles(self.saw_hide, facts)
        if mode == "investigate":
            goal = self._tile(*self.heard, facts)
            self.target_reason = "following a sound"
            if math.hypot(goal[0] - here[0], goal[1] - here[1]) <= 1.5:
                self.heard = None                       # nothing here: look around, then patrol
                self.wait_until = p.t + 1.6
            return [goal]
        if mode == "search":
            self.target_reason = "looking around the place I lost you"
            if not self.search_points:
                self.search_points = self._plan_search(cfg, facts)
            goal = self.search_points[0]
            if math.hypot(goal[0] - here[0], goal[1] - here[1]) <= 1.2:
                self.search_points.pop(0)
                self.wait_until = p.t + 0.5
            return [goal]
        # patrol
        arrived = self.target and math.hypot(self.target[0] - here[0], self.target[1] - here[1]) <= 1.2
        if self.target is None or arrived:
            if arrived:
                self.wait_until = p.t + 1.2
            self.target = self._next_patrol_tile(p, cfg, facts, next_room)
        return [self.target]

    def _plan_search(self, cfg: dict, facts) -> List[Tuple[int, int]]:
        """Last seen position first, then two places in the same room.
        On higher levels he may also open a hiding place."""
        points = [self._tile(*self.last_seen, facts)]
        room = self.mansion.room_at(*self.last_seen) or self.mansion.room_at(self.x, self.y) or "foyer"
        self.checking = ""
        if self.rng.random() < cfg["check_hiding"]:
            places = [o.object_id for o in self.mansion.data.objects.values() if o.hide and o.room == room]
            if places:
                self.checking = places[int(self.rng.integers(len(places)))]
                points += self.mansion.access_tiles(self.checking, facts)[:1]
        tiles = self.mansion.free_tiles(room)
        return points + [tiles[int(i)] for i in self.rng.integers(0, len(tiles), 2)]

    def _next_patrol_tile(self, p: Percepts, cfg: dict, facts, next_room: Optional[str]):
        """Prefer rooms he has not checked for a while. On higher levels he
        sometimes guesses where the player must go next, using the same A*
        planner that gives the player hints."""
        rooms = [r for r in self.mansion.data.rooms if r != "cellar" or "flag:cellar_open" in facts]
        here = self.mansion.room_at(p.cx, p.cy)
        if next_room in rooms and next_room != here and self.rng.random() < cfg["anticipate"]:
            room = next_room
            self.target_reason = f"guessing you need the {self.mansion.data.rooms[room].name}"
        else:
            options = [r for r in rooms if r != here]
            age = np.array([p.t - self.room_seen[r] + 5 for r in options], dtype=float)
            room = options[int(self.rng.choice(len(options), p=age / age.sum()))]
            self.target_reason = f"checking the {self.mansion.data.rooms[room].name}"
        tiles = self.mansion.free_tiles(room)
        return tiles[int(self.rng.integers(len(tiles)))]

    # ---------------------------------------------------------------- think
    def think(self, p: Percepts, cfg: dict, facts, next_room: Optional[str] = None) -> dict:
        """One full sense -> decide -> plan cycle. Returns the order for his body."""
        facts = frozenset(facts)
        if p.t < self.wake_time:
            self.t, self.x, self.y = p.t, p.cx, p.cy
            self.behaviour = "sleep"
            return self._order([], 0.0, [], None, None, 0.0)
        self._sense(p, cfg, facts)
        previous = self.behaviour
        self.behaviour, trail = walk_tree(self.brain, self)
        if self.behaviour != previous:
            self.search_points = []
            if self.behaviour in ("chase", "inspect", "drag_out"):
                self.heard, self.wait_until = None, 0.0
            if self.behaviour == "patrol":
                self.target = None

        started = time.perf_counter()
        goals = self._choose_target(p, cfg, facts, next_room)
        grid, here = self.mansion.walkable(facts), self._tile(p.cx, p.cy, facts)
        astar = grid_astar(grid, here, goals)
        millis = (time.perf_counter() - started) * 1000
        bfs = grid_bfs(grid, here, goals)
        self.stats.append({"t": round(p.t, 1), "behaviour": self.behaviour, "length": len(astar.path),
                           "astar": len(astar.expanded), "bfs": len(bfs.expanded), "ms": round(millis, 2)})
        self.stats = self.stats[-400:]

        fast = self.behaviour in ("chase", "drag_out")
        medium = self.behaviour in ("search", "investigate")
        speed = cfg["chase_speed"] if fast else cfg["patrol_speed"] * (1.35 if medium else 1.0)
        if p.t < self.wait_until:
            speed = 0.0
        return self._order(astar.path, speed, trail, astar, bfs, millis)

    def _order(self, path, speed, trail, astar, bfs, millis) -> dict:
        return {"behaviour": self.behaviour, "path": [list(t) for t in path], "speed": round(speed, 2),
                "suspicion": round(self.suspicion, 2), "reason": self.target_reason,
                "trail": [[q, a] for q, a in trail],
                "explored": [list(t) for t in astar.expanded] if astar else [],
                "astar": len(astar.expanded) if astar else 0,
                "bfs": len(bfs.expanded) if bfs else 0, "ms": round(millis, 2)}

    def can_catch(self, p: Percepts) -> bool:
        """He wins when he reaches the player, or opens the hiding place he saw."""
        if p.hidden_in:
            opened = (self.behaviour == "drag_out"
                      or (self.behaviour == "search" and self.checking == p.hidden_in))
            return opened and self.mansion.data.objects[p.hidden_in].distance(p.cx, p.cy) < 1.3
        return self.behaviour != "sleep" and math.hypot(p.px - p.cx, p.py - p.cy) < CATCH_RANGE

    def send_away(self, player_room: str, t: float) -> None:
        """After a catch he walks back to the far side of the house and calms down."""
        far = "conservatory" if player_room in ("music", "kitchen", "cellar", "library") else "music"
        tiles = self.mansion.free_tiles(far)
        spot = tiles[int(self.rng.integers(len(tiles)))]
        self.x, self.y = spot[0] + 0.5, spot[1] + 0.5
        self.suspicion, self.sees_player, self.saw_hide = 0.0, False, ""
        self.last_seen_t, self.heard, self.target, self.search_points = -99.0, None, None, []
        self.behaviour, self.wait_until = "patrol", t + 6.0

    # ------------------------------------------------------ save / load ----
    def to_dict(self) -> dict:
        return {"x": self.x, "y": self.y, "t": self.t, "suspicion": self.suspicion,
                "last_seen": self.last_seen, "last_seen_t": self.last_seen_t,
                "wake_time": self.wake_time, "sightings": self.sightings, "stats": self.stats[-100:]}

    def restore(self, d: dict) -> None:
        self.x, self.y, self.t = float(d["x"]), float(d["y"]), float(d["t"])
        self.suspicion = float(d["suspicion"])
        self.last_seen = tuple(d["last_seen"]) if d["last_seen"] else None
        self.last_seen_t = float(d["last_seen_t"])
        self.wake_time = float(d["wake_time"])
        self.sightings = int(d["sightings"])
        self.stats = list(d["stats"])
