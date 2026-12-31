"""GameEngine: the rules of one night in the mansion.

The engine owns the Player, the World, the puzzles, the caretaker and the
adaptive difficulty. The web page never decides anything by itself, it calls:

    tick(percepts)            the clock moved on: caretaker thinks, limits are checked
    perform(action_id)        the player used an object
    answer_riddle(object_id)  the player offers an object as the riddle's answer
    submit_puzzle(value)      the player tries to solve the open puzzle
    get_hint()                A* plan (what to do) + A* path (how to walk there)
    to_dict() / from_dict()   save and load
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional

import numpy as np

from . import rules
from .caretaker import Caretaker, Percepts
from .difficulty import AdaptiveDifficulty
from .mansion import Mansion
from .models import Action, Player
from .navigation import grid_astar
from .puzzles import Puzzle, create_puzzle, puzzle_from_dict
from .search import astar, bfs
from .world import World

ALARM_ENDING = "caught"
TIME_ENDING = "out_of_time"
REACH = 2.2                       # how far away (tiles) an object can be used
WRONG_ANSWER_NOISE = 14


@dataclass
class Result:
    ok: bool
    message: str
    kind: str = "info"            # info | success | warning | danger


class GameEngine:
    def __init__(self, world: World, level: int = 2):
        self.world = world
        self.data = world.data
        self.mansion = Mansion(self.data)
        self.start_level = int(level)
        self.difficulty = AdaptiveDifficulty(level)
        self.player = Player()
        self.puzzles: Dict[str, Puzzle] = {}
        self.active_action: Optional[str] = None
        self.ending: Optional[str] = None
        self.score = 0
        self.log: List[dict] = []
        self.history: List[dict] = []
        self.hint_stage, self.hint_key = 0, None
        self.hint_path: List[list] = []
        self.hint_id = 0
        self.hints_at_last_puzzle = self.caught_at_last_puzzle = 0
        self.pending_noises: List[tuple] = []
        self.warp_id = 0
        self.bottles_taken: List[int] = []
        self.orders: dict = {}
        self._plan_cache = (None, None)

        settings = self.data.difficulty(self.start_level)
        self.time_limit = settings["time_limit"]
        self.alarm_limit = settings["alarm_limit"]
        world.set_riddle(world.riddles[str(self.start_level)])
        self.par_steps = bfs(world, world.start_state, goals=["end:front_door"]).steps
        self.caretaker = Caretaker(self.mansion, world.seed, self.data.puzzle_config["grace_seconds"])
        self._say("info", "You wake on cold marble. The main door is bolted, a storm is breaking outside, "
                          "and somebody in this house is awake.", "thunder")

    # ------------------------------------------------------------------ info
    @property
    def room(self):
        return self.data.rooms[self.player.room]

    @property
    def level_config(self) -> dict:
        return self.data.difficulty(self.difficulty.level)

    @property
    def time_left(self) -> float:
        return max(0.0, self.time_limit - self.player.elapsed - self.player.penalty)

    def _say(self, kind: str, text: str, fx: str = "") -> None:
        self.log.append({"id": len(self.log) + 1, "t": round(self.player.elapsed, 1),
                         "kind": kind, "text": text, "fx": fx})

    # ------------------------------------------------------------- movement
    def move_to(self, x: float, y: float) -> None:
        """The player walked. Walking through a door is a branch of the story."""
        p = self.player
        p.x, p.y = float(x), float(y)
        room = self.mansion.room_at(p.x, p.y)
        if not room or room == p.room:
            return
        step = next((a for a in self.world.actions_by_room[p.room]
                     if a.type == "move" and a.dest == room), None)
        options, before = self.enabled_count(), p.room
        p.room = room
        text = f"You enter the {self.data.rooms[room].name}."
        if step:
            p.actions_done += 1
            self._record(before, step, options, text)
        if room not in p.visited:
            p.visited.add(room)
            self._say("info", self.data.rooms[room].description, "room")

    # ----------------------------------------------------------------- time
    def tick(self, percepts: Percepts) -> dict:
        """Called about twice per second with a report from the running game."""
        if self.ending:
            return self.orders
        p = self.player
        p.elapsed = max(p.elapsed, float(percepts.t))
        percepts.t = p.elapsed
        self.move_to(percepts.px, percepts.py)
        percepts.noises = list(percepts.noises) + self.pending_noises
        self.pending_noises = []
        self.orders = self.caretaker.think(percepts, self.level_config, p.facts, self._next_room())
        if self.caretaker.can_catch(percepts):
            self._caught()
        self._check_failure()
        return self.orders

    def _next_room(self) -> Optional[str]:
        """Room of the next useful action (the caretaker's guess on higher levels)."""
        if self.level_config["anticipate"] <= 0:
            return None
        plan = self._plan()
        target = next((a for a in plan.path if a.type != "move"), None)
        return target.room if target else None

    def _plan(self):
        """A* over the story from the current state, remembered until the state changes."""
        key = self.player.search_state()
        if self._plan_cache[0] != key:
            self._plan_cache = (key, astar(self.world, key))
        return self._plan_cache[1]

    def _caught(self) -> None:
        p = self.player
        p.alarms += 1
        p.times_caught += 1
        p.penalty += self.data.puzzle_config["caught_cost_seconds"]
        self.active_action = None
        self.caretaker.send_away(p.room, p.elapsed)
        self.orders = {**self.orders, "behaviour": "patrol", "path": [], "speed": 0, "suspicion": 0}
        caught_in, p.room, p.x, p.y = p.room, "foyer", 22.0, 24.5
        self.warp_id += 1
        self._say("danger", f"'Nobody leaves.' A cold hand closes on your shoulder and you wake in the foyer. "
                            f"Strike {p.alarms} of {self.alarm_limit}.", "caught")
        self._record(caught_in, Action("caught", caught_in, "Caught by the caretaker", "caught"),
                     0, "Dragged back to the foyer.")

    # -------------------------------------------------------------- choices
    def choices(self) -> Dict[str, List[dict]]:
        """All choices of every object in the house, open or locked, by the rules."""
        facts, found = self.player.facts, {}
        for action in self.world.all_actions.values():
            if action.type in ("move", "answer") or action.forbids & facts:
                continue
            if action.gives and action.gives <= facts:
                continue                                   # already done
            missing = rules.missing_requirements(action, facts)
            reason = ""
            if missing:
                reason = action.locked_text or "It will not open."
            found.setdefault(action.object_id, []).append(
                {"id": action.action_id, "label": action.label, "type": action.type,
                 "hold": action.hold, "open": not missing, "reason": reason, "noise": action.noise})
        if "flag:riddle_read" in facts and "item:brass_key" not in facts:
            for obj in self.data.objects.values():
                if obj.riddle_target:
                    found.setdefault(obj.object_id, []).append(
                        {"id": f"answer:{obj.object_id}", "label": f"This is the answer: {obj.name}",
                         "type": "answer", "hold": 0.6, "open": True, "reason": "", "noise": 0})
        return found

    def enabled_count(self) -> int:
        """How many choices the current room offers right now."""
        return sum(rules.is_available(a, self.player.facts)
                   for a in self.world.actions_by_room.get(self.player.room, []))

    # --------------------------------------------------------------- acting
    def _near(self, object_id: str) -> bool:
        obj = self.data.objects[object_id]
        return obj.room == self.player.room and obj.distance(self.player.x, self.player.y) <= REACH

    def perform(self, action_id: str) -> Result:
        if self.ending:
            return Result(False, "The night is over.", "warning")
        action = self.world.all_actions.get(action_id)
        if action is None or action.type in ("move", "answer"):
            return Result(False, "That choice does not exist.", "danger")
        if not self._near(action.object_id):
            return Result(False, "You are too far away for that.", "warning")
        if not rules.is_available(action, self.player.facts):
            missing = rules.missing_requirements(action, self.player.facts)
            text = (action.locked_text or "It will not open.") if missing else "There is nothing more to do here."
            self._say("warning", text, "locked")
            return Result(False, text, "warning")
        if action.type == "puzzle":
            self._open_puzzle(action)
            return Result(True, action.text)
        return self._execute(action)

    def _execute(self, action: Action) -> Result:
        p = self.player
        options, kind, text, fx = self.enabled_count(), "info", action.text, action.type
        p.facts |= action.gives
        p.actions_done += 1
        p.penalty += action.time_penalty
        p.alarms += action.alarm
        if action.noise:
            self.pending_noises.append((p.x, p.y, action.noise))

        if action.type == "search":
            loot = self.world.loot.get(action.spot_id)
            if loot:
                item = self.data.items[loot]
                text = item.found_text if loot.startswith("item:") else self.world.clue_text(loot)
                kind, fx = "success", "found"
            else:
                text, fx = self.data.spots[action.spot_id].empty_text, "empty"
        elif action.type == "look":
            kind, text, fx = "success", self.world.clue_text(next(iter(action.gives))), "found"
        elif action.type == "riddle":
            riddle = self._make_puzzle(action.puzzle_id)
            kind, text, fx = "success", f"{action.text} '{riddle.prompt()}'", "found"
        elif action.type in ("risky", "trap"):
            kind = "danger" if action.alarm else "warning"
            fx = action.action_id
        elif action.type in ("open", "ending"):
            kind, fx = "success", action.action_id
        if action.alarm:
            text += f" Strike {p.alarms} of {self.alarm_limit}."
        self._say(kind, text, fx)
        self._record(p.room, action, options, text)
        if action.type == "ending":
            self._finish(action.ending_id)
        else:
            self._check_failure()
        return Result(True, text, kind)

    def _record(self, room: str, action: Action, options: int, text: str) -> None:
        p = self.player
        self.history.append({
            "step": len(self.history) + 1, "time": round(p.elapsed, 1), "room": room,
            "action_id": action.action_id, "action": action.label, "type": action.type,
            "options": options, "alarms": p.alarms, "hints_used": p.hints_used,
            "wrong_attempts": p.wrong_attempts, "level": self.difficulty.level, "result": text})

    # -------------------------------------------------------------- bottles
    def pick_up_bottle(self, index: int) -> bool:
        p = self.player
        if not 0 <= index < len(self.world.bottles) or index in self.bottles_taken:
            return False
        if p.bottles >= self.data.puzzle_config["bottle_capacity"]:
            return False
        bx, by = self.world.bottles[index]
        if abs(bx + .5 - p.x) + abs(by + .5 - p.y) > 2.5:
            return False
        self.bottles_taken.append(index)
        p.bottles += 1
        return True

    def throw_bottle(self) -> bool:
        if self.player.bottles <= 0:
            return False
        self.player.bottles -= 1
        return True

    # --------------------------------------------------------------- puzzles
    def _make_puzzle(self, puzzle_id: str) -> Puzzle:
        """Puzzles are created when first opened, so they use the current level."""
        if puzzle_id not in self.puzzles:
            level = self.difficulty.level
            if puzzle_id == "riddle_painting":
                self.world.set_riddle(self.world.riddles[str(level)])
                self._plan_cache = (None, None)
            rng = np.random.default_rng([self.world.seed, 1000 + sorted(self.data.puzzle_config["puzzles"]).index(puzzle_id)])
            self.puzzles[puzzle_id] = create_puzzle(puzzle_id, self.data.puzzle_config, level, rng,
                                                    self.world.riddle, self.world.code_digits)
        return self.puzzles[puzzle_id]

    def _open_puzzle(self, action: Action) -> None:
        self._make_puzzle(action.puzzle_id)
        self.active_action = action.action_id

    @property
    def active_puzzle(self) -> Optional[Puzzle]:
        if not self.active_action:
            return None
        return self.puzzles.get(self.world.all_actions[self.active_action].puzzle_id)

    def close_puzzle(self) -> None:
        self.active_action = None

    def submit_puzzle(self, raw) -> Result:
        if self.ending:
            return Result(False, "The night is over.", "warning")
        puzzle = self.active_puzzle
        if puzzle is None:
            return Result(False, "No puzzle is open right now.", "warning")
        ok, cleaned = puzzle.validate(raw)
        if not ok:                                         # bad format: no penalty
            return Result(False, cleaned, "warning")
        return self._judge(puzzle, self.world.all_actions[self.active_action], cleaned)

    def answer_riddle(self, object_id: str) -> Result:
        """The player stands at an object and says: this is the answer."""
        facts = self.player.facts
        obj = self.data.objects.get(object_id)
        if self.ending or obj is None or not obj.riddle_target or not self._near(object_id):
            return Result(False, "You cannot do that here.", "warning")
        if "flag:riddle_read" not in facts or "item:brass_key" in facts:
            return Result(False, "There is no riddle to answer.", "warning")
        return self._judge(self.puzzles["riddle_painting"], self.world.all_actions["answer_riddle"], object_id)

    def _judge(self, puzzle: Puzzle, action: Action, answer: str) -> Result:
        p, options = self.player, self.enabled_count()
        p.actions_done += 1
        if puzzle.check(answer):
            p.facts |= action.gives
            self.active_action = None
            text = action.success_text or self.data.items["item:brass_key"].found_text
            self._say("success", text, "power" if puzzle.kind == "fuse" else "solved")
            if action.noise:
                self.pending_noises.append((p.x, p.y, action.noise))
            change = self.difficulty.record_puzzle(
                puzzle.puzzle_id, puzzle.wrong, p.hints_used - self.hints_at_last_puzzle,
                p.times_caught - self.caught_at_last_puzzle)
            self.hints_at_last_puzzle, self.caught_at_last_puzzle = p.hints_used, p.times_caught
            if change:
                self._say("info", change, "level")
            self._record(p.room, action, options, text)
            return Result(True, text, "success")

        puzzle.wrong += 1
        p.wrong_attempts += 1
        cfg = self.level_config
        self.pending_noises.append((p.x, p.y, WRONG_ANSWER_NOISE))
        if puzzle.kind == "riddle":
            text = f"Nothing happens. The {self.data.objects[answer].name} is not the answer."
        elif puzzle.kind == "number":
            text = "The dial snaps back with a loud crack."
        else:
            text = puzzle.feedback(answer, cfg["code_feedback"])
        every = cfg["alarm_every_wrong_codes"]
        if puzzle.kind == "code" and every and puzzle.wrong % every == 0:
            p.alarms += 1
            text += f" A bell rings inside the safe! Strike {p.alarms} of {self.alarm_limit}."
        if puzzle.wrong >= cfg["free_puzzle_hint_after"] and puzzle.free_hint():
            text += f" (Help: {puzzle.free_hint()})"
        self._say("danger", text, "wrong")
        self._record(p.room, action, options, text)
        self._check_failure()
        return Result(False, text, "danger")

    # ----------------------------------------------------------------- hints
    def get_hint(self) -> Result:
        """First press: which room. Second press: the exact step and a trail on the floor."""
        if self.ending:
            return Result(False, "The night is over.", "warning")
        p, puzzle = self.player, self.active_puzzle
        cost = self.data.puzzle_config["hint_cost_seconds"]
        p.hints_used += 1
        p.penalty += cost
        if puzzle is not None:
            text = self._code_hint() if puzzle.kind == "code" else puzzle.free_hint()
        else:
            key = p.search_state()
            if key != self.hint_key:
                self.hint_key, self.hint_stage = key, 0
            self.hint_stage += 1
            plan = self._plan()
            target = next((a for a in plan.path if a.type != "move"), None)
            if target is None:
                text = "No way out was found from here."
            else:
                where = "this room" if target.room == p.room else f"the {self.data.rooms[target.room].name}"
                if self.hint_stage == 1:
                    text = f"Something useful waits in {where}."
                else:
                    text = f"Go to the {self.data.objects[target.object_id].name} in {where}: {target.label}."
                    if target.type == "answer":
                        text = f"The riddle: {self.puzzles['riddle_painting'].free_hint()}"
                self._make_trail(target)
        self._say("hint", f"{text} (-{cost} s)", "hint")
        self._check_failure()
        return Result(True, text)

    def _make_trail(self, target: Action) -> None:
        """A* on the tile map: glowing footprints from the player to the object."""
        grid = self.mansion.walkable(self.player.facts)
        start = self.mansion.nearest_free(self.player.x, self.player.y, self.player.facts)
        goals = self.mansion.access_tiles(target.object_id, self.player.facts)
        if self.hint_stage == 1:                            # only as far as the right room
            room = self.data.rooms[target.room]
            goals = [t for t in self.mansion.free_tiles(room.room_id)]
        self.hint_path = [list(t) for t in grid_astar(grid, start, goals).path]
        self.hint_id += 1

    def _code_hint(self) -> str:
        need = {"first": ("clue:digit_1", "clue:clock_hour"), "second": ("clue:digit_2",),
                "third": ("clue:digit_3", "clue:flames")}
        missing = [wheel for wheel, facts in need.items() if not set(facts) <= self.player.facts]
        if not missing:
            return "You have everything. Read your notebook again: clock, note, candles."
        return f"You do not know the {' and '.join(missing)} wheel yet. Keep searching the house."

    # ----------------------------------------------------------- objectives
    def objectives(self) -> List[str]:
        """Rule-based to-do list, only from things the player already knows."""
        f, todo = self.player.facts, []
        if "item:main_key" in f:
            todo.append("Unlock the main door in the Foyer")
        elif "flag:power" not in f:
            todo.append("The house has no power. Find the fuse box" if "study" in self.player.visited
                        else "Find the key to the main door")
        else:
            left = 3 - sum(c in f for c in ("clue:digit_1", "clue:digit_2", "clue:digit_3"))
            todo.append(f"Find {left} more clue{'s' if left != 1 else ''} for the safe" if left
                        else "Work out the code and open the safe in the Study")
        if "flag:riddle_read" in f and "item:brass_key" not in f:
            todo.append("Find the object the riddle describes")
        if "item:brass_key" in f and "searched:writing_desk" not in f:
            todo.append("Open the locked desk in the Study")
        if "item:cellar_key" in f and "flag:cellar_open" not in f:
            todo.append("Unlock the cellar door in the Kitchen")
        if "flag:cellar_open" in f and "item:lantern" not in f:
            todo.append("Find a lantern before searching the cellar")
        if "clue:tunnel" in f:
            todo.append("The cellar has a tunnel" if "item:crowbar" in f else "Find a crowbar for the cellar bricks")
        if "item:diary" in f or "item:locket" in f:
            todo.append("Elsie's memorial is in the Conservatory" if {"item:diary", "item:locket"} <= f
                        else ("The diary mentions Elsie's locket" if "item:diary" in f
                              else "Whose locket is this? The piano may know"))
        return todo[:3]

    # ------------------------------------------------------------ game over
    def _check_failure(self) -> None:
        if self.ending:
            return
        if self.player.alarms >= self.alarm_limit:
            self._finish(ALARM_ENDING)
        elif self.time_left <= 0:
            self._finish(TIME_ENDING)

    def _finish(self, ending_id: str) -> None:
        self.ending, self.active_action = ending_id, None
        info, p = self.data.endings[ending_id], self.player
        if info["kind"] == "win":
            self.score = max(0, int(info["base_score"]) + min(60, int(self.time_left // 8))
                             - 5 * p.hints_used - 3 * p.wrong_attempts - 10 * p.alarms)
        self._say("success" if info["kind"] == "win" else "danger", f"{info['title']}. {info['text']}", "end")

    # ------------------------------------------------------ save / load -----
    def to_dict(self) -> dict:
        p = self.player
        return {
            "version": 2, "world": self.world.snapshot(), "start_level": self.start_level,
            "difficulty": self.difficulty.to_dict(),
            "player": {**{k: getattr(p, k) for k in
                          ("room", "x", "y", "alarms", "times_caught", "actions_done", "elapsed",
                           "penalty", "hints_used", "wrong_attempts", "bottles")},
                       "facts": sorted(p.facts), "visited": sorted(p.visited)},
            "puzzles": {k: v.to_dict() for k, v in self.puzzles.items()},
            "caretaker": self.caretaker.to_dict(), "bottles_taken": self.bottles_taken,
            "ending": self.ending, "score": self.score, "log": self.log, "history": self.history,
            "hints_at_last_puzzle": self.hints_at_last_puzzle,
            "caught_at_last_puzzle": self.caught_at_last_puzzle,
        }

    @classmethod
    def from_dict(cls, data, d: dict) -> "GameEngine":
        world = World.from_snapshot(data, d["world"])
        riddle_id = world.riddle_id
        engine = cls(world, d["start_level"])
        world.set_riddle(riddle_id)
        engine.difficulty = AdaptiveDifficulty.from_dict(d["difficulty"])
        pl = dict(d["player"])
        pl["facts"], pl["visited"] = set(pl["facts"]), set(pl["visited"])
        engine.player = Player(**pl)
        if engine.player.room not in data.rooms:
            raise ValueError("unknown room")
        engine.puzzles = {k: puzzle_from_dict(v) for k, v in d["puzzles"].items()}
        engine.caretaker.restore(d["caretaker"])
        engine.bottles_taken = [int(i) for i in d["bottles_taken"]]
        engine.ending, engine.score = d.get("ending"), int(d.get("score", 0))
        engine.log, engine.history = list(d["log"]), list(d["history"])
        engine.hints_at_last_puzzle = int(d["hints_at_last_puzzle"])
        engine.caught_at_last_puzzle = int(d["caught_at_last_puzzle"])
        return engine
