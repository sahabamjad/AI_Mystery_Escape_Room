"""Path finding on the tile map: BFS, A* and line of sight.

The project searches on two levels:

* ``search.py``      plans WHAT to do   (state = room + known facts)
* ``navigation.py``  plans HOW to walk  (state = one tile of the map)

The caretaker uses A* here several times per second while he hunts, and the
hint trail on the floor is an A* path as well.

Moves: 8 directions, straight = 1, diagonal = sqrt(2), no cutting of corners.
Heuristic: octile distance, the exact cost on an empty map. It can never be
larger than the real cost, so A* always returns a shortest path.
"""
from __future__ import annotations

import heapq
import math
from collections import deque
from dataclasses import dataclass, field
from typing import Dict, Iterable, List, Tuple

import numpy as np

Tile = Tuple[int, int]
SQRT2 = math.sqrt(2)
STEPS = [(1, 0, 1.0), (-1, 0, 1.0), (0, 1, 1.0), (0, -1, 1.0),
         (1, 1, SQRT2), (1, -1, SQRT2), (-1, 1, SQRT2), (-1, -1, SQRT2)]


@dataclass
class PathResult:
    path: List[Tile] = field(default_factory=list)
    cost: float = 0.0
    expanded: List[Tile] = field(default_factory=list)

    @property
    def found(self) -> bool:
        return bool(self.path)


def neighbours(grid: np.ndarray, tile: Tile):
    height, width = grid.shape
    x, y = tile
    for dx, dy, cost in STEPS:
        nx, ny = x + dx, y + dy
        if not (0 <= nx < width and 0 <= ny < height) or not grid[ny, nx]:
            continue
        if dx and dy and not (grid[y, nx] and grid[ny, x]):
            continue                                  # do not cut a corner
        yield (nx, ny), cost


def octile(a: Tile, b: Tile) -> float:
    dx, dy = abs(a[0] - b[0]), abs(a[1] - b[1])
    return max(dx, dy) + (SQRT2 - 1) * min(dx, dy)


def _walk_back(parent: Dict[Tile, Tile], tile: Tile) -> List[Tile]:
    path = [tile]
    while parent[tile] is not None:
        tile = parent[tile]
        path.append(tile)
    return path[::-1]


def grid_astar(grid: np.ndarray, start: Tile, goals: Iterable[Tile]) -> PathResult:
    """Shortest walk from start to the nearest goal tile."""
    goals = set(goals)
    if not goals:
        return PathResult()

    def h(tile: Tile) -> float:
        return min(octile(tile, g) for g in goals)

    best = {start: 0.0}
    parent: Dict[Tile, Tile] = {start: None}
    frontier = [(h(start), 0, start)]
    closed, order, counter = set(), [], 0
    while frontier:
        _, _, tile = heapq.heappop(frontier)
        if tile in closed:
            continue
        closed.add(tile)
        order.append(tile)
        if tile in goals:
            return PathResult(_walk_back(parent, tile), best[tile], order)
        for nxt, step in neighbours(grid, tile):
            g = best[tile] + step
            if g < best.get(nxt, math.inf) - 1e-9:
                best[nxt], parent[nxt] = g, tile
                counter += 1
                heapq.heappush(frontier, (g + h(nxt), counter, nxt))
    return PathResult(expanded=order)


def grid_bfs(grid: np.ndarray, start: Tile, goals: Iterable[Tile]) -> PathResult:
    """Breadth-first search with the fewest steps. Used for comparison with A*."""
    goals = set(goals)
    parent: Dict[Tile, Tile] = {start: None}
    queue, order = deque([start]), []
    while queue:
        tile = queue.popleft()
        order.append(tile)
        if tile in goals:
            path = _walk_back(parent, tile)
            return PathResult(path, float(len(path) - 1), order)
        for nxt, _ in neighbours(grid, tile):
            if nxt not in parent:
                parent[nxt] = tile
                queue.append(nxt)
    return PathResult(expanded=order)


def flood_distance(grid: np.ndarray, start: Tile) -> np.ndarray:
    """BFS from one tile to every tile. This is how sound travels through the
    house: around walls and through open doors, not straight through the wall."""
    dist = np.full(grid.shape, np.inf)
    dist[start[1], start[0]] = 0
    queue = deque([start])
    while queue:
        tile = queue.popleft()
        for nxt, _ in neighbours(grid, tile):
            if np.isinf(dist[nxt[1], nxt[0]]):
                dist[nxt[1], nxt[0]] = dist[tile[1], tile[0]] + 1
                queue.append(nxt)
    return dist


def line_of_sight(see: np.ndarray, ax: float, ay: float, bx: float, by: float) -> bool:
    """True if no wall or shut door lies between two points."""
    steps = max(1, int(math.hypot(bx - ax, by - ay) * 5))
    height, width = see.shape
    for i in range(steps + 1):
        x, y = int(ax + (bx - ax) * i / steps), int(ay + (by - ay) * i / steps)
        if not (0 <= x < width and 0 <= y < height) or not see[y, x]:
            return False
    return True
