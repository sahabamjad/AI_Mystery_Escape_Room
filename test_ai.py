import math

import numpy as np

from escape_room.caretaker import Caretaker
from escape_room.decision_tree import DecisionTree
from escape_room.difficulty import AdaptiveDifficulty
from escape_room.mansion import Mansion
from escape_room.navigation import flood_distance, grid_astar, grid_bfs, line_of_sight
from escape_room.search import WIN_ENDINGS, RelaxedHeuristic, astar, bfs
from escape_room.world import generate_world

from .helpers import DATA, GameTest, percepts

EASY, NORMAL, HARD = (DATA.difficulty(n) for n in (1, 2, 3))


def caretaker(seed=1):
    return Caretaker(Mansion(DATA), seed, grace=0)


class StorySearchTests(GameTest):
    def test_bfs_shortest(self):
        """TC10 BFS returns a legal plan that ends at the main door
        Expected: every step allowed by the rules"""
        w = generate_world(DATA, 42)
        r = bfs(w, w.start_state, ["end:front_door"])
        facts, room = set(), "foyer"
        for a in r.path:
            self.assertTrue(a.room == room and a.requires <= facts and a.knows <= facts)
            facts |= a.gives
            room = a.dest or room
        self.assertIn("end:front_door", facts)
        self.note(f"{r.steps} steps, all legal")

    def test_astar_optimal(self):
        """TC11 A* finds the cheapest plan (checked against exhaustive uniform-cost search)
        Expected: same cost for 40 mansions"""
        for seed in range(40):
            w = generate_world(DATA, seed)
            blind = _uniform_cost(w)
            self.assertEqual(astar(w, w.start_state).cost, blind)
        self.note("40 of 40 costs equal")

    def test_admissible(self):
        """TC12 The A* heuristic never over-estimates
        Expected: h <= real cost along every plan"""
        checked = 0
        for seed in range(25):
            w = generate_world(DATA, seed)
            for goal in WIN_ENDINGS:
                r, h = astar(w, w.start_state, [goal]), RelaxedHeuristic(w, [goal])
                state, left = w.start_state, r.cost
                for a in r.path:
                    self.assertLessEqual(h(state), left)
                    state, left = ((a.dest or state[0]), frozenset(state[1] | a.gives)), left - a.cost
                    checked += 1
        self.note(f"{checked} states checked")

    def test_fewer_states(self):
        """TC13 A* opens fewer states than BFS
        Expected: lower average over 60 mansions"""
        rows = [(bfs(w, w.start_state).expanded, astar(w, w.start_state).expanded)
                for w in (generate_world(DATA, s) for s in range(60))]
        b, a = np.mean(rows, axis=0)
        self.assertLess(a, b)
        self.note(f"BFS {b:.0f}, A* {a:.0f} states on average")

    def test_all_endings(self):
        """TC14 All four winning endings are possible in every mansion
        Expected: found for 50 mansions"""
        for seed in range(50):
            w = generate_world(DATA, seed)
            for goal in WIN_ENDINGS:
                self.assertTrue(astar(w, w.start_state, [goal]).found)

    def test_decision_tree(self):
        """TC15 The story tree has one branch per legal choice and different branches differ
        Expected: distinct situations"""
        w = generate_world(DATA, 42)
        tree = DecisionTree(w, "foyer", frozenset(), 2)
        kids = [tree.nodes[i] for i in tree.root().children]
        self.assertEqual(len({(k.room, k.facts) for k in kids}), len(kids))
        self.note(f"{len(kids)} choices at the start, {len(tree.nodes)} nodes to depth 2")

    def test_tree_endings(self):
        """TC16 With key and diary the tree shows two different endings
        Expected: front door and truth"""
        w = generate_world(DATA, 42)
        tree = DecisionTree(w, "foyer", frozenset({"item:main_key", "item:diary"}), 1)
        self.assertEqual(set(tree.endings()), {"end:front_door", "end:truth"})


def _uniform_cost(world):
    import heapq
    import itertools
    from escape_room.rules import successors
    n, queue, best = itertools.count(), [(0, 0, world.start_state)], {}
    while queue:
        cost, _, (room, facts) = heapq.heappop(queue)
        if (room, facts) in best:
            continue
        best[(room, facts)] = cost
        if any(g in facts for g in WIN_ENDINGS):
            return cost
        for a, nxt in successors(world.actions_by_room.get(room, []), room, facts, True):
            heapq.heappush(queue, (cost + a.cost, next(n), nxt))


class PathTests(GameTest):
    def test_grid_astar(self):
        """TC17 A* on the map gives a shortest walk (checked against Dijkstra)
        Expected: equal length for 60 random walks, fewer tiles opened"""
        import heapq
        from escape_room.navigation import neighbours
        grid = Mansion(DATA).walkable({"flag:cellar_open", "flag:passage"})
        ys, xs = np.nonzero(grid)
        rng, opened = np.random.default_rng(3), []
        for _ in range(60):
            i, j = rng.integers(0, len(xs), 2)
            s, g = (int(xs[i]), int(ys[i])), (int(xs[j]), int(ys[j]))
            dist, queue = {}, [(0.0, s)]
            while queue:
                d, t = heapq.heappop(queue)
                if t in dist:
                    continue
                dist[t] = d
                for nxt, c in neighbours(grid, t):
                    heapq.heappush(queue, (d + c, nxt))
            r = grid_astar(grid, s, [g])
            self.assertAlmostEqual(r.cost, dist[g], places=6)
            opened.append((len(grid_bfs(grid, s, [g]).expanded), len(r.expanded)))
        b, a = np.mean(opened, axis=0)
        self.assertLess(a, b)
        self.note(f"60 of 60 shortest; BFS {b:.0f} and A* {a:.0f} tiles opened on average")

    def test_sound(self):
        """TC18 Sound goes around walls, not through them
        Expected: walking distance larger than straight distance"""
        m = Mansion(DATA)
        d = flood_distance(m.walkable(), (12, 9))[12, 12 - 1]
        self.assertGreater(d, 10)
        self.note(f"study to gallery: 3 tiles in a straight line, {d:.0f} tiles for the sound")

    def test_sight(self):
        """TC19 Walls and shut doors block sight, open doors do not
        Expected: blocked, blocked, clear"""
        m = Mansion(DATA)
        self.assertFalse(line_of_sight(m.see_through(), 5.5, 9.5, 5.5, 12.5))
        self.assertFalse(line_of_sight(m.see_through(), 38, 19.5, 38, 22.5))
        self.assertTrue(line_of_sight(m.see_through({"flag:cellar_open"}), 38, 19.5, 38, 22.5))


class CaretakerTests(GameTest):
    def test_patrol(self):
        """TC20 With nothing to see or hear he patrols
        Expected: behaviour patrol with a path"""
        c = caretaker()
        o = c.think(percepts(px=2.5, py=3.5), NORMAL, set())
        self.assertEqual(o["behaviour"], "patrol")
        self.assertTrue(o["path"])

    def test_chase(self):
        """TC21 Seeing the player makes him inspect, then chase
        Expected: inspect -> chase, path ends at the player"""
        c, seen = caretaker(), []
        for i in range(8):
            o = c.think(percepts(t=30 + i * 0.4, px=26.5), NORMAL, set())
            seen.append(o["behaviour"])
        self.assertEqual(seen[0], "inspect")
        self.assertEqual(seen[-1], "chase")
        self.assertEqual(o["path"][-1], [26, 20])
        self.note(" -> ".join(dict.fromkeys(seen)))

    def test_view_cone(self):
        """TC22 He does not see behind his back
        Expected: patrol"""
        o = caretaker().think(percepts(facing=math.pi), NORMAL, set())
        self.assertEqual(o["behaviour"], "patrol")

    def test_dark(self):
        """TC23 Without a candle the player is seen from a shorter distance
        Expected: seen with light, not seen without"""
        self.assertEqual(caretaker().think(percepts(px=26.0), NORMAL, set())["behaviour"], "inspect")
        self.assertEqual(caretaker().think(percepts(px=26.0, light_on=False), NORMAL, set())["behaviour"], "patrol")

    def test_noise(self):
        """TC24 A thrown bottle attracts him
        Expected: investigate, path ends at the bottle"""
        o = caretaker().think(percepts(px=2.5, py=3.5, noises=[(24.5, 5.5, 17)]), NORMAL, set())
        self.assertEqual((o["behaviour"], o["path"][-1]), ("investigate", [23, 5] if not Mansion(DATA).walkable()[5, 24] else [24, 5]))

    def test_hide_unseen(self):
        """TC25 Hiding when he is not looking works
        Expected: he never opens the cupboard"""
        c = caretaker()
        for i in range(30):
            p = percepts(t=30 + i * 0.4, facing=math.pi, px=28, py=12.5, hidden_in="foyer_wardrobe")
            self.assertNotEqual(c.think(p, NORMAL, set())["behaviour"], "drag_out")
            self.assertFalse(c.can_catch(p))

    def test_hide_seen(self):
        """TC26 Hiding while he watches fails
        Expected: drag_out, then caught"""
        c = caretaker()
        for i in range(8):
            c.think(percepts(t=30 + i * 0.4, cx=27.5, cy=17.5, facing=-math.pi / 2, px=28, py=14.5), NORMAL, set())
        o = c.think(percepts(t=33.4, cx=27.5, cy=15.5, facing=-math.pi / 2, px=28, py=12.5, hidden_in="foyer_wardrobe"), NORMAL, set())
        self.assertEqual(o["behaviour"], "drag_out")
        self.assertTrue(c.can_catch(percepts(t=34, cx=27.5, cy=13.5, px=28, py=12.5, hidden_in="foyer_wardrobe")))

    def test_loses_player(self):
        """TC27 After losing the player he searches, then returns to his patrol
        Expected: chase -> search -> patrol"""
        c, seen = caretaker(), []
        for i in range(60):
            hidden = i >= 8
            o = c.think(percepts(t=30 + i * 0.4, px=2.5 if hidden else 26.5, py=3.5 if hidden else 20.5), NORMAL, set())
            seen.append(o["behaviour"])
        order = list(dict.fromkeys(seen))
        self.assertEqual(order, ["inspect", "chase", "search", "patrol"])
        self.note(" -> ".join(order))

    def test_thinking_time(self):
        """TC28 One complete thought is fast enough for real time
        Expected: under 50 ms on average"""
        import time
        c = caretaker()
        t = time.perf_counter()
        for i in range(100):
            c.think(percepts(t=30 + i * 0.4, px=40.5, py=4.5, noises=[(40.5, 4.5, 40)]), HARD, set())
        ms = (time.perf_counter() - t) * 10
        self.assertLess(ms, 50)
        self.note(f"{ms:.1f} ms per thought")


class DifficultyTests(GameTest):
    def test_levels(self):
        """TC29 Mistakes and hints lower the level, clean solving raises it
        Expected: Normal -> Easy, Normal -> Hard"""
        d = AdaptiveDifficulty(2)
        d.record_puzzle("p", wrong_attempts=1, hints=1)
        self.assertEqual(d.name, "Easy")
        d = AdaptiveDifficulty(2)
        d.record_puzzle("p", 0, 0)
        d.record_puzzle("q", 0, 0)
        self.assertEqual(d.name, "Hard")

    def test_caretaker_scales(self):
        """TC30 The level changes the caretaker too
        Expected: speed, sight and hearing grow with the level"""
        for key in ("chase_speed", "vision", "hearing", "memory"):
            self.assertLess(EASY[key], NORMAL[key])
            self.assertLess(NORMAL[key], HARD[key])
        self.note(f"chase speed {EASY['chase_speed']} / {NORMAL['chase_speed']} / {HARD['chase_speed']} tiles per second")
