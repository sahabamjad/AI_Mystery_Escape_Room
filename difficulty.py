"""Adaptive difficulty: the game reacts to how well the player is doing.

A small rule-based controller watches two numbers

    * wrong attempts the player made on a puzzle, and
    * hints the player asked for since the previous puzzle,

and changes the difficulty level (1 = Easy, 2 = Normal, 3 = Hard) that is used
to build the NEXT puzzle (harder numbers, riddles and melodies), to set how
generous the safe's feedback is, and to set the caretaker's speed, eyesight,
hearing and memory.

    struggle = wrong_attempts + 2 * hints + 2 * times caught
    struggle >= 3                 -> level goes DOWN  (easier)
    struggle == 0 twice in a row  -> level goes UP    (harder)
    otherwise                     -> level stays
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional

LEVEL_NAMES = {1: "Easy", 2: "Normal", 3: "Hard"}


@dataclass
class AdaptiveDifficulty:
    level: int = 2
    clean_streak: int = 0
    timeline: List[dict] = field(default_factory=list)   # for the summary chart

    def __post_init__(self):
        self.level = max(1, min(3, int(self.level)))

    @property
    def name(self) -> str:
        return LEVEL_NAMES[self.level]

    def record_puzzle(self, puzzle_id: str, wrong_attempts: int, hints: int,
                      caught: int = 0) -> Optional[str]:
        """Update the level after a solved puzzle. Returns a message if it changed."""
        struggle = wrong_attempts + 2 * hints + 2 * caught
        old = self.level
        if struggle >= 3:
            self.level = max(1, self.level - 1)
            self.clean_streak = 0
        elif struggle == 0:
            self.clean_streak += 1
            if self.clean_streak >= 2:
                self.level = min(3, self.level + 1)
                self.clean_streak = 0
        else:
            self.clean_streak = 0
        self.timeline.append({"puzzle": puzzle_id, "wrong": wrong_attempts, "hints": hints, "caught": caught,
                              "struggle": struggle, "level": self.level})
        if self.level < old:
            return f"The house feels a little kinder. Difficulty lowered to {self.name}."
        if self.level > old:
            return f"The house has noticed how good you are. Difficulty raised to {self.name}."
        return None

    def to_dict(self) -> dict:
        return {"level": self.level, "clean_streak": self.clean_streak, "timeline": self.timeline}

    @classmethod
    def from_dict(cls, d: dict) -> "AdaptiveDifficulty":
        obj = cls(level=d.get("level", 2))
        obj.clean_streak = int(d.get("clean_streak", 0))
        obj.timeline = list(d.get("timeline", []))
        return obj
