"""Puzzles: number dial, fuse box, piano melody, riddle and the 3-digit safe.

Every puzzle is created *when the player first opens it*, using NumPy random
numbers and the current adaptive difficulty level.  That is why the numbers
and the riddle are different in every game.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import List, Tuple

import numpy as np


@dataclass
class Puzzle:
    """Base class. Sub-classes implement validate / check / prompt."""
    puzzle_id: str
    title: str
    intro: str
    level: int = 2
    wrong: int = 0                      # wrong attempts made on this puzzle
    kind: str = "base"

    def prompt(self) -> str:                                  # pragma: no cover
        raise NotImplementedError

    def validate(self, raw: str) -> Tuple[bool, str]:
        """Check the *format* of the input. Returns (ok, cleaned_or_message)."""
        raise NotImplementedError                              # pragma: no cover

    def check(self, cleaned: str) -> bool:
        raise NotImplementedError                              # pragma: no cover

    def free_hint(self) -> str:
        return ""

    def feedback(self, cleaned: str, mode: str) -> str:
        return "That is not correct."

    def to_dict(self) -> dict:
        raise NotImplementedError                              # pragma: no cover


# ---------------------------------------------------------------- numbers --

def generate_sequence(kind: str, rng: np.random.Generator) -> Tuple[List[int], int, str]:
    """Create (shown_terms, answer, helper_hint) for a number sequence type."""
    if kind == "arithmetic":
        a, d = int(rng.integers(2, 15)), int(rng.integers(2, 10))
        terms = [a + i * d for i in range(6)]
        hint = "Look at the difference between each pair of neighbouring numbers."
    elif kind == "geometric":
        a, r = int(rng.integers(1, 5)), int(rng.integers(2, 4))
        terms = [a * r ** i for i in range(6)]
        hint = "Each number is the previous number multiplied by the same value."
    elif kind == "increasing_diff":
        a, d0 = int(rng.integers(1, 10)), int(rng.integers(1, 4))
        terms = [a]
        for i in range(5):
            terms.append(terms[-1] + d0 + i)
        hint = "The gap between the numbers grows by exactly one each time."
    elif kind == "squares_plus":
        n0, c = int(rng.integers(1, 4)), int(rng.integers(1, 10))
        terms = [(n0 + i) ** 2 + c for i in range(6)]
        hint = "Think of square numbers (1, 4, 9, 16 ...) plus one fixed number."
    elif kind == "fibonacci_like":
        a, b = int(rng.integers(1, 6)), int(rng.integers(1, 6))
        terms = [a, b]
        for _ in range(5):
            terms.append(terms[-1] + terms[-2])
        hint = "Each number is the sum of the two numbers before it."
    elif kind == "alternating_ops":
        s, m, k = int(rng.integers(1, 5)), int(rng.integers(2, 4)), int(rng.integers(1, 6))
        terms = [s]
        for i in range(6):
            terms.append(terms[-1] * m if i % 2 == 0 else terms[-1] + k)
        hint = "Two different operations take turns: one multiplies, one adds."
    else:
        raise ValueError(f"Unknown sequence type: {kind}")
    return terms[:-1], terms[-1], hint


@dataclass
class NumberPuzzle(Puzzle):
    terms: List[int] = field(default_factory=list)
    answer: int = 0
    seq_kind: str = ""
    helper: str = ""
    kind: str = "number"

    def prompt(self) -> str:
        shown = ",  ".join(str(t) for t in self.terms)
        return f"Sequence:  {shown},  ?"

    def validate(self, raw: str) -> Tuple[bool, str]:
        text = str(raw if raw is not None else "").strip()
        if not text:
            return False, "Please type a number first."
        if not re.fullmatch(r"-?\d{1,9}", text):
            return False, "Only whole numbers are allowed (for example 42)."
        return True, str(int(text))

    def check(self, cleaned: str) -> bool:
        return int(cleaned) == self.answer

    def free_hint(self) -> str:
        return self.helper

    def to_dict(self) -> dict:
        return {"kind": "number", "puzzle_id": self.puzzle_id, "title": self.title,
                "intro": self.intro, "level": self.level, "wrong": self.wrong,
                "terms": self.terms, "answer": self.answer,
                "seq_kind": self.seq_kind, "helper": self.helper}


# ---------------------------------------------------------------- riddles --

@dataclass
class RiddlePuzzle(Puzzle):
    """The answer is not typed: the player must find the right object in the house."""
    text: str = ""
    object_id: str = ""
    helper: str = ""
    riddle_id: str = ""
    kind: str = "riddle"

    def prompt(self) -> str:
        return self.text

    def validate(self, raw) -> Tuple[bool, str]:
        text = str(raw or "").strip()
        return (True, text) if text else (False, "Choose an object first.")

    def check(self, cleaned: str) -> bool:
        return cleaned == self.object_id

    def free_hint(self) -> str:
        return self.helper

    def to_dict(self) -> dict:
        return {"kind": "riddle", "puzzle_id": self.puzzle_id, "title": self.title,
                "intro": self.intro, "level": self.level, "wrong": self.wrong,
                "text": self.text, "object_id": self.object_id, "helper": self.helper,
                "riddle_id": self.riddle_id}


# --------------------------------------------------------------- fuse box --

@dataclass
class FusePuzzle(Puzzle):
    """Number puzzle: choose switches whose voltages add up to the target."""
    values: List[int] = field(default_factory=list)
    target: int = 0
    solution: List[int] = field(default_factory=list)
    kind: str = "fuse"

    def prompt(self) -> str:
        return f"Switches {self.values}, target {self.target}"

    def validate(self, raw) -> Tuple[bool, str]:
        """The answer is a list of switch numbers such as '0,3,4'."""
        text = str(raw if raw is not None else "").replace(" ", "")
        if not re.fullmatch(r"\d+(,\d+)*", text):
            return False, "Flip at least one switch first."
        chosen = sorted({int(n) for n in text.split(",")})
        if chosen[-1] >= len(self.values):
            return False, "That switch does not exist."
        return True, ",".join(map(str, chosen))

    def total(self, cleaned: str) -> int:
        return sum(self.values[int(n)] for n in cleaned.split(","))

    def check(self, cleaned: str) -> bool:
        return self.total(cleaned) == self.target      # any correct combination counts

    def feedback(self, cleaned: str, mode: str) -> str:
        gap = self.total(cleaned) - self.target
        return f"A bang and a shower of sparks: {abs(gap)} volts too {'high' if gap > 0 else 'low'}."

    def free_hint(self) -> str:
        return f"The {self.values[self.solution[0]]} volt switch must be on. {len(self.solution)} switches are enough."

    def to_dict(self) -> dict:
        return {"kind": "fuse", "puzzle_id": self.puzzle_id, "title": self.title, "intro": self.intro,
                "level": self.level, "wrong": self.wrong, "values": self.values,
                "target": self.target, "solution": self.solution}


# ----------------------------------------------------------------- melody --

@dataclass
class MelodyPuzzle(Puzzle):
    """Memory puzzle: repeat the notes the piano plays (keys 0-6)."""
    notes: List[int] = field(default_factory=list)
    kind: str = "melody"

    def prompt(self) -> str:
        return f"Repeat {len(self.notes)} notes."

    def validate(self, raw) -> Tuple[bool, str]:
        text = str(raw if raw is not None else "").replace(" ", "")
        if not re.fullmatch(r"[0-6](,[0-6])*", text):
            return False, "Play the keys of the piano."
        return True, text

    def check(self, cleaned: str) -> bool:
        return [int(n) for n in cleaned.split(",")] == self.notes

    def feedback(self, cleaned: str, mode: str) -> str:
        return "A wrong note. The strings groan, and the sound carries."

    def free_hint(self) -> str:
        names = "CDEFGAB"
        return "It starts with " + ", ".join(names[n] for n in self.notes[:3]) + "."

    def to_dict(self) -> dict:
        return {"kind": "melody", "puzzle_id": self.puzzle_id, "title": self.title, "intro": self.intro,
                "level": self.level, "wrong": self.wrong, "notes": self.notes}


# -------------------------------------------------------------- code lock --

@dataclass
class CodeLockPuzzle(Puzzle):
    code: str = "000"
    kind: str = "code"

    def prompt(self) -> str:
        return f"Enter the {len(self.code)}-digit code."

    def validate(self, raw: str) -> Tuple[bool, str]:
        text = str(raw if raw is not None else "").strip()
        if not text:
            return False, "Please type the code first."
        if not text.isdigit():
            return False, "The keypad only accepts digits 0-9."
        if len(text) != len(self.code):
            return False, f"The code has exactly {len(self.code)} digits."
        return True, text

    def check(self, cleaned: str) -> bool:
        return cleaned == self.code

    def feedback(self, cleaned: str, mode: str) -> str:
        """Easy: shows which positions are right. Normal: only a count. Hard: nothing."""
        correct = [a == b for a, b in zip(cleaned, self.code)]
        if mode == "positions":
            marks = " ".join("✔" if ok else "✘" for ok in correct)
            return f"The lamp blinks:  {marks}"
        if mode == "count":
            return f"Click. {sum(correct)} wheel(s) are right."
        return "The safe stays shut."

    def to_dict(self) -> dict:
        return {"kind": "code", "puzzle_id": self.puzzle_id, "title": self.title,
                "intro": self.intro, "level": self.level, "wrong": self.wrong,
                "code": self.code}


# ------------------------------------------------------------------ factory --

def puzzle_from_dict(d: dict) -> Puzzle:
    """Rebuild a puzzle from a saved game."""
    base = dict(puzzle_id=d["puzzle_id"], title=d["title"], intro=d["intro"],
                level=d.get("level", 2), wrong=d.get("wrong", 0))
    if d["kind"] == "number":
        return NumberPuzzle(**base, terms=list(d["terms"]), answer=int(d["answer"]),
                            seq_kind=d.get("seq_kind", ""), helper=d.get("helper", ""))
    if d["kind"] == "riddle":
        return RiddlePuzzle(**base, text=d["text"], object_id=d["object_id"],
                            helper=d.get("helper", ""), riddle_id=d.get("riddle_id", ""))
    if d["kind"] == "code":
        return CodeLockPuzzle(**base, code=str(d["code"]))
    if d["kind"] == "fuse":
        return FusePuzzle(**base, values=list(d["values"]), target=int(d["target"]),
                          solution=list(d["solution"]))
    if d["kind"] == "melody":
        return MelodyPuzzle(**base, notes=list(d["notes"]))
    raise ValueError(f"Unknown puzzle kind in save file: {d.get('kind')}")


def create_puzzle(puzzle_id: str, config: dict, level: int, rng: np.random.Generator,
                  riddle: dict, code_digits: List[int]) -> Puzzle:
    """Create a fresh puzzle for the given difficulty level."""
    cfg = config["puzzles"][puzzle_id]
    rules = config["difficulty"][str(level)]
    base = dict(puzzle_id=puzzle_id, title=cfg["title"], intro=cfg["intro"], level=level)
    if cfg["type"] == "number":
        kinds = config["sequence_types"][str(level)]
        seq_kind = kinds[int(rng.integers(0, len(kinds)))]
        terms, answer, helper = generate_sequence(seq_kind, rng)
        return NumberPuzzle(**base, terms=terms, answer=answer, seq_kind=seq_kind, helper=helper)
    if cfg["type"] == "riddle":
        return RiddlePuzzle(**base, text=riddle["text"], object_id=riddle["object_id"],
                            helper=riddle["hint"], riddle_id=riddle["riddle_id"])
    if cfg["type"] == "code":
        return CodeLockPuzzle(**base, code="".join(str(d) for d in code_digits))
    if cfg["type"] == "fuse":
        values = [int(v) for v in rng.choice(np.arange(3, 30), size=rules["fuses"], replace=False)]
        solution = sorted(int(i) for i in rng.choice(len(values), size=rules["fuses_on"], replace=False))
        return FusePuzzle(**base, values=values, target=sum(values[i] for i in solution), solution=solution)
    if cfg["type"] == "melody":
        return MelodyPuzzle(**base, notes=[int(n) for n in rng.integers(0, 7, rules["melody"])])
    raise ValueError(f"Unknown puzzle type: {cfg['type']}")
