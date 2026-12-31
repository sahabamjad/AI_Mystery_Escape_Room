"""The tile map of the mansion.

``rooms.csv`` gives every room a rectangle, ``exits.csv`` gives every door its
tiles and ``objects.csv`` places the furniture.  This class turns the three
tables into one NumPy grid.  A new room is therefore only a new row of data.

Coordinates: tile (x, y) covers the square x..x+1, y..y+1. (0, 0) is top left.
"""
from __future__ import annotations

from typing import Dict, Iterable, List, Optional, Tuple

import numpy as np

from .data_loader import DataValidationError, GameData

Tile = Tuple[int, int]
WALL, FLOOR, DOOR = 0, 1, 2


class Mansion:
    def __init__(self, data: GameData):
        self.data = data
        self.width = max(r.x + r.w for r in data.rooms.values()) + 1
        self.height = max(r.y + r.h for r in data.rooms.values()) + 1
        self.tiles = np.zeros((self.height, self.width), dtype=np.int8)       # all wall
        self.room_grid = np.full((self.height, self.width), "", dtype=object)
        for room in data.rooms.values():
            area = np.s_[room.y:room.y + room.h, room.x:room.x + room.w]
            if (self.tiles[area] != WALL).any():
                raise DataValidationError(f"rooms.csv: room '{room.room_id}' overlaps another room")
            self.tiles[area] = FLOOR
            self.room_grid[area] = room.room_id
        for door in data.doors:
            self.tiles[door["y"]:door["y"] + door["h"], door["x"]:door["x"] + door["w"]] = DOOR
        self.solid = np.zeros_like(self.tiles, dtype=bool)
        for obj in data.objects.values():
            if obj.solid:
                for x, y in obj.tiles():
                    if self.tiles[y, x] != FLOOR:
                        raise DataValidationError(f"objects.csv: '{obj.object_id}' is not on the floor")
                    if self.solid[y, x]:
                        raise DataValidationError(f"objects.csv: '{obj.object_id}' overlaps furniture")
                    self.solid[y, x] = True
        self._cache: Dict[tuple, np.ndarray] = {}

    # ------------------------------------------------------------------
    def _door_key(self, facts: Iterable[str]) -> tuple:
        facts = set(facts)
        return tuple(door["requires"] <= facts for door in self.data.doors)

    def walkable(self, facts: Iterable[str] = ()) -> np.ndarray:
        """True where somebody can walk. Closed doors depend on the known facts."""
        key = ("walk",) + self._door_key(facts)
        if key not in self._cache:
            grid = (self.tiles != WALL) & ~self.solid
            self._close_doors(grid, key[1:])
            self._cache[key] = grid
        return self._cache[key]

    def see_through(self, facts: Iterable[str] = ()) -> np.ndarray:
        """True where light passes. Furniture is low, only walls and shut doors block."""
        key = ("see",) + self._door_key(facts)
        if key not in self._cache:
            grid = self.tiles != WALL
            self._close_doors(grid, key[1:])
            self._cache[key] = grid
        return self._cache[key]

    def _close_doors(self, grid: np.ndarray, open_flags: tuple) -> None:
        for door, is_open in zip(self.data.doors, open_flags):
            if not is_open:
                grid[door["y"]:door["y"] + door["h"], door["x"]:door["x"] + door["w"]] = False

    # ------------------------------------------------------------------
    def room_at(self, x: float, y: float) -> Optional[str]:
        """Room id at a position, or None inside a doorway / wall."""
        tx, ty = int(x), int(y)
        if 0 <= ty < self.height and 0 <= tx < self.width:
            return self.room_grid[ty, tx] or None
        return None

    def access_tiles(self, object_id: str, facts: Iterable[str] = ()) -> List[Tile]:
        """Free tiles next to an object: where one must stand to use it."""
        obj = self.data.objects[object_id]
        grid = self.walkable(facts)
        found = []
        for x in range(obj.x - 1, obj.x + obj.w + 1):
            for y in range(obj.y - 1, obj.y + obj.h + 1):
                corner = x in (obj.x - 1, obj.x + obj.w) and y in (obj.y - 1, obj.y + obj.h)
                inside = 0 <= y < self.height and 0 <= x < self.width
                if inside and not corner and grid[y, x] and self.room_grid[y, x] == obj.room:
                    found.append((x, y))
        return found

    def free_tiles(self, room_id: str) -> List[Tile]:
        room = self.data.rooms[room_id]
        grid = self.walkable()
        return [(x, y) for y in range(room.y, room.y + room.h)
                for x in range(room.x, room.x + room.w) if grid[y, x]]

    def nearest_free(self, x: float, y: float, facts: Iterable[str] = ()) -> Tile:
        """The walkable tile closest to a position."""
        grid = self.walkable(facts)
        tx, ty = int(x), int(y)
        if 0 <= ty < self.height and 0 <= tx < self.width and grid[ty, tx]:
            return tx, ty
        ys, xs = np.nonzero(grid)
        i = int(np.argmin((xs + 0.5 - x) ** 2 + (ys + 0.5 - y) ** 2))
        return int(xs[i]), int(ys[i])
