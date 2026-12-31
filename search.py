"""Planning WHAT to do: Breadth-First Search and A* over the story.

The game is a *state space*.  A state is  (room, set of known facts).
Every legal action moves from one state to another.  The goal is any state
that contains an ``end:`` fact for a winning ending.

* BFS  - uninformed. Expands states level by level and therefore finds the
         path with the FEWEST ACTIONS. Used to check that a generated game can
         really be completed and to compute the "par" number of moves.
* A*   - informed. Uses  f(n) = g(n) + h(n)  with a *relaxed-problem*
         heuristic and finds the CHEAPEST path (risky actions that raise the
         alarm or make noise cost more) while expanding far fewer states.
         Used by the hint button.

Heuristic h(n):  we relax the problem by ignoring that rooms must be walked
through one step at a time and by ignoring "forbidden" facts, then compute for
every fact the cost of obtaining it with the rule
    cost(fact) = min over actions giving it of  cost(action) + max cost(preconditions)
This is the classic h_max heuristic.  It never over-estimates the real cost,
so A* is guaranteed to return an optimal path (it is *admissible*).
"""
from __future__ import annotations

import heapq
import itertools
import time
from collections import deque
from dataclasses import dataclass, field
from typing import Dict, Iterable, List, Optional

from .models import Action
from .rules import State, is_ended, successors

INF = 10 ** 9
WIN_ENDINGS = ("end:front_door", "end:truth", "end:tunnel", "end:peace")


@dataclass
class SearchResult:
    algorithm: str
    found: bool
    path: List[Action] = field(default_factory=list)
    expanded: int = 0            # how many states were taken out of the frontier
    generated: int = 0           # how many states were created
    seconds: float = 0.0
    goal: str = ""

    @property
    def steps(self) -> int:
        return len(self.path)

    @property
    def cost(self) -> int:
        return sum(a.cost for a in self.path)


def _goal_reached(facts: frozenset, goals: Optional[Iterable[str]]) -> bool:
    if goals is None:
        return any(f in WIN_ENDINGS for f in facts)
    return any(g in facts for g in goals)


def relevant_actions(world, goals: Optional[Iterable[str]]) -> Dict[str, List[Action]]:
    """Backward chaining: start at the goal facts and ask "which action gives
    this, and what does that action need?" until nothing new appears. Actions
    that can never help are left out, which keeps the state space small."""
    needed = set(WIN_ENDINGS if goals is None else goals)
    actions = [a for a in world.all_actions.values() if a.useful_for_search]
    for a in actions:
        if a.type == "move":
            needed |= a.requires
    chosen: Dict[str, Action] = {a.action_id: a for a in actions if a.type == "move"}
    changed = True
    while changed:
        changed = False
        for a in actions:
            if a.action_id not in chosen and a.gives & needed:
                chosen[a.action_id] = a
                needed |= a.requires | a.knows
                changed = True
    by_room: Dict[str, List[Action]] = {}
    for a in chosen.values():
        by_room.setdefault(a.room, []).append(a)
    return by_room


def _rebuild(parent: Dict[State, tuple], state: State) -> List[Action]:
    path: List[Action] = []
    while parent[state] is not None:
        state, action = parent[state]
        path.append(action)
    path.reverse()
    return path


# ------------------------------------------------------------------- BFS ----

def bfs(world, start: State, goals: Optional[Iterable[str]] = None,
        max_nodes: int = 400_000) -> SearchResult:
    """Breadth-first search: fewest actions to reach a goal."""
    goals = list(goals) if goals is not None else None
    by_room = relevant_actions(world, goals)
    t0 = time.perf_counter()
    queue = deque([start])
    parent: Dict[State, Optional[tuple]] = {start: None}
    expanded = 0
    while queue:
        state = queue.popleft()
        room, facts = state
        expanded += 1
        if _goal_reached(facts, goals):
            return SearchResult("BFS", True, _rebuild(parent, state), expanded,
                                len(parent), time.perf_counter() - t0,
                                "any win" if goals is None else ",".join(goals))
        if is_ended(facts) or expanded >= max_nodes:
            continue
        for action, nxt in successors(by_room.get(room, []), room, facts, True):
            if nxt not in parent:
                parent[nxt] = (state, action)
                queue.append(nxt)
    return SearchResult("BFS", False, [], expanded, len(parent), time.perf_counter() - t0)


# ------------------------------------------------------------ heuristic -----

class RelaxedHeuristic:
    """h_max heuristic on a relaxed version of the escape problem."""

    def __init__(self, world, goals: Optional[Iterable[str]] = None):
        self.goals = list(goals) if goals is not None else list(WIN_ENDINGS)
        self.rules = []
        for a in world.all_actions.values():
            if not a.useful_for_search:
                continue
            pre = frozenset(a.requires | a.knows | {f"at:{a.room}"})
            add = set(a.gives)
            if a.type == "move":
                add.add(f"at:{a.dest}")
            self.rules.append((pre, frozenset(add), a.cost))
        self._cache: Dict[State, int] = {}

    def __call__(self, state: State) -> int:
        if state in self._cache:
            return self._cache[state]
        room, facts = state
        cost: Dict[str, int] = {f: 0 for f in facts}
        cost[f"at:{room}"] = 0
        changed = True
        while changed:
            changed = False
            for pre, add, c in self.rules:
                base = 0
                for p in pre:
                    v = cost.get(p)
                    if v is None:
                        base = -1
                        break
                    if v > base:
                        base = v
                if base < 0:
                    continue
                new = base + c
                for f in add:
                    if new < cost.get(f, INF):
                        cost[f] = new
                        changed = True
        h = min((cost.get(g, INF) for g in self.goals), default=INF)
        self._cache[state] = h
        return h


# ------------------------------------------------------------------- A* -----

def astar(world, start: State, goals: Optional[Iterable[str]] = None,
          max_nodes: int = 400_000) -> SearchResult:
    """A* search: cheapest path using f(n) = g(n) + h(n)."""
    goals = list(goals) if goals is not None else None
    heuristic = RelaxedHeuristic(world, goals)
    by_room = relevant_actions(world, goals)
    t0 = time.perf_counter()
    counter = itertools.count()
    h0 = heuristic(start)
    frontier = [(h0, h0, next(counter), start)]
    best_g: Dict[State, int] = {start: 0}
    parent: Dict[State, Optional[tuple]] = {start: None}
    expanded = 0
    while frontier:
        f, _, _, state = heapq.heappop(frontier)
        g = best_g[state]
        room, facts = state
        if f > g + heuristic(state):          # stale queue entry
            continue
        expanded += 1
        if _goal_reached(facts, goals):
            return SearchResult("A*", True, _rebuild(parent, state), expanded,
                                len(parent), time.perf_counter() - t0,
                                "any win" if goals is None else ",".join(goals))
        if is_ended(facts) or expanded >= max_nodes:
            continue
        for action, nxt in successors(by_room.get(room, []), room, facts, True):
            new_g = g + action.cost
            if new_g < best_g.get(nxt, INF):
                h = heuristic(nxt)
                if h >= INF:
                    continue                  # dead end: goal can never be reached
                best_g[nxt] = new_g
                parent[nxt] = (state, action)
                heapq.heappush(frontier, (new_g + h, h, next(counter), nxt))
    return SearchResult("A*", False, [], expanded, len(parent), time.perf_counter() - t0)


def analyse_endings(world, start: State) -> Dict[str, SearchResult]:
    """Shortest (cheapest) way to every ending that is possible from ``start``."""
    results = {}
    for fact in WIN_ENDINGS:
        results[fact.split(":", 1)[1]] = astar(world, start, [fact])
    return results
