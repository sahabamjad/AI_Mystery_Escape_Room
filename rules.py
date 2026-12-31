"""Rule-based reasoning for locks, doors, drawers and boxes.

An action can be performed only when ALL of these rules hold:

1. the player stands in the room of the action,
2. every fact in ``requires`` is known (right item held / right clue found),
3. no fact in ``forbids`` is known (for example a door that is already open),
4. the action has not already produced its result (``gives``) - every key,
   clue and drawer can only be taken once.

The same functions are used by the game engine (to build the choice buttons)
and by the search algorithms (to expand the state space), so the hint button
can never suggest something the rules would not allow.
"""
from __future__ import annotations

from typing import Iterable, Iterator, Tuple

from .models import Action

State = Tuple[str, frozenset]          # (room, facts)


def is_available(action: Action, facts: Iterable[str], check_knowledge: bool = False) -> bool:
    """Return True if the lock rules allow this action right now.

    ``check_knowledge`` is used by the search algorithms only: a computer
    player cannot guess the code of the safe, so it must already know the clues.
    A human player may always *try* the code (and fail).
    """
    facts = facts if isinstance(facts, (set, frozenset)) else set(facts)
    if not action.requires <= facts:
        return False
    if check_knowledge and not action.knows <= facts:
        return False
    if action.forbids & facts:
        return False
    if action.gives and action.gives <= facts:
        return False                      # already done once
    return True


def missing_requirements(action: Action, facts: Iterable[str]) -> frozenset:
    """Facts the player still needs before the action opens."""
    return action.requires - set(facts)


def apply_action(room: str, facts: frozenset, action: Action) -> State:
    """Return the new (room, facts) after doing the action."""
    new_room = action.dest if action.type == "move" else room
    return new_room, frozenset(facts | action.gives)


def successors(actions_in_room: list, room: str, facts: frozenset,
               only_useful: bool = False) -> Iterator[Tuple[Action, State]]:
    """Yield (action, new_state) for every action allowed in this state.

    With ``only_useful=True`` the call is made by a search algorithm, so
    traps are skipped and the player's knowledge of clues is required.
    """
    for action in actions_in_room:
        if only_useful and not action.useful_for_search:
            continue
        if is_available(action, facts, check_knowledge=only_useful):
            yield action, apply_action(room, facts, action)


def is_ended(facts: Iterable[str]) -> bool:
    return any(f.startswith("end:") for f in facts)
