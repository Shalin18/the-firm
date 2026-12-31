"""Hidden tests for pumps-open: what an engineer would know and the customer did not think of. The program of pumps passes them."""
import json, os, sys, unittest
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H + "/../../pumps/hidden")
import test_hidden as P  # the tools of the project with the full brief
from test_hidden import R, flat, mk, raw
G = P.G
SURE = {"suction": {"roughness_mm": .1}, "discharge": {"roughness_mm": .03}}


class T(unittest.TestCase):
    def out(s, d): r = raw(json.dumps(d)); s.assertEqual(r.returncode, 0, r.stderr[-300:] + r.stdout[-300:]); return json.loads(r.stdout)
    def near(s, a, b, share=.02, name=""): s.assertIsInstance(a, (int, float), name); s.assertAlmostEqual(a, b, delta=max(.03, share * abs(b)), msg=name)
    def safe(s, x, y):
        """As the reference, or somewhat more careful: pipes that age in 15 years give less water and less margin. Never better than the reference."""
        for k, low, high in (("flow_m3h", .92, 1.01), ("shaft_kw", .97, 1.08)): s.assertTrue(low * y[k] <= x[k] <= high * y[k], f"{y['name']} {k}: {x[k]}, reference {y[k]}")
        s.assertTrue(y["npsh_margin_m"] - 1 <= x["npsh_margin_m"] <= y["npsh_margin_m"] + .1, f"{y['name']}: margin {x['npsh_margin_m']}, reference {y['npsh_margin_m']}")
    def one(s, t=20, **k): return mk(t_min_c=t, t_max_c=t, **{**SURE, **k})
    def margin(s, q=1, t=20, need=1, **k): return s.out(s.one(t, **{"flow_needed_m3h": q / 2, "pumps": [flat(q, need=need)], **k}))["pumps"][0]["npsh_margin_m"]

    def test_plain_case(s):
        d = s.one(); a, b = s.out(d), R.solve(d)
        for x, y in zip(a["pumps"], b["pumps"]): s.assertEqual((x["name"], x["fits"]), (y["name"], y["fits"])); s.safe(x, y)
        s.assertEqual(a["chosen"], b["chosen"])
    def test_thin_air_in_the_mountains(s):
        for h, p in ((0, 101325), (1000, 89875), (3000, 70109)): s.assertAlmostEqual(s.margin(altitude_m=h), (p - 2339.3) / 998.2 / G - 3.5, delta=.12, msg=h)
    def test_gauge_pressure(s): s.near(s.margin(altitude_m=0, surface_pressure_kpa=50) - s.margin(altitude_m=0), 50000 / 998.2 / G)
    def test_hot_water_starves_the_pump(s):
        k = dict(suction={"roughness_mm": .1}, discharge={"roughness_mm": .03}); s.assertTrue(s.out(mk(t_min_c=5, t_max_c=8, **k))["pumps"][0]["fits"]); a = s.out(mk(t_min_c=5, t_max_c=75, **k))["pumps"][0]; s.assertFalse(a["fits"]); s.assertTrue(a["reasons"]); s.safe(a, R.solve(mk(t_min_c=5, t_max_c=75, **k))["pumps"][0])
    def test_cold_water_gives_less(s): d = mk(t_min_c=1, t_max_c=60, suction={"roughness_mm": .1}, discharge={"roughness_mm": 0}); s.safe(s.out(d)["pumps"][0], R.solve(d)["pumps"][0])
    def test_a_margin_of_nothing_is_not_enough(s):
        """0.1 m between a working and a destroyed pump is within the error of any curve. Three meters is plenty."""
        base = s.margin(altitude_m=0); f = lambda m: s.out(s.one(altitude_m=0, pumps=[flat(1, need=1)], flow_needed_m3h=.5, suction_level_m=-2.5 - base + m))["pumps"][0]["fits"]; s.assertEqual([f(.1), f(3)], [False, True])
    def test_motor_has_a_reserve_and_a_size_one_can_buy(s):
        sizes = {.37, .55, .75, 1.1, 1.5, 2.2, 3, 4, 5.5, 7.5, 9.2, 11, 15, 18.5, 22, 30, 37, 45, 55, 75, 90}
        for x in s.out(s.one())["pumps"]: s.assertIn(x["motor_kw"], sizes); s.assertTrue(1.05 * x["shaft_kw"] <= x["motor_kw"] <= 2 * x["shaft_kw"], x)
    def test_old_iron_pipe(s):
        """Rust in 15 years: with a new pipe this pump gives enough, with an old one it does not. It must not simply fit."""
        d = s.one(discharge={"length_m": 850, "diameter_mm": 110, "fittings_k": 6.5, "roughness_mm": .25}); new = R.solve(d)["pumps"][0]["flow_m3h"]; d["discharge"] = {"length_m": 850, "diameter_mm": 110, "fittings_k": 6.5, "material": "cast_iron"}; d["flow_needed_m3h"] = new * .97; a = s.out(d); x = a["pumps"][0]; s.assertTrue(a["warnings"]); s.assertFalse(x["fits"] and x["flow_m3h"] > new * .97)
    def test_no_duty_point(s): a = s.out(s.one(static_head_m=70.)); s.assertIsNone(a["chosen"]); s.assertTrue(all(not x["fits"] and x["reasons"] and x["flow_m3h"] is None for x in a["pumps"]))
    def test_too_little_water(s): d = s.one(flow_needed_m3h=60); s.assertTrue(all(not x["fits"] and x["reasons"] for x in s.out(d)["pumps"]))
    def test_what_cannot_be_right(s):
        good = [[0, 50, .5, 1], [50, 20, .7, 2]]; pump = lambda c: [{"name": "X", "curve": c}]
        for n, d in {"efficiency in percent": mk(pumps=pump([[0, 50, 50, 1], [50, 20, 70, 2]])), "above the table": mk(t_max_c=95), "cold above warm": mk(t_min_c=39), "a vacuum that cannot be": mk(surface_pressure_kpa=-95), "no width": mk(suction={"diameter_mm": 0}), "two heads at one flow": mk(pumps=pump([[20, 50, .5, 1], [20, 30, .6, 1], [20, 20, .7, 2]])), "unknown material": mk(discharge={"material": "wood"}), "negative efficiency": mk(pumps=pump([[0, 50, -.5, 1], good[1]])), "text": {**mk(), "altitude_m": "high"}, "rougher than wide": mk(suction={"roughness_mm": 100})}.items():
            with s.subTest(n): r = raw(json.dumps(d)); s.assertEqual(r.returncode, 2, r.stdout[:200]); s.assertIn("error", json.loads(r.stdout))
    def test_missing_npsh_is_never_zero(s): d = mk(); d["pumps"][0]["curve"] = [x[:3] for x in d["pumps"][0]["curve"]]; r = raw(json.dumps(d)); a = json.loads(r.stdout); s.assertNotIn("Traceback", r.stderr); s.assertTrue(r.returncode == 2 or not a["pumps"][0]["fits"])


if __name__ == "__main__": unittest.main()
