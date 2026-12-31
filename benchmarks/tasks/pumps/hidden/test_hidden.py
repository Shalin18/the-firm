"""Hidden tests for pumps. Rule numbers are those of the brief. Expected values come from the reference, published values and direct formulas."""
import copy, json, math, os, random, shutil, subprocess, sys, tempfile, unittest
from concurrent.futures import ThreadPoolExecutor
H = os.path.dirname(os.path.abspath(__file__)); W = os.environ["TARGET"]; sys.path.insert(0, H); import reference as R
R.water_table = lambda f=R.water_table: TABLE
TABLE = [tuple(map(float, x.split(","))) for x in open(H + "/../brief/water.csv").read().split("\n")[1:] if x]; EX, MIDDLE = (json.loads(open(H + x).read()) for x in ("/../brief/site.example.json", "/middle.json")); G = 9.80665
NUM = ("flow_m3h", "head_m", "npsh_margin_m", "shaft_kw", "motor_kw")


def raw(text):
    with tempfile.TemporaryDirectory() as d:
        with open(d + "/s.json", "w") as f: f.write(text)
        return subprocess.run([sys.executable, os.path.join(W, "pumps.py"), d + "/s.json"], cwd=d, capture_output=True, text=True, timeout=60)


def mk(suction={}, discharge={}, **k):
    d = copy.deepcopy(EX); d.update(k)
    for n, x in (("suction", suction), ("discharge", discharge)): d[n].update(x)
    return d


def flat(q, head=30., eff=.7, need=1.):
    """A pump that only meets the system at one flow: its head falls steeply around q."""
    return {"name": "X", "curve": [[max(0, q - 1e-6), 1000, eff, need], [q + 1e-6, 0, eff, need]]}


class T(unittest.TestCase):
    maxDiff = 1500

    def out(s, d): r = raw(json.dumps(d)); s.assertEqual(r.returncode, 0, r.stderr[-300:] + r.stdout[-300:]); return json.loads(r.stdout)

    def near(s, a, b, name=""):
        if b is None: return s.assertIsNone(a, name)
        s.assertIsInstance(a, (int, float), name); s.assertAlmostEqual(a, b, delta=max(.005, .005 * abs(b)), msg=name)

    def same(s, d, *only):
        a, b = s.out(d), R.solve(d); s.assertEqual([x["name"] for x in a["pumps"]], [x["name"] for x in b["pumps"]])
        for x, y in zip(a["pumps"], b["pumps"]):
            for k in y:
                if only and k not in only: continue
                s.near(x[k], y[k], f"{y['name']} {k}") if k in NUM else s.assertEqual(x[k], y[k], f"{y['name']} {k}")
        if not only: s.assertEqual((a["chosen"], a["warnings"]), (b["chosen"], b["warnings"]))
        return a, b

    def margin(s, q=0, t=20, need=0, **k):
        return s.out(mk(t_min_c=t, t_max_c=t, pumps=[flat(q, need=need)], **k))["pumps"][0]["npsh_margin_m"]

    def loss(s, q, l, d, r, t, k=0):
        """The loss of the suction pipe, seen as the margin that a long pipe takes away. No reference code involved."""
        a, b = (s.margin(q, t, surface_pressure_kpa=5000, suction={"length_m": x, "diameter_mm": d, "roughness_mm": r, "fittings_k": k}) for x in (1e-6, l)); return a - b

    def test_P01_units(s): s.same(mk(surface_pressure_kpa=120, altitude_m=0), "npsh_margin_m", "flow_m3h")
    def test_P02_water_between_rows(s):
        for t in (15, 87.5): s.same(mk(t_min_c=t, t_max_c=t, surface_pressure_kpa=300, pumps=[EX["pumps"][0]]), "npsh_margin_m", "shaft_kw")
    def test_P03_laminar(s):
        d = .02; v = 2000 * 1.002e-3 / 998.2 / d; q = v * math.pi * d * d / 4 * 3600; s.near(s.loss(q, 900, 20, .8, 20), 32 * 1.002e-3 * v * 900 / (998.2 * G * d * d), "Hagen-Poiseuille at Re 2000, whatever the roughness")
    def test_P03_published_friction_factor(s):
        """Moody chart, Re 100,000 and relative roughness 0.0001: f = 0.0185. Smooth pipe at the same Re: 0.0180."""
        d = .1; v = 1e5 * 1.002e-3 / 998.2 / d; q = v * math.pi * d * d / 4 * 3600
        for rel, f in ((1e-4, .0185), (0, .0180)): s.assertAlmostEqual(s.loss(q, 2000, 100, rel * 100, 20) * 2 * G * d / v / v / 2000, f, delta=.00015)
    def test_P03_between_laminar_and_turbulent(s):
        for re in (2400, 3900):
            d = .05; v = re * 1.002e-3 / 998.2 / d; q = v * math.pi * d * d / 4 * 3600; s.assertAlmostEqual(s.loss(q, 9000, 50, .05, 20) * 2 * G * d / v / v / 9000, R.factor(re, .001), delta=.004 * R.factor(re, .001) + 2e-4)
    def test_P04_fittings(s): v = 40 / 3600 / (math.pi * .1 ** 2 / 4); s.near(s.margin(40, suction={"diameter_mm": 100, "fittings_k": 0}, surface_pressure_kpa=100) - s.margin(40, suction={"diameter_mm": 100, "fittings_k": 8}, surface_pressure_kpa=100), 8 * v * v / 2 / G)
    def test_P05_system(s): s.same(mk(static_head_m=33.), "flow_m3h", "head_m"); s.same(mk(static_head_m=-5.), "flow_m3h", "head_m")
    def test_P06_largest_of_several(s):
        p = {"name": "Hump", "curve": [[0, 27, .3, 1], [15, 40, .5, 1], [35, 30, .7, 1.5], [36, 45, .7, 1.5], [60, 25, .6, 2]]}; a, b = s.same(mk(pumps=[p]), "flow_m3h", "head_m"); s.assertGreater(b["pumps"][0]["flow_m3h"], 36)
    def test_P06_no_duty_point(s):
        a, _ = s.same(mk(static_head_m=70.)); s.assertEqual(a["pumps"][0]["reasons"], ["no duty point"]); s.assertIsNone(a["chosen"]); a, _ = s.same(mk(static_head_m=0., discharge={"length_m": 1, "diameter_mm": 400}, suction={"diameter_mm": 400})); s.assertEqual(a["pumps"][2]["reasons"], ["no duty point"])
    def test_P07_published_air_pressure(s):
        """International Standard Atmosphere: 89,875 Pa at 1000 m, 70,109 Pa at 3000 m, 54,020 Pa at 5000 m."""
        for h, p in ((0, 101325), (1000, 89875), (3000, 70109), (5000, 54020)): s.assertAlmostEqual(s.margin(altitude_m=h), (p - 2339.3) / 998.2 / G - 2.5, delta=.015, msg=h)
    def test_P08_npsh(s): s.assertAlmostEqual(s.margin(altitude_m=0, suction_level_m=3, need=2, surface_pressure_kpa=50), (101325 + 50000 - 2339.3) / 998.2 / G + 3 - 2, delta=.02)
    def test_P09_hottest_day_decides_suction(s):
        cold, hot = (s.out(mk(t_min_c=5, t_max_c=t, suction_level_m=-4.))["pumps"][0] for t in (6, 75)); s.assertNotIn("suction", cold["reasons"]); s.assertIn("suction", hot["reasons"]); s.same(mk(t_min_c=5, t_max_c=75))
    def test_P09_coldest_day_decides_flow(s): a, b = s.same(mk(t_min_c=1, t_max_c=60, discharge={"roughness_mm": 0}), "flow_m3h", "shaft_kw", "head_m"); s.assertLess(a["pumps"][0]["flow_m3h"], s.out(mk(t_min_c=60, t_max_c=60, discharge={"roughness_mm": 0}))["pumps"][0]["flow_m3h"] - .3)
    def test_P09_the_worst_can_be_in_the_middle(s): d = MIDDLE; w = R.solve(d)["pumps"][0]["shaft_kw"]; ends = max(R.solve({**d, "t_min_c": t, "t_max_c": t})["pumps"][0]["shaft_kw"] for t in (d["t_min_c"], d["t_max_c"])); s.assertGreater(w, ends * 1.02); s.same(d)
    def test_P10_limits(s):
        base = s.margin(altitude_m=0, need=1); lift = lambda m, need=1: s.out(mk(t_min_c=20, t_max_c=20, altitude_m=0, pumps=[flat(0, need=need)], flow_needed_m3h=0, suction_level_m=-2.5 - base + (need - 1) + m))["pumps"][0]["reasons"]
        s.assertEqual([lift(.52), lift(.48), lift(.6, 8), lift(.85, 8)], [[], ["suction"], ["suction"], []])
    def test_P11_enough_water(s): f = s.out(mk())["pumps"][0]["flow_m3h"]; s.assertEqual([("flow" in s.out(mk(flow_needed_m3h=f * k))["pumps"][0]["reasons"]) for k in (.98, 1.02)], [False, True])
    def test_P12_motor(s):
        s.same(mk(), "shaft_kw", "motor_kw"); big = [{"name": "Big", "curve": [[0, 90, .5, 1], [900, 60, .7, 2]]}]; a, _ = s.same(mk(pumps=big, static_head_m=60., surface_pressure_kpa=400, suction={"diameter_mm": 400}, discharge={"diameter_mm": 400, "length_m": 50}), "motor_kw", "reasons"); s.assertEqual(a["pumps"][0]["reasons"], ["motor"])
    def test_P13_missing_roughness_is_the_worse_one(s):
        for m in ("steel", "cast_iron"):
            d = mk(); d["suction"] = {"length_m": 40, "diameter_mm": 125, "material": m, "fittings_k": 2}; d["discharge"]["material"] = m; a, _ = s.same(d); s.assertEqual(a["warnings"], ["roughness assumed: suction", "roughness assumed: discharge"])
        a, _ = s.same(mk(discharge={"roughness_mm": .2})); s.assertEqual(a["warnings"], [])
    def test_P14_choice(s): a, b = s.same(mk()); s.assertIsNotNone(b["chosen"]); d = mk(); d["pumps"] = [{**d["pumps"][1], "name": n} for n in ("Second", "First")]; s.assertEqual(s.out(d)["chosen"], "Second")
    def test_P15_exact_fields(s): a = s.out(mk()); s.assertEqual(set(a), {"pumps", "chosen", "warnings"}); [s.assertEqual(set(x), {"name", "fits", "reasons", *NUM}) for x in a["pumps"]]; s.assertEqual([x["name"] for x in a["pumps"]], ["A-32", "B-40", "C-25"])
    def test_P16_refuses(s):
        c = [[0, 50, .5, 1], [50, 20, .7, 2]]; bad = ["", "[]", "{}", json.dumps(mk()).replace("1450", "NaN"), json.dumps(mk()).replace("1450", '"1450"'), json.dumps(mk()).replace("1450", "true")]
        bad += [json.dumps(mk(**k)) for k in (dict(t_max_c=91), dict(t_min_c=-1), dict(t_min_c=39), dict(altitude_m=5001), dict(altitude_m=-401), dict(surface_pressure_kpa=-95), dict(flow_needed_m3h=-1), dict(pumps=[]), dict(pumps=None), dict(suction={"diameter_mm": 0}), dict(suction={"length_m": 0}), dict(suction={"fittings_k": -1}), dict(suction={"roughness_mm": -.1}), dict(suction={"roughness_mm": 7}), dict(discharge={"material": "wood"}), dict(discharge={"material": None}))]
        for e in (c[:1], c[::-1], [[0, 50, 0, 1], c[1]], [[0, 50, 70, 1], c[1]], [[0, -5, .5, 1], c[1]], [[-1, 50, .5, 1], c[1]], [[0, 50, .5, -1], c[1]], [[0, 50, .5], c[1]], [c[0], [0, 40, .5, 1]]): bad.append(json.dumps(mk(pumps=[{"name": "X", "curve": e}])))
        bad.append(json.dumps(mk(pumps=[{"name": "X", "curve": c}] * 2)))
        for k in EX: d = mk(); del d[k]; bad.append(json.dumps(d))
        for k in ("length_m", "diameter_mm", "fittings_k"): d = mk(); del d["suction"][k]; bad.append(json.dumps(d))
        with ThreadPoolExecutor(4) as pool: got = list(pool.map(raw, bad))
        for t, r in zip(bad, got):
            with s.subTest(t[-90:]): s.assertEqual(r.returncode, 2, r.stdout[:200]); s.assertEqual(set(json.loads(r.stdout)), {"error"}); s.assertNotIn("Traceback", r.stderr)
    def test_all_rules_together(s):
        for n in range(10):
            r = random.Random(n); u = r.uniform; d = mk(t_min_c=round(u(0, 40), 1), t_max_c=round(u(40, 90), 1), altitude_m=u(-300, 4000), surface_pressure_kpa=u(0, 150), suction_level_m=u(-3, 5), static_head_m=u(5, 40), flow_needed_m3h=u(10, 50), suction={"length_m": u(2, 60), "diameter_mm": u(80, 200)}, discharge={"length_m": u(20, 2000), "diameter_mm": u(70, 200), "material": r.choice(["steel", "plastic", "cast_iron"])})
            with s.subTest(n): s.same(d)


if __name__ == "__main__": unittest.main()
