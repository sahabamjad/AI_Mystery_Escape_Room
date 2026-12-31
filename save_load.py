"""Save and load games as JSON files inside the ``saves`` folder."""
from __future__ import annotations

import json
import re
import time
from pathlib import Path
from typing import List, Tuple

from .data_loader import GameData
from .engine import GameEngine

SAVE_DIR = Path(__file__).resolve().parent.parent / "saves"
NAME_RULE = re.compile(r"^[A-Za-z0-9_-]{1,40}$")


class SaveError(Exception):
    """A save or load operation failed (message is safe to show to the user)."""


def valid_name(name: str) -> bool:
    return bool(NAME_RULE.match(name or ""))


def save_game(engine: GameEngine, name: str, folder: Path = SAVE_DIR) -> Path:
    if not valid_name(name):
        raise SaveError("Save name may only use letters, digits, '_' and '-' (max 40 characters).")
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{name}.json"
    payload = engine.to_dict()
    payload["saved_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
    try:
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2, ensure_ascii=False)
    except OSError as exc:
        raise SaveError(f"Could not write the save file: {exc}") from exc
    return path


def engine_from_text(data: GameData, text: str) -> GameEngine:
    """Rebuild a game from the JSON text of a save file."""
    try:
        payload = json.loads(text)
    except json.JSONDecodeError as exc:
        raise SaveError("This is not a valid save file (JSON error).") from exc
    required = ("version", "world", "player", "puzzles", "difficulty", "caretaker", "log", "history")
    if not isinstance(payload, dict) or any(k not in payload for k in required):
        raise SaveError("This save file is incomplete or from another program.")
    if payload["version"] != 2:
        raise SaveError("This save belongs to an older version of the game.")
    try:
        return GameEngine.from_dict(data, payload)
    except (KeyError, ValueError, TypeError, IndexError, AttributeError) as exc:
        raise SaveError(f"The save file is damaged ({exc}).") from exc


def load_game(data: GameData, name: str, folder: Path = SAVE_DIR) -> GameEngine:
    if not valid_name(name):
        raise SaveError("Invalid save name.")
    path = folder / f"{name}.json"
    if not path.exists():
        raise SaveError(f"No save called '{name}' exists.")
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise SaveError(f"Could not read the save file: {exc}") from exc
    return engine_from_text(data, text)


def list_saves(folder: Path = SAVE_DIR) -> List[Tuple[str, str]]:
    """Return (name, saved_at) pairs, newest first."""
    if not folder.exists():
        return []
    items = []
    for path in folder.glob("*.json"):
        if valid_name(path.stem):
            items.append((path.stem, path.stat().st_mtime))
    items.sort(key=lambda t: t[1], reverse=True)
    return [(n, time.strftime("%Y-%m-%d %H:%M", time.localtime(m))) for n, m in items]


def delete_save(name: str, folder: Path = SAVE_DIR) -> None:
    if not valid_name(name):
        raise SaveError("Invalid save name.")
    path = folder / f"{name}.json"
    if path.exists():
        path.unlink()
