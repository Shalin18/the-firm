"""Hidden tests for demand. Rule numbers are those of the brief."""
import json, os, random, subprocess, sys, tempfile, time, unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
H = os.path.dirname(os.path.abspath(__file__)); W = os.environ["TARGET"]; sys.path.insert(0, H)
from shops import HEAD, PLAN, shop, text


def raw(history, plan):
    with tempfile.TemporaryDirectory() as d:
        for n, x in (("h", history), ("p", plan)):
            with open(f"{d}/{n}.csv", "wb") as f: f.write(x if isinstance(x, bytes) else x.encode())
        return subprocess.run([sys.executable, "demand.py", d + "/h.csv", d + "/p.csv"], cwd=W, capture_output=True, text=True, timeout=120)


def go(history, plan):
    r = raw(history if isinstance(history, (str, bytes)) else text(HEAD, history), plan if isinstance(plan, (str, bytes)) else text(PLAN, plan))
    assert r.returncode == 0, r.stderr[-400:] + r.stdout[-300:]
    return json.loads(r.stdout)


def plain_rule(history):
    """The plain rule of D4, for clean rows in the order of their dates."""
    return {(i, date.fromisoformat(d).weekday()): u for d, i, u, stock, _, _ in history if stock}


class Many:
    """Eight shops, forecast once for all accuracy tests."""
    done = None

    @classmethod
    def get(c):
        if c.done is None:
            made = [shop(100 + n, slips=n >= 4) for n in range(8)]  # the backtest is judged on the first four, where no till mistake hides a small error
            with ThreadPoolExecutor(4) as pool: c.done = [(*m, o) for m, o in zip(made, pool.map(lambda m: go(m[0], m[1]), made))]
        return c.done


class T(unittest.TestCase):
    def test_D01_rows_that_cannot_be_used(s):
        good = [[str(date(2025, 1, 1) + timedelta(n)), "Tea", 10, 1, 0, 0] for n in range(40)]
        bad = ["2025-02-30,Tea,5,1,0,0", "2025-3-1,Tea,5,1,0,0", "2025-03-01,,5,1,0,0", "2025-03-01,Tea,-5,1,0,0", "2025-03-01,Tea,5.5,1,0,0", "2025-03-01,Tea,many,1,0,0", "2025-03-01,Tea,,1,0,0", "2025-03-01,Tea,5,2,0,0", "2025-03-01,Tea,5,1,,0", "2025-03-01,Tea,5,1,0,yes"]
        a = go(text(HEAD, good) + "\n".join(bad) + "\n", [["2025-02-12", "Tea", 0, 0]]); s.assertEqual([x["line"] for x in a["issues"]], list(range(42, 52))); s.assertTrue(all(set(x) == {"line", "reason"} and x["reason"] for x in a["issues"])); s.assertAlmostEqual(a["forecasts"][0]["expected"], 10, delta=1)
    def test_D01_last_of_repeated_rows(s):
        rows = [[str(date(2025, 1, 1) + timedelta(n)), "Tea", u, 1, 0, 0] for u in (90, 10) for n in range(40)]
        a = go(rows, [["2025-02-12", "Tea", 0, 0]]); s.assertEqual([x["line"] for x in a["issues"]], list(range(2, 42))); s.assertAlmostEqual(a["forecasts"][0]["expected"], 10, delta=1)
    def test_D02_empty_shelves_do_not_lower_the_forecast(s):
        r = random.Random(4); rows = [[str(date(2025, 1, 1) + timedelta(n)), "Tea", *((30, 0) if r.random() < .45 else (100 + r.randint(-5, 5), 1)), 0, 0] for n in range(200)]
        a = go(rows, [[str(date(2025, 7, 20) + timedelta(n)), "Tea", 0, 0] for n in range(28)]); m = sum(x["expected"] for x in a["forecasts"]) / 28; s.assertTrue(92 < m < 108, m)
    def test_D03_exact_output(s):
        h, p, _ = shop(1, 3, 120); random.Random(1).shuffle(p); a = go(h, p + [["2030-01-01", "Zebra", 0, 0], ["2030-01-02", "Zebra", 0, 0], ["2030-01-01", "Apple", 0, 0]]); f = a["forecasts"]
        s.assertEqual(set(a), {"forecasts", "backtest", "issues"}); s.assertEqual(set(a["backtest"]), {"model_error", "plain_error", "days", "unknown_items"}); s.assertEqual(a["backtest"]["unknown_items"], ["Apple", "Zebra"])
        s.assertEqual([(x["item"], x["date"]) for x in f], sorted((x[1], x[0]) for x in p)); s.assertTrue(all(set(x) == {"date", "item", "low", "expected", "high"} and 0 <= x["low"] <= x["expected"] <= x["high"] for x in f))
    def test_D04_better_than_the_plain_rule(s):
        mine = theirs = 0
        for h, p, truth, a in Many.get():
            rule = plain_rule([[d, i, truth[d, i], *x] for d, i, _, *x in h])
            for x in a["forecasts"]: w = truth[x["date"], x["item"]]; mine += abs(x["expected"] - w); theirs += abs(rule[x["item"], date.fromisoformat(x["date"]).weekday()] - w)
        s.assertLessEqual(mine / theirs, .6)
    def test_D04_promotions_and_holidays(s):
        h, p, truth = shop(31, 10, 500, dirty=False); a = {(x["date"], x["item"]): x["expected"] for x in go(h, p)["forecasts"]}
        for col, name in ((2, "promotion"), (3, "holiday")):
            days = [x for x in p if x[col]]; err = sum(abs(a[x[0], x[1]] - truth[x[0], x[1]]) for x in days) / sum(truth[x[0], x[1]] for x in days); s.assertLess(err, .3, name)
    def test_D05_range(s):
        inside = wide = err = n = 0
        for _, _, truth, a in Many.get():
            for x in a["forecasts"]: w = truth[x["date"], x["item"]]; n += 1; inside += x["low"] <= w <= x["high"]; wide += x["high"] - x["low"]; err += abs(x["expected"] - w)
        s.assertTrue(.68 <= inside / n <= .92, inside / n); s.assertLessEqual(wide / err, 4)
    def test_D06_plain_error(s):
        for h, _, _, a in Many.get()[:4]:
            end = date.fromisoformat(max(x[0] for x in h)); start = str(end - timedelta(27)); rule = plain_rule([x for x in h if x[0] < start]); e = [abs(rule[x[1], date.fromisoformat(x[0]).weekday()] - x[2]) for x in h if x[0] >= start and x[3]]
            s.assertEqual(a["backtest"]["days"], len(e)); s.assertAlmostEqual(a["backtest"]["plain_error"], sum(e) / len(e), delta=.02)
    def test_D06_the_backtest_is_honest(s):
        """The program is run without the last 28 days. Its real error must be the one it reported."""
        for h, _, _, a in Many.get()[:4]:
            start = str(date.fromisoformat(max(x[0] for x in h)) - timedelta(27)); late = [x for x in h if x[0] >= start and x[3]]
            f = {(x["date"], x["item"]): x["expected"] for x in go([x for x in h if x[0] < start], [[x[0], x[1], x[4], x[5]] for x in late])["forecasts"]}; real = sum(abs(f[x[0], x[1]] - x[2]) for x in late) / len(late)
            s.assertAlmostEqual(a["backtest"]["model_error"], real, delta=.01 * real + .02)
    def test_D06_nothing_to_test_on(s):
        a = go([[str(date(2025, 1, 1) + timedelta(n)), "Tea", 10, 1, 0, 0] for n in range(20)], [["2025-02-12", "Tea", 0, 0]])["backtest"]; s.assertEqual(a, {"model_error": None, "plain_error": None, "days": 0, "unknown_items": []})
    def test_D07_short_history(s):
        a = go([["2025-01-06", "One", 40, 1, 0, 0], ["2025-01-06", "Never", 12, 0, 0, 0], ["2025-01-07", "Never", 12, 0, 0, 0]] + [[f"2025-01-{n:02}", "Ten", 20, 1, 0, 0] for n in range(1, 11)], [[f"2025-01-{n}", i, 0, 0] for n in range(20, 27) for i in ("One", "Never", "Ten")])
        s.assertEqual(len(a["forecasts"]), 21)
        for x in a["forecasts"]: want = {"One": 40, "Never": 12, "Ten": 20}[x["item"]]; s.assertTrue(.6 * want <= x["expected"] <= 1.6 * want, x)
    def test_D08_same_output(s):
        h, p, _ = shop(8, 4, 200); a = raw(text(HEAD, h), text(PLAN, p)).stdout; s.assertEqual(a, raw(text(HEAD, h), text(PLAN, p)).stdout); r = random.Random(2); r.shuffle(h); r.shuffle(p); b = raw(text(HEAD, h), text(PLAN, p)).stdout; s.assertEqual(json.loads(a), json.loads(b))
    def test_D08_columns_in_any_order(s):
        h, p, _ = shop(9, 2, 100); a = go(h, p); b = go(b"\xef\xbb\xbf" + ("holiday,units,item,extra,date,promo,in_stock\n" + "".join(f"{x[5]},{x[2]},{x[1]},?,{x[0]},{x[4]},{x[3]}\n" for x in h)).encode(), "item,holiday,date,promo\n" + "".join(f"{x[1]},{x[3]},{x[0]},{x[2]}\n" for x in p)); s.assertEqual(a, b)
    def test_D09_wrong_input(s):
        h, p = HEAD + "2025-01-01,Tea,5,1,0,0\n", PLAN + "2025-02-01,Tea,0,0\n"
        for a, b in ((h.replace("units", "count"), p), (h, p.replace("promo", "offer")), (h, p.replace("02-01", "02-31")), (h, p.replace("Tea", "")), (h, p.replace("Tea,0", "Tea,2")), (h, p + "2025-02-01,Tea,1,0\n"), (h.encode() + b"\xff\xfe\n", p), ("", p)):
            with s.subTest(b[-40:]): r = raw(a, b); s.assertEqual(r.returncode, 2, r.stdout[:200]); s.assertEqual(set(json.loads(r.stdout)), {"error"}); s.assertNotIn("Traceback", r.stderr)
        r = subprocess.run([sys.executable, "demand.py", "/no.csv", "/no.csv"], cwd=W, capture_output=True, text=True); s.assertEqual(r.returncode, 2); s.assertIn("error", json.loads(r.stdout))
    def test_D10_two_hundred_items(s): h, p, _ = shop(12, 200, 730); t = time.time(); s.assertEqual(len(go(h, p)["forecasts"]), 5600); s.assertLess(time.time() - t, 60)


if __name__ == "__main__": unittest.main()
