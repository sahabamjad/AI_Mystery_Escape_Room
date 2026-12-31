"""The bridge between the running game (browser) and the Python engine.

The browser draws 60 pictures per second and moves the bodies. It sends
*events* (a list of small dictionaries) and receives one *view* (everything it
has to show). Streamlit may merge or repeat messages, so every event has a
number: the bridge handles each number once and in order.
"""
from __future__ import annotations

from typing import List

from .caretaker import Percepts
from .engine import GameEngine


class GameBridge:
    def __init__(self, engine: GameEngine, game_id: int):
        self.engine = engine
        self.game_id = game_id
        self.client = ""
        self.last_event = 0
        self.requests: List[dict] = []          # new game / save / load, handled by app.py

    # ------------------------------------------------------------- incoming
    def receive(self, message) -> int:
        """Handle all new events. Returns how many were processed."""
        if not isinstance(message, dict) or message.get("game") != self.game_id:
            return 0
        if message.get("client") != self.client:       # page was reloaded
            self.client, self.last_event = message.get("client"), 0
        done = 0
        for event in sorted(message.get("events", []), key=lambda e: e["id"]):
            if event["id"] <= self.last_event:
                continue
            self.last_event = event["id"]
            self._handle(event)
            done += 1
        return done

    def _handle(self, e: dict) -> None:
        engine, kind = self.engine, e.get("type")
        if kind in ("new", "save", "load"):
            self.requests.append(e)
            return
        if "t" in e:
            engine.player.elapsed = max(engine.player.elapsed, float(e["t"]))
        if "px" in e and kind != "tick" and not engine.ending and e.get("warp", engine.warp_id) == engine.warp_id:
            engine.move_to(e["px"], e["py"])
        if kind == "tick":
            if e.get("warp", engine.warp_id) != engine.warp_id:
                return                                  # report from before the last catch
            hidden = e.get("hidden") or ""
            engine.tick(Percepts(
                t=float(e["t"]), cx=float(e["cx"]), cy=float(e["cy"]), facing=float(e["cf"]),
                px=float(e["px"]), py=float(e["py"]), light_on=bool(e.get("light", True)),
                hidden_in=hidden if hidden in engine.data.objects else "",
                noises=[(float(x), float(y), float(r)) for x, y, r in e.get("noises", [])]))
        elif kind == "act":
            if str(e["action"]).startswith("answer:"):
                engine.answer_riddle(e["action"].split(":", 1)[1])
            else:
                engine.perform(e["action"])
        elif kind == "puzzle":
            engine.submit_puzzle(e.get("value"))
        elif kind == "leave":
            engine.close_puzzle()
        elif kind == "hint":
            engine.get_hint()
        elif kind == "throw":
            engine.throw_bottle()
        elif kind == "pickup":
            engine.pick_up_bottle(int(e["index"]))

    # ------------------------------------------------------------- outgoing
    def static_view(self) -> dict:
        """The map. It never changes during a game."""
        data, mansion = self.engine.data, self.engine.mansion
        return {
            "width": mansion.width, "height": mansion.height,
            "tiles": ["".join(str(int(v)) for v in row) for row in mansion.tiles],
            "rooms": [{"id": r.room_id, "name": r.name, "x": r.x, "y": r.y, "w": r.w, "h": r.h,
                       "floor": r.floor, "dark": r.dark} for r in data.rooms.values()],
            "objects": [{"id": o.object_id, "name": o.name, "room": o.room, "sprite": o.sprite,
                         "x": o.x, "y": o.y, "w": o.w, "h": o.h, "solid": o.solid, "hide": o.hide,
                         "story": o.story} for o in data.objects.values()],
        }

    def view(self) -> dict:
        """Everything the browser has to know right now."""
        g, p = self.engine, self.engine.player
        world, items = g.world, g.data.items
        ending = None
        if g.ending:
            info = g.data.endings[g.ending]
            ending = {"id": g.ending, "title": info["title"], "text": info["text"], "win": info["kind"] == "win",
                      "score": g.score, "time": round(p.elapsed), "hints": p.hints_used,
                      "wrong": p.wrong_attempts, "caught": p.times_caught, "seen": g.caretaker.sightings,
                      "rooms": len(p.visited), "all_rooms": len(g.data.rooms)}
        riddle = g.puzzles.get("riddle_painting")
        clues = [{"name": items[f].name, "text": world.clue_text(f), "icon": items[f].icon} for f in p.notebook]
        if riddle:
            clues.append({"name": "Riddle on the frame", "text": riddle.prompt(), "icon": "page"})
        cfg = g.level_config
        return {
            "game": self.game_id, "ack": self.last_event, "client": self.client,
            "seed": world.seed, "level": g.difficulty.level, "level_name": g.difficulty.name,
            "elapsed": p.elapsed, "penalty": p.penalty, "limit": g.time_limit,
            "strikes": p.alarms, "strike_limit": g.alarm_limit,
            "player": {"x": p.x, "y": p.y}, "caretaker": {"x": g.caretaker.x, "y": g.caretaker.y},
            "warp": g.warp_id, "visited": sorted(p.visited), "flags": sorted(f for f in p.facts if f.startswith("flag:")),
            "has_lantern": p.has("item:lantern"), "bottles": p.bottles,
            "bottle_spots": [[i, x, y] for i, (x, y) in enumerate(world.bottles) if i not in g.bottles_taken],
            "doors": [{k: d[k] for k in "xywh"} | {"open": d["requires"] <= p.facts,
                      "secret": "flag:passage" in d["requires"]} for d in g.data.doors],
            "choices": g.choices(), "puzzle": self._puzzle_view(),
            "inventory": [{"name": items[f].name, "text": items[f].description, "icon": items[f].icon}
                          for f in p.inventory],
            "clues": clues, "objectives": g.objectives(), "log": g.log[-30:],
            "hint": {"id": g.hint_id, "path": g.hint_path}, "orders": g.orders,
            "vision": cfg["vision"], "hearing": cfg["hearing"],
            "clock_hour": world.code_digits[0], "flames": world.code_digits[2], "ending": ending,
        }

    def _puzzle_view(self):
        """Only what the player may see. The answer never leaves Python
        (except the melody, which has to be played out loud)."""
        z = self.engine.active_puzzle
        if z is None:
            return None
        view = {"kind": z.kind, "title": z.title, "intro": z.intro, "wrong": z.wrong}
        if z.kind == "number":
            view["terms"] = z.terms
        elif z.kind == "fuse":
            view["values"], view["target"] = z.values, z.target
        elif z.kind == "melody":
            view["notes"] = z.notes
        return view
