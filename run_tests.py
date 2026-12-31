"""Run every test and save the real results to docs/test_results.json.

Usage:  python run_tests.py
The report uses this file, so its numbers are the numbers that were measured.
"""
import json
import time
import unittest
import warnings
from pathlib import Path

import numpy as np

warnings.filterwarnings("ignore")
ROOT = Path(__file__).resolve().parent


class Recorder(unittest.TextTestResult):
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.rows = {}
        self._t0 = 0.0

    def startTest(self, test):
        super().startTest(test)
        self._t0 = time.perf_counter()

    def _store(self, test, status, detail=""):
        doc = (test._testMethodDoc or "").strip().split("\n")
        title = doc[0].strip()
        expected = doc[1].replace("Expected:", "").strip() if len(doc) > 1 else ""
        notes = getattr(test, "_notes", [])
        self.rows[test.id()] = {
            "id": title.split(" ")[0], "title": title.split(" ", 1)[1] if " " in title else title,
            "expected": expected, "actual": "; ".join(map(str, notes)) or detail or "as expected",
            "status": status, "seconds": round(time.perf_counter() - self._t0, 3)}

    def addSuccess(self, test):
        super().addSuccess(test); self._store(test, "PASS")

    def addFailure(self, test, err):
        super().addFailure(test, err); self._store(test, "FAIL", str(err[1])[:200])

    def addError(self, test, err):
        super().addError(test, err); self._store(test, "ERROR", str(err[1])[:200])


def simulation_stats(n=200):
    """Measure BFS and A* on many random mansions, on both search levels."""
    from escape_room.data_loader import load_game_data
    from escape_room.mansion import Mansion
    from escape_room.navigation import grid_astar, grid_bfs
    from escape_room.search import astar, bfs
    from escape_room.world import generate_world
    data, rows = load_game_data(), []
    for seed in range(n):
        w = generate_world(data, seed)
        b, a = bfs(w, w.start_state), astar(w, w.start_state)
        par = bfs(w, w.start_state, ["end:front_door"]).steps
        rows.append((w.attempts, par, b.steps, a.steps, b.cost, a.cost, b.expanded, a.expanded,
                     b.seconds * 1000, a.seconds * 1000))
    r = np.array(rows, dtype=float)
    grid = Mansion(data).walkable({"flag:cellar_open", "flag:passage"})
    ys, xs = np.nonzero(grid)
    rng, walks = np.random.default_rng(1), []
    for _ in range(500):
        i, j = rng.integers(0, len(xs), 2)
        s, g = (int(xs[i]), int(ys[i])), (int(xs[j]), int(ys[j]))
        walks.append((len(grid_bfs(grid, s, [g]).expanded), len(grid_astar(grid, s, [g]).expanded)))
    names = ("attempts", "par", "bfs_steps", "astar_steps", "bfs_cost", "astar_cost", "bfs_states", "astar_states",
             "bfs_ms", "astar_ms")
    out = {"mansions": n, **{k: r[:, i].mean() for i, k in enumerate(names)}}
    out.update(par_min=r[:, 1].min(), par_max=r[:, 1].max(), walks=len(walks),
               walk_bfs=np.mean(walks, axis=0)[0], walk_astar=np.mean(walks, axis=0)[1])
    return out


if __name__ == "__main__":
    suite = unittest.defaultTestLoader.discover(str(ROOT / "tests"), top_level_dir=str(ROOT))
    runner = unittest.TextTestRunner(resultclass=Recorder, verbosity=1)
    result = runner.run(suite)
    rows = sorted(result.rows.values(), key=lambda r: r["id"])
    out = {"tests": rows, "total": len(rows),
           "passed": sum(r["status"] == "PASS" for r in rows),
           "simulation": simulation_stats(),
           "run_at": time.strftime("%Y-%m-%d %H:%M:%S")}
    (ROOT / "docs").mkdir(exist_ok=True)
    (ROOT / "docs" / "test_results.json").write_text(json.dumps(out, indent=2, default=float), encoding="utf-8")
    print(f"\n{out['passed']}/{out['total']} tests passed. Results saved to docs/test_results.json")
    raise SystemExit(out["passed"] != out["total"])
