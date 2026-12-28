"""simulation.py against answers that are known from mathematics or from certified data, not against itself."""
import math
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "skills", "firm", "assets"))
import simulation as s  # noqa: E402


class Rates(unittest.TestCase):
    def test_decay_and_oscillator(self):
        p = s.solve(lambda t, y: [-y[0]], [1], 5)
        self.assertAlmostEqual(p.y[-1][0], math.exp(-5), delta=1e-7)
        self.assertAlmostEqual(p.at(2.345)[0], math.exp(-2.345), delta=1e-5)
        o = s.solve(lambda t, y: [y[1], -y[0]], [1, 0], 20 * math.pi, rtol=1e-9)
        self.assertAlmostEqual(o.y[-1][0], 1, delta=1e-6)
        self.assertAlmostEqual(max(a * a + b * b for a, b in o.y), 1, delta=1e-6)

    def test_result_does_not_depend_on_units_of_time(self):
        slow = s.solve(lambda t, y: [-y[0] / 3.6e6], [1], 3.6e6)
        fast = s.solve(lambda t, y: [-y[0] / 1e-9], [1], 1e-9)
        for p in (slow, fast):
            self.assertAlmostEqual(p.y[-1][0], math.exp(-1), delta=1e-6)

    def test_tank_runs_empty_at_the_known_time(self):
        # area 2, hole 0.01, height 3: t = A/a sqrt(2h/g)
        for stiff in (False, True):
            p = s.solve(lambda t, y: [-.01 / 2 * math.sqrt(2 * 9.81 * max(y[0], 0))], [3], 1000, events=[s.Event("low", lambda t, y: y[0] - .75, -1, stop=True)], stiff=stiff)
            self.assertEqual(p.stopped, "low")
            self.assertAlmostEqual(p.t[-1], 200 * (math.sqrt(6 / 9.81) - math.sqrt(1.5 / 9.81)), delta=.02)

    def test_bounces(self):
        p = s.solve(lambda t, y: [y[1], -10], [5, 0], 2.9, events=[s.Event("floor", lambda t, y: y[0], -1, then=lambda t, y: [0, -.5 * y[1]])])
        self.assertEqual([round(e[0], 5) for e in p.events], [1, 2, 2.5, 2.75, 2.875])
        self.assertAlmostEqual(p.at(1.5)[0], 1.25, delta=1e-6)

    def test_every_crossing_counts_once(self):
        p = s.solve(lambda t, y: [y[1], -y[0]], [0, 1], 10, events=[s.Event("zero", lambda t, y: y[0]), s.Event("up", lambda t, y: y[0], 1)])
        self.assertEqual([round(t, 4) for t, name, _ in p.events if name == "zero"], [3.1416, 6.2832, 9.4248])
        self.assertEqual([round(t, 4) for t, name, _ in p.events if name == "up"], [6.2832])

    def test_stiff_reaction(self):
        # Robertson's problem at t = 40: published 0.7158, 9.1855e-6, 0.2842
        f = lambda t, y: [-.04 * y[0] + 1e4 * y[1] * y[2], .04 * y[0] - 1e4 * y[1] * y[2] - 3e7 * y[1] ** 2, 3e7 * y[1] ** 2]
        p = s.solve(f, [1, 0, 0], 40, stiff=True, rtol=1e-5, atol=[1e-8, 1e-12, 1e-8])
        self.assertAlmostEqual(p.y[-1][0], .7158, delta=2e-4)
        self.assertAlmostEqual(p.y[-1][1] * 1e6, 9.1855, delta=5e-3)
        self.assertAlmostEqual(sum(p.y[-1]), 1, delta=1e-6)
        self.assertLess(len(p.t), 2000)

    def test_starts_from_zero_and_small_amounts(self):
        for stiff in (False, True):
            self.assertAlmostEqual(s.solve(lambda t, y: [1.0], [0], 2, stiff=stiff).y[-1][0], 2, delta=1e-9)
            self.assertAlmostEqual(s.solve(lambda t, y: [1 - y[0]], [0], 10, stiff=stiff).y[-1][0], 1 - math.exp(-10), delta=1e-5)
            self.assertAlmostEqual(s.solve(lambda t, y: [y[1], 7 * 6 * t ** 5], [0, 0], 2, stiff=stiff).y[-1][0] / 128, 1, delta=1e-4)      # t^7
            for start in (1e-9, 1e-30, 1e20):
                self.assertAlmostEqual(s.solve(lambda t, y: [-y[0]], [start], 10, stiff=stiff).y[-1][0] / start / math.exp(-10), 1, delta=2e-3)
        self.assertEqual(s.solve(lambda t, y: [0, -y[1]], [0, 1], 5).y[-1][0], 0)
        late = s.solve(lambda t, y: [1.0 if t > 5 else 0.0], [0], 10, max_step=1)
        self.assertAlmostEqual(late.y[-1][0], 5, delta=1e-4)

    def test_hard_starts(self):
        for stiff in (False, True):
            self.assertAlmostEqual(s.solve(lambda t, y: [1 / (y[0] + 1e-3)], [0.0], 1e6, stiff=stiff).y[-1][0], 1414.2126, delta=.02)
            self.assertAlmostEqual(s.solve(lambda t, y: [1e6 * math.exp(-1e6 * t)], [0.0], 10, stiff=stiff).y[-1][0], 1, delta=1e-4)
            self.assertAlmostEqual(s.solve(lambda t, y: [1.0], [.1 + .2 - .3], 100, stiff=stiff).y[-1][0], 100, delta=1e-6)
            self.assertAlmostEqual(s.solve(lambda t, y: [1.0], [0.0], 1.7e9 + 5, t0=1.7e9, stiff=stiff).y[-1][0], 5, delta=1e-5)
            try:                                                     # right or refused, never wrong
                self.assertAlmostEqual(s.solve(lambda t, y: [1 / (y[0] + 1e-9)], [0.0], 1e6, stiff=stiff).y[-1][0], 1414.2136, delta=.02)
            except ValueError:
                pass

    def test_at_rest_it_stays_at_rest_quickly(self):
        car = lambda t, y: [y[1], (-15000 * (y[0] - y[2]) - 1500 * (y[1] - y[3])) / 300 - 9.81, y[3], (15000 * (y[0] - y[2]) + 1500 * (y[1] - y[3]) - 2e5 * y[2]) / 40 - 9.81]
        low = -340 * 9.81 / 2e5
        for f, y in ((lambda t, y: [y[1], 9.81 - 97 / 1.3 * y[0]], [9.81 * 1.3 / 97, 0.0]), (car, [low - 300 * 9.81 / 15000, 0.0, low, 0.0])):
            for stiff in (False, True):
                p = s.solve(f, y, 100, stiff=stiff)
                self.assertLess(len(p.t), 20000)
                self.assertLess(max(abs(a - b) for a, b in zip(p.y[-1], y)), 1e-9)

    def test_floors_at_any_height_and_regular_pulses(self):
        for floor in (0, 100, 1e4, 6371000):
            for bounce in (0, .5, .8):
                with self.assertRaisesRegex(ValueError, "comes to rest"):
                    s.solve(lambda t, y: [y[1], -9.81], [floor + 1, 0], 20, events=[s.Event("floor", lambda t, y: y[0] - floor, -1, then=lambda t, y: [y[0], -bounce * y[1]], wall=bounce == 0)])
        p = s.solve(lambda t, y: [1e-9], [1], 6e7, max_step=6e5, events=[s.Event("start", lambda t, y: t - 1e6, then=lambda t, y: y), s.Event("mode", lambda t, y: y[0] - 1.03, 1, then=lambda t, y: y)])
        self.assertEqual([e[1] for e in p.events], ["start", "mode"])
        valve = [0]

        def shut(t, y):
            valve[0] += 1
            return y
        p = s.solve(lambda t, y: [1.0], [0], 6e7, max_step=1e6, events=[s.Event("valve", lambda t, y: 1e3 + .5 * valve[0] - t if valve[0] < 6 else 1, -1, then=shut)])
        self.assertEqual(valve[0], 6)

    def test_events_that_only_look_like_a_ball(self):
        train = s.solve(lambda t, y: [y[1], .5], [0., 20.], 100, events=[s.Event("station", lambda t, y: y[0] - 1000, 1, then=lambda t, y: [y[0], 0.])])
        self.assertAlmostEqual(train.y[-1][0], 1000 + .25 * (100 - (math.sqrt(1400) - 20) / .5) ** 2, delta=1e-3)
        fill = s.solve(lambda t, y: [y[1], 0.], [0., 20.], 194, events=[s.Event("80", lambda t, y: y[0] - 80, 1, then=lambda t, y: [y[0], .01])])
        self.assertAlmostEqual(fill.y[-1][0], 81.9, delta=1e-6)
        turn = 2 * math.pi
        wheel = s.solve(lambda t, y: [y[1], 1. if t < 20 else -.01 * y[1]], [0., 0.], 2e5, events=[s.Event("turn", lambda t, y: y[0] - turn, 1, then=lambda t, y: [y[0] - turn, y[1]])])
        self.assertEqual(len(wheel.events), int((200 + 20 / .01) / turn))

    def test_extremes(self):
        for speed in (1e10, 1e13):
            p = s.solve(lambda t, y: [-speed * (y[0] - math.cos(t)) - math.sin(t)], [1.], 10, stiff=True)
            self.assertLess(max(abs(y[0] - math.cos(t)) for t, y in zip(p.t, p.y)), 1e-5)
        try:                                                         # right or refused, never wrong
            self.assertAlmostEqual(s.solve(lambda t, y: [1e6 * math.exp(-1e6 * (t - 1.7e9))], [0.], 1.7e9 + 10, t0=1.7e9).y[-1][0], 1, delta=.01)
        except ValueError:
            pass
        p = s.solve(lambda t, y: [y[2], y[3], -5e3 * (y[0] - y[1]), 5e3 * (y[0] - y[1])], [.1 + .2, .3, 0., 0.], 100)
        self.assertLess(len(p.t), 40000)
        self.assertAlmostEqual(p.y[-1][0], .3, delta=1e-9)
        n = s.network({"a": {"level": 100}, "b": {"demand": 0}, "c": {"level": 0}}, {"big": ("a", "c", 1e-4, 2), "1": ("a", "b", 1e12, 2), "2": ("b", "c", 1e7, 1)})
        self.assertEqual(n["unsure_levels"], ["b"])
        with self.assertRaises(ValueError):
            s.modes([1, 1], [[1 + 1e14, -1e14], [-1e14, 1e14]])

    def test_a_ball_never_falls_through_the_floor(self):
        for then in (lambda t, y: [y[0], -.5 * y[1]], lambda t, y: [0, -.5 * y[1]]):
            with self.assertRaisesRegex(ValueError, "again and again near t = 1.3"):       # three times the first fall: 3 x 0.4515 s
                s.solve(lambda t, y: [y[1], -9.81], [1, 0], 10, events=[s.Event("floor", lambda t, y: y[0], -1, then=then)])
        rest = lambda t, y: [0, -.5 * y[1] if y[1] < -.01 else 0]
        p = s.solve(lambda t, y: [y[1], -9.81 if y[0] > 0 or y[1] else 0], [1, 0], 10, events=[s.Event("floor", lambda t, y: y[0], -1, then=rest)])
        self.assertAlmostEqual(p.y[-1][0], 0, delta=1e-9)

    def test_a_jump_sets_off_other_events(self):
        for stiff in (False, True):
            p = s.solve(lambda t, y: [1.0], [1.0], 10, stiff=stiff, events=[s.Event("refill", lambda t, y: t - 5, then=lambda t, y: [y[0] + 8]), s.Event("over", lambda t, y: y[0] - 10, 1, stop=True)])
            self.assertEqual(([e[1] for e in p.events], p.stopped), (["refill", "over"], "over"))
            self.assertAlmostEqual(p.t[-1], 5, delta=1e-9)

    def test_between_stiff_steps(self):
        for speed in (1e4, 1e9):
            p = s.solve(lambda t, y: [-speed * (y[0] - math.cos(t)) - math.sin(t)], [1], 3, stiff=True)
            self.assertLess(max(abs(p.at(i / 100)[0] - math.cos(i / 100)) for i in range(301)), 1e-4)

    def test_refuses_what_it_cannot_follow(self):
        for f, y, end, more in ((lambda t, y: [y[0] ** 2], [1], 2, {}), (lambda t, y: [math.nan], [1], 1, {}), (lambda t, y: [1], [1, 2], 1, {}), (lambda t, y: [0], [math.nan], 1, {}),
                                (lambda t, y: [0], [1], 0, {}), (lambda t, y: [-1e7 * y[0]], [1], 100, {"max_steps": 2000}), (lambda t, y: [1 / (1 - t)], [0], 1.5, {}),
                                (lambda t, y: ["1"], [1], 1, {}), (lambda t, y: None, [1], 1, {}), (lambda t, y: [1], 1, 1, {}), (lambda t, y: [1], None, 1, {})):
            with self.assertRaises(ValueError):
                s.solve(f, y, end, **more)
        with self.assertRaises(ValueError):
            s.solve(lambda t, y: [1], [0], 1).at(1.1)


class Queues(unittest.TestCase):
    @staticmethod
    def line(seed, places, load, until=4000):
        sim = s.Sim(seed)
        desk = s.Station(sim, "desk", places)

        def job():
            yield desk
            yield sim.random.expovariate(1)
            desk.leave()

        def arrivals():
            while True:
                yield sim.random.expovariate(load * places)
                sim.start(job())
        sim.start(arrivals())
        return sim.run(until, warm_up=400), desk.figures()

    def test_known_waiting_times(self):
        # M/M/1: load/(1-load); M/M/3 at 80%: Erlang C 0.6472 / 0.6
        for places, load, wait in ((1, .7, .7 / .3), (3, .8, .6472 / .6)):
            r = s.replicate(lambda seed: self.line(seed, places, load)[1]["mean_wait"], runs=16)
            self.assertAlmostEqual(r["mean"], wait, delta=.12 * wait)
            self.assertLess(r["low"], r["high"])
        f = self.line(5, 3, .8)[1]
        self.assertAlmostEqual(f["in_use"], .8, delta=.05)
        self.assertAlmostEqual(f["mean_line"], 2.4 * f["mean_wait"], delta=.1 * f["mean_line"])     # Little's law

    def test_same_seed_same_run_and_refusals(self):
        self.assertEqual(self.line(7, 2, .8, 900)[1], self.line(7, 2, .8, 900)[1])
        self.assertNotEqual(self.line(7, 2, .8, 900)[1], self.line(8, 2, .8, 900)[1])
        with self.assertRaises(ValueError):
            s.Sim().run(50).run(100, warm_up=40)
        sim = s.Sim()
        desk = s.Station(sim, "desk")
        for bad in (lambda: desk.leave(), lambda: sim.at(-1, print), lambda: s.Station(sim, "x", 0), lambda: sim.run(5).stations[0].figures()):
            with self.assertRaises(ValueError):
                bad()

        def endless():
            while True:
                yield 0
        sim.start(endless())
        with self.assertRaises(ValueError):
            sim.run(10, most=1000)


class FlowAndFields(unittest.TestCase):
    def test_two_pipes_side_by_side(self):
        # same loss in both: q1/q2 = sqrt(r2/r1) = 2, and together 9
        n = s.network({"in": {"level": 100}, "out": {"demand": 9}}, {"a": ("in", "out", 1, 2), "b": ("in", "out", 4, 2)})
        self.assertAlmostEqual(n["flow"]["a"], 6, delta=1e-6)
        self.assertAlmostEqual(n["flow"]["b"], 3, delta=1e-6)
        self.assertAlmostEqual(n["level"]["out"], 64, delta=1e-5)

    def test_bridge_circuit_and_an_idle_link(self):
        # balanced bridge: nothing flows through the middle, also with squared losses
        for power in (1, 2):
            n = s.network({"p": {"level": 12}, "m": {"level": 0}, "a": {"demand": 0}, "b": {"demand": 0}},
                          {"pa": ("p", "a", 2, power), "pb": ("p", "b", 4, power), "am": ("a", "m", 1, power), "bm": ("b", "m", 2, power), "ab": ("a", "b", 5, power)})
            self.assertAlmostEqual(n["level"]["a"], 4, delta=1e-4)
            self.assertAlmostEqual(n["flow"]["ab"], 0, delta=1e-3)
            self.assertLess(n["imbalance"], 1e-6)

    def test_small_flow_beside_a_large_one_and_none_at_all(self):
        n = s.network({"a": {"level": 1e6}, "b": {"level": 0}, "c": {"demand": 1e-6}, "d": {"demand": .01}}, {"big": ("a", "b", 1, 2), "tiny": ("a", "c", 1, 2), "small": ("a", "d", 1, 2)})
        self.assertAlmostEqual(n["reliable_above"], .001, delta=1e-9)
        self.assertLess(n["imbalance"], n["reliable_above"])
        self.assertEqual(n["unsure_levels"], [])
        self.assertAlmostEqual(n["flow"]["small"], .01, delta=1e-5)
        self.assertEqual(s.network({"a": {"level": 5}, "b": {"level": 5}}, {"x": ("a", "b", 2, 2)})["flow"]["x"], 0)

    def test_random_networks(self):
        import random
        for seed in range(150):
            g = random.Random(seed)
            n, wide = g.randint(3, 8), seed % 2
            nodes = {i: {"demand": g.choice([0, 0, round(g.uniform(-2, 5), 2)])} for i in range(n)}
            nodes[0] = {"level": 50}
            if seed % 3 == 0:
                nodes[1] = {"level": 30}
            size = lambda: 10 ** (g.uniform(-3, 6) if wide else g.uniform(-1, 2))
            links = {f"t{i}": (g.randrange(i), i, size(), g.choice([1, 1.85, 2, 3] if wide else [1.85, 2])) for i in range(1, n)}
            for i in range(g.randint(1, 5)):
                a, b = g.sample(range(n), 2)
                links[f"x{i}"] = (a, b, size(), g.choice([1, 1.85, 2, 3] if wide else [1.85, 2]))
            r = s.network(nodes, links)
            top = max(map(abs, r["flow"].values()))
            self.assertLessEqual(r["imbalance"], max(r["reliable_above"], 1e-9), seed)
            for k, (a, b, res, e) in links.items():                   # the loss along every link explains its flow
                d = r["level"][a] - r["level"][b]
                self.assertAlmostEqual(math.copysign((abs(d) / res) ** (1 / e), d), r["flow"][k], delta=max(2 * r["reliable_above"], (1e-12 * max(map(abs, r["level"].values())) / res) ** (1 / e)), msg=f"{seed} {k}")
            self.assertLess(r["reliable_above"], 2e-4 * top + 1e-12, seed)

    def test_a_tiny_leak_is_not_zero(self):
        r = s.network({"a": {"level": 230}, "b": {"demand": 0}, "c": {"level": 0}}, {"wire": ("a", "b", 1e-3, 1), "leak": ("b", "c", 1e11, 1)})
        self.assertAlmostEqual(r["flow"]["leak"] / 2.3e-9, 1, delta=1e-6)
        r = s.network({"a": {"level": 10}, "b": {"demand": 0}, "c": {"level": 0}}, {"x": ("a", "b", 1, 2), "y": ("b", "c", 1e26, 2)})
        self.assertAlmostEqual(r["level"]["b"], 10, delta=1e-6)

    def test_network_refusals(self):
        for nodes, links in ((None, {}), ({"a": {"level": 1, "demand": 2}, "b": {"demand": 1}}, {"x": ("a", "b", 1, 2)}), ({"a": {"demand": 1}}, {}), ({"a": {"level": 1}, "b": {"demand": 1}}, {}), ({"a": {"level": 1}, "b": {}}, {"x": ("a", "b", 1, 2)}), ({"a": {"level": 1}, "b": {"demand": 1}}, {"x": ("a", "b", -1, 2)})):
            with self.assertRaises(ValueError):
                s.network(nodes, links)

    def test_heat_enters_a_thick_wall(self):
        # half-space with a fixed surface: erfc(x / (2 sqrt(D t)))
        def middle(dx):
            r = s.spread([0.0] * round(1 / dx), dx, dx / 2, round(.02 / (dx / 2)) or 1, 1.0, left=1.0)
            u, i = r["rows"][-1][1], round(.2 / dx)
            return (u[i - 1] + u[i]) / 2
        r = s.converged(middle, .01, .02)
        self.assertAlmostEqual(r["value"], math.erfc(.2 / (2 * math.sqrt(.02))), delta=.015)

    def test_nothing_is_lost(self):
        start = [0.0] * 40
        start[10] = 5
        r = s.spread(start, .1, .05, 200, .02, speed=.3, decay=.1, source=[.01] * 40, left=.5, right=0.0)
        now = sum(r["rows"][-1][1]) * .1
        self.assertAlmostEqual(now, .5 + r["in_left"] - r["out_right"] - r["decayed"] + r["added"], delta=1e-9)
        closed = s.spread(start, .1, 100, 5, .02, speed=-.3)
        self.assertAlmostEqual(sum(closed["rows"][-1][1]), 5, delta=1e-9)
        self.assertGreaterEqual(min(closed["rows"][-1][1]), 0)

    def test_steady_wall_is_a_straight_line(self):
        u = s.spread([0.0] * 10, .1, 1e6, 3, 1, left=10, right=20)["rows"][-1][1]
        for i, v in enumerate(u):
            self.assertAlmostEqual(v, 10 + 10 * (i + .5) / 10, delta=1e-4)

    def test_modes(self):
        m = s.modes([1, 1], [[2, -1], [-1, 1]])
        for (f, _), want in zip(m, ((3 - math.sqrt(5)) / 2, (3 + math.sqrt(5)) / 2)):
            self.assertAlmostEqual((2 * math.pi * f) ** 2, want, delta=1e-9)
        self.assertAlmostEqual(m[0][1][0], .6180339887, delta=1e-8)
        self.assertEqual(s.modes([1, 2], [[3, -3], [-3, 3]])[0][0], 0)          # free to move as a whole
        self.assertAlmostEqual(s.modes([1, 1], [[1e12, 0], [0, 1]])[0][0], 1 / (2 * math.pi), delta=1e-9)
        for stiff in (1e6, 1e12, 1e13, 1e14, 1e20):
            m = s.modes([1, 1, 1], [[2, -1, 0], [-1, 2, 0], [0, 0, stiff]])
            self.assertEqual([round(2 * math.pi * f, 9) for f, _ in m[:2]], [1, round(math.sqrt(3), 9)])
        k = [[2.0, -1, 0], [-1, 2, -1], [0, -1, 2]]
        self.assertEqual([round((2 * math.pi * f) ** 2, 9) for f, _ in s.modes([1, 1, 1], k)], [round(2 - 2 * math.cos(i * math.pi / 4), 9) for i in (1, 2, 3)])
        for k in ([[1, 2], [0, 1]], [[-1, 0], [0, 1]]):
            with self.assertRaises(ValueError):
                s.modes([1, 1], k)


class Example(unittest.TestCase):
    def test_the_page_shows_what_the_model_calculates(self):
        import importlib.util
        import json
        import re
        folder = os.path.dirname(s.__file__)
        spec = importlib.util.spec_from_file_location("example", os.path.join(folder, "motion-example.py"))
        made = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(made)
        with open(os.path.join(folder, "motion-example.html"), encoding="utf-8") as f:
            shown = json.loads(re.search(r'id="data">(.*?)</script>', f.read(), re.S)[1])
        self.assertEqual(shown, json.loads(json.dumps(made.data())))
        for d in shown.values():
            self.assertAlmostEqual(sum(v or 0 for v in d["field"]), sum(600 - log[0][0] for log in d["tracks"]), delta=8)     # no robot time is lost


class Trust(unittest.TestCase):
    def test_certified_fit(self):
        # NIST Misra1a: 238.94212918, 5.5015643181e-4, errors 2.7070075241, 7.2668688436e-6, squares 0.12455138894
        x = [77.6, 114.9, 141.1, 190.8, 239.9, 289, 332.8, 378.4, 434.8, 477.3, 536.8, 593.1, 689.1, 760]
        y = [10.07, 14.73, 17.94, 23.93, 29.61, 35.18, 40.02, 44.82, 50.76, 55.05, 61.01, 66.40, 75.47, 81.78]
        for guess in ([500, 1e-4], [250, 5e-4]):
            r = s.fit(lambda p, v: p[0] * (1 - math.exp(-p[1] * v)), guess, x, y)
            for got, want in zip(r["parameters"] + r["errors"] + [r["squares"]], (238.94212918, 5.5015643181e-4, 2.7070075241, 7.2668688436e-6, .12455138894)):
                self.assertAlmostEqual(got / want, 1, delta=1e-5)

    def test_fit_when_a_parameter_is_zero_or_huge(self):
        line = lambda p, x: p[0] * x + p[1]
        r = s.fit(line, [1, 1], [-3, -2, -1, 0, 1, 2, 3], [-6.1, -3.9, -2.1, 0, 2.1, 3.9, 6.1])
        self.assertAlmostEqual(r["errors"][1], r["spread"] / math.sqrt(7), delta=1e-8)
        for guess in ([1, 1], [1, 0], [0, 0]):
            r = s.fit(line, guess, list(range(1, 11)), [2 * x for x in range(1, 11)])
            self.assertAlmostEqual(r["parameters"][0], 2, delta=1e-8)
            self.assertAlmostEqual(r["parameters"][1], 0, delta=1e-7)
        r = s.fit(line, [1, 1], [1, 2, 3, 4], [3e12, 5e12, 7e12, 9.1e12])
        self.assertAlmostEqual(r["parameters"][0] / 2.03e12, 1, delta=1e-6)

    def test_fit_refuses_what_the_data_cannot_tell(self):
        x = [1, 2, 3, 4, 5]
        for model in (lambda p, v: p[0] * p[1] * v, lambda p, v: p[0] * v, lambda p, v: math.nan):
            with self.assertRaises(ValueError):
                s.fit(model, [1, 1], x, [2.1, 3.9, 6.2, 7.8, 10.1])

    def test_score(self):
        r = s.score([1, 2, 3], [1.1, 2.1, 3.1], [2, 2, 2])
        self.assertAlmostEqual(r["bias"], .1)
        self.assertAlmostEqual(r["skill"], 1 - .1 / math.sqrt(2 / 3))
        with self.assertRaises(ValueError):
            s.score([1, 2], [1, math.nan], [1, 1])

    def test_converged_refuses_noise_and_large_steps(self):
        self.assertAlmostEqual(s.converged(lambda h: 1 + h * h, .1, .01)["order"], 2, delta=.01)
        for run, allowed in ((lambda h: 1 + h, 1e-9), (lambda h: math.sin(1 / h), 1), (lambda h: 1 / h, 1), (lambda h: {.1: 2, .05: 1}.get(h, 1 - 1e-12), .01), (lambda h: {.1: 2}.get(h, 1), .01)):
            with self.assertRaises(ValueError):
                s.converged(run, .1, allowed)

    def test_sensitivity_of_ishigami(self):
        # a = 7, b = 0.1: alone 0.3139, 0.4424, 0; with others 0.5576, 0.4424, 0.2437
        f = lambda v: math.sin(v["a"]) + 7 * math.sin(v["b"]) ** 2 + .1 * v["c"] ** 4 * math.sin(v["a"])
        r = s.sobol(f, {k: (-math.pi, math.pi) for k in "abc"}, runs=20000)
        for k, alone, both in (("a", .3139, .5576), ("b", .4424, .4424), ("c", 0, .2437)):
            self.assertAlmostEqual(r[k]["alone"], alone, delta=.04)
            self.assertAlmostEqual(r[k]["with_others"], both, delta=.04)
        self.assertEqual([x["input"] for x in s.swing(lambda v: v["a"] + 9 * v["b"], {"a": 1, "b": 1}, {"a": (0, 2), "b": (0, 2)})], ["b", "a"])
        self.assertEqual(s.swing(lambda v: v["a"] ** 2, {"a": 0}, {"a": (-1, 1)})[0]["effect"], 1)


if __name__ == "__main__":
    unittest.main()
