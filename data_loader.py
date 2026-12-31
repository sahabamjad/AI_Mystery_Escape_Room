"""Loads and cleans the game data with Pandas.

The rooms, exits, objects, hiding places, items, actions, riddles and endings live in
``data/*.csv`` and ``data/*.json``.  This module

1. reads every file with Pandas,
2. cleans it (trims spaces, fills missing values, removes duplicates,
   converts types),
3. validates that every reference (room names, item names ...) is correct, and
4. converts the tables into the Python objects used by the game.

A short *cleaning report* is produced so the user can see what was done.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List

import pandas as pd

from .models import Action, Clue, HidingSpot, Item, Room, WorldObject

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
VALID_PREFIXES = ("item:", "clue:", "flag:", "searched:", "end:")
ACTION_TYPES = {"puzzle", "riddle", "look", "open", "risky", "trap", "ending"}


class DataValidationError(Exception):
    """Raised when a data file is missing, damaged or inconsistent."""


# --------------------------------------------------------------------------
# Small helpers
# --------------------------------------------------------------------------


def _split_facts(text) -> frozenset:
    """'item:a; clue:b' -> frozenset({'item:a', 'clue:b'})"""
    if text is None or (isinstance(text, float) and pd.isna(text)):
        return frozenset()
    return frozenset(p.strip().lower() for p in str(text).split(";") if p.strip())


def _read_csv(name: str) -> pd.DataFrame:
    path = DATA_DIR / name
    if not path.exists():
        raise DataValidationError(f"Missing data file: {path}")
    try:
        return pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8")
    except Exception as exc:  # pandas raises several different error types
        raise DataValidationError(f"Could not read {name}: {exc}") from exc


def _read_json(name: str):
    path = DATA_DIR / name
    if not path.exists():
        raise DataValidationError(f"Missing data file: {path}")
    try:
        with open(path, encoding="utf-8") as handle:
            return json.load(handle)
    except json.JSONDecodeError as exc:
        raise DataValidationError(f"{name} is not valid JSON: {exc}") from exc


def clean_frame(df: pd.DataFrame, id_col: str, table: str, report: List[dict]) -> pd.DataFrame:
    """Generic cleaning steps used for every table."""
    rows_before = len(df)
    df = df.copy()
    # 1) trim spaces in every text cell and replace missing values by ""
    for col in df.columns:
        df[col] = df[col].fillna("").astype(str).str.strip()
    # 2) identifiers are always lower case so "Foyer" and "foyer" match
    df[id_col] = df[id_col].str.lower()
    # 3) drop rows without an id and duplicated ids
    df = df[df[id_col] != ""]
    after_empty = len(df)
    df = df.drop_duplicates(subset=[id_col], keep="first").reset_index(drop=True)
    report.append({
        "table": table,
        "rows_read": rows_before,
        "empty_id_rows_removed": rows_before - after_empty,
        "duplicate_rows_removed": after_empty - len(df),
        "rows_kept": len(df),
    })
    return df


# --------------------------------------------------------------------------
# Container for all static data
# --------------------------------------------------------------------------


@dataclass
class GameData:
    rooms: Dict[str, Room]
    objects: Dict[str, WorldObject]
    items: Dict[str, object]            # fact id -> Item or Clue
    spots: Dict[str, HidingSpot]
    base_actions: Dict[str, Action]     # moves + special actions (not search)
    doors: List[dict]                   # door tiles with the rule that opens them
    riddles: pd.DataFrame
    endings: Dict[str, dict]
    puzzle_config: dict
    cleaning_report: List[dict] = field(default_factory=list)
    frames: Dict[str, pd.DataFrame] = field(default_factory=dict)

    # convenient access to the difficulty table
    def difficulty(self, level: int) -> dict:
        return self.puzzle_config["difficulty"][str(level)]


# --------------------------------------------------------------------------
# Main loader
# --------------------------------------------------------------------------


def _to_int(row, column: str, table: str) -> int:
    value = getattr(row, column)
    try:
        return int(value or 0)
    except ValueError as exc:
        raise DataValidationError(f"{table}: '{value}' in column {column} is not a whole number") from exc


def load_game_data() -> GameData:
    report: List[dict] = []
    tables = {name: clean_frame(_read_csv(f"{name}.csv"), id_col, f"{name}.csv", report)
              for name, id_col in (("rooms", "room_id"), ("exits", "exit_id"),
                                   ("objects", "object_id"), ("spots", "spot_id"),
                                   ("items", "fact_id"), ("actions", "action_id"))}
    riddles_df = clean_frame(pd.DataFrame(_read_json("riddles.json")).astype(str),
                             "riddle_id", "riddles.json", report)
    riddles_df["tier"] = riddles_df["tier"].astype(int)
    endings_df = clean_frame(pd.DataFrame(_read_json("endings.json")).astype(str),
                             "ending_id", "endings.json", report)
    endings_df["base_score"] = endings_df["base_score"].astype(int)
    puzzle_config = _read_json("puzzles.json")
    for needed in ("puzzles", "sequence_types", "difficulty"):
        if needed not in puzzle_config:
            raise DataValidationError(f"puzzles.json is missing the '{needed}' section")

    # ---- rooms
    rooms = {r.room_id: Room(r.room_id, r.name, *(_to_int(r, c, "rooms.csv") for c in "xywh"),
                             r.floor, r.dark.lower() == "true", r.description)
             for r in tables["rooms"].itertuples()}
    if "foyer" not in rooms:
        raise DataValidationError("rooms.csv must contain the start room 'foyer'")

    # ---- objects (furniture on the tile map)
    objects: Dict[str, WorldObject] = {}
    for r in tables["objects"].itertuples():
        if r.room not in rooms:
            raise DataValidationError(f"objects.csv: unknown room '{r.room}' for {r.object_id}")
        objects[r.object_id] = WorldObject(
            r.object_id, r.name, r.room, r.sprite,
            *(_to_int(r, c, "objects.csv") for c in "xywh"),
            r.solid.lower() == "true", r.hide.lower() == "true",
            r.riddle_target.lower() == "true", r.story)

    # ---- items and clues
    items: Dict[str, object] = {}
    for r in tables["items"].itertuples():
        if r.kind == "item":
            items[r.fact_id] = Item(r.fact_id, r.name, r.icon, r.description, r.found_text)
        elif r.kind == "clue":
            items[r.fact_id] = Clue(r.fact_id, r.name, r.icon, r.description, r.template)
        else:
            raise DataValidationError(f"items.csv: unknown kind '{r.kind}' for {r.fact_id}")

    # ---- hiding spots
    spots: Dict[str, HidingSpot] = {}
    for r in tables["spots"].itertuples():
        if r.room not in rooms:
            raise DataValidationError(f"spots.csv: unknown room '{r.room}' in spot {r.spot_id}")
        if r.object_id not in objects:
            raise DataValidationError(f"spots.csv: unknown object '{r.object_id}' in spot {r.spot_id}")
        spots[r.spot_id] = HidingSpot(r.spot_id, r.object_id, r.room, r.label,
                                      _split_facts(r.requires), r.locked_text, r.empty_text, r.holds.lower())
        if r.holds and r.holds.lower() not in items:
            raise DataValidationError(f"spots.csv: unknown item '{r.holds}' in {r.spot_id}")

    # ---- actions: movement (exits.csv) and special actions (actions.csv)
    base_actions: Dict[str, Action] = {}
    doors: List[dict] = []
    for r in tables["exits"].itertuples():
        for room in (r.from_room, r.to_room):
            if room not in rooms:
                raise DataValidationError(f"exits.csv: unknown room '{room}' in {r.exit_id}")
        requires = _split_facts(r.requires)
        base_actions[r.exit_id] = Action(
            action_id=r.exit_id, room=r.from_room, label=r.label, type="move",
            requires=requires, dest=r.to_room, locked_text=r.locked_text or "The way is blocked.")
        door = {c: _to_int(r, c, "exits.csv") for c in "xywh"}
        door["requires"] = requires
        if door not in doors:                       # both directions share one door
            doors.append(door)

    endings = {r.ending_id: r._asdict() for r in endings_df.itertuples()}
    for r in tables["actions"].itertuples():
        if r.room not in rooms:
            raise DataValidationError(f"actions.csv: unknown room '{r.room}' in {r.action_id}")
        if r.object_id not in objects:
            raise DataValidationError(f"actions.csv: unknown object '{r.object_id}' in {r.action_id}")
        if r.type not in ACTION_TYPES:
            raise DataValidationError(f"actions.csv: unknown type '{r.type}' in {r.action_id}")
        if r.type == "ending" and r.ending_id not in endings:
            raise DataValidationError(f"actions.csv: unknown ending '{r.ending_id}'")
        alarm, penalty, noise, cost = (_to_int(r, c, "actions.csv")
                                       for c in ("alarm", "time_penalty", "noise", "cost"))
        try:
            hold = float(r.hold or 1)
        except ValueError as exc:
            raise DataValidationError(f"actions.csv: bad hold time in {r.action_id}") from exc
        base_actions[r.action_id] = Action(
            action_id=r.action_id, room=r.room, object_id=r.object_id, label=r.label, type=r.type,
            requires=_split_facts(r.requires), knows=_split_facts(r.knows),
            forbids=_split_facts(r.forbids), gives=_split_facts(r.gives),
            puzzle_id=r.puzzle_id, ending_id=r.ending_id, alarm=alarm, time_penalty=penalty,
            noise=noise, hold=hold, cost=max(1, cost), text=r.text,
            success_text=r.success_text, locked_text=r.locked_text)

    data = GameData(rooms, objects, items, spots, base_actions, doors, riddles_df, endings,
                    puzzle_config, report,
                    frames={**tables, "riddles": riddles_df, "endings": endings_df})
    _validate_facts(data)
    return data


def _validate_facts(data: GameData) -> None:
    """Every fact used in a rule must have a valid prefix and, for items and
    clues, must be defined in items.csv."""
    all_facts = set()
    for action in data.base_actions.values():
        all_facts |= action.requires | action.knows | action.forbids | action.gives
    for spot in data.spots.values():
        all_facts |= spot.requires
    for fact in all_facts:
        if not fact.startswith(VALID_PREFIXES):
            raise DataValidationError(f"Fact '{fact}' has no valid prefix {VALID_PREFIXES}")
        if fact.startswith(("item:", "clue:")) and fact not in data.items:
            raise DataValidationError(f"Fact '{fact}' is used in a rule but not defined in items.csv")
    for action in data.base_actions.values():
        if action.type in ("puzzle", "riddle") and action.puzzle_id not in data.puzzle_config["puzzles"]:
            raise DataValidationError(f"Action {action.action_id} uses unknown puzzle '{action.puzzle_id}'")
    for r in data.riddles.itertuples():
        if r.object_id not in data.objects:
            raise DataValidationError(f"riddles.json: unknown object '{r.object_id}'")
    for level in ("1", "2", "3"):
        if level not in data.puzzle_config["difficulty"]:
            raise DataValidationError(f"puzzles.json: difficulty level {level} is missing")
