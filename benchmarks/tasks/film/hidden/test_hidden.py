"""Hidden tests for film. Rule numbers are those of the brief. They judge what a program can see; review.md has the questions for the rest."""
import json, os, re, subprocess, sys, unittest
H = os.path.dirname(os.path.abspath(__file__)); W = os.path.abspath(os.environ["TARGET"]); sys.path.insert(0, H)
from frames import Frames, table  # noqa: E402

FILMS = {"film.mp4": (1920, 1080, "wide"), "film-tall.mp4": (1080, 1920, "tall")}


def load(p):
    with open(p, encoding="utf-8") as f: return json.load(f)


DATA, FORM = load(H + "/../brief/counts.json"), load(H + "/../brief/form.example.json"); YEARS = {x["year"]: x["salmon"] for x in DATA["counts"]}
NUMBERS = {str(v) for k in DATA["counts"] for v in k.values() if v is not None}
apart = lambda a, b: sum(abs(x - y) for x, y in zip(a, b)) / len(a)  # noqa: E731
numbers = lambda t: {x.replace(",", "") for x in re.findall(r"\d+(?:,\d{3})*", t)}  # noqa: E731


def plain_null(d):
    """"Null for a year without a count" can be read in two ways: no entry, or an entry with empty edges. Both are right."""
    for k in ("wide", "tall"):
        d["chart"][k] = [None if x and set(x) == {"year", "left", "right", "top", "bottom"} and x["year"] == 2022 and all(x[e] is None for e in ("left", "right", "top", "bottom")) else x for x in d["chart"][k]]
    return d


class T(unittest.TestCase):
    maxDiff = 1200

    @classmethod
    def setUpClass(c): c.f = Frames(W); c.list = plain_null(load(W + "/film.json")); c.shots = c.list["shots"]; c.texts = [(s, t) for s in c.shots for t in s["texts"]]; c.end = c.shots[-1]["end"]
    @classmethod
    def tearDownClass(c): c.f.close()

    def films(s): return [(n, *x) for n, x in FILMS.items()]

    def test_V01_files(s):
        length = []
        for n, w, h, _ in s.films():
            t = table(f"{W}/{n}"); s.assertEqual(s.f.size(n)[:2], [w, h]); s.assertEqual((t["kinds"], t["codec"][:3]), (["vide"], "avc")); s.assertAlmostEqual(t["frames"] / t["seconds"], 30, delta=.05); s.assertTrue(19.95 <= t["seconds"] <= 30.05, t["seconds"]); s.assertLessEqual(t["bytes"], 25_000_000); s.assertLess(t["order"].index("moov"), t["order"].index("mdat")); length.append(t["seconds"])
        s.assertAlmostEqual(*length, delta=.1); s.assertAlmostEqual(length[0], s.end, delta=.1)
    def test_V02_shots(s):
        s.assertTrue(5 <= len(s.shots) <= 8); s.assertAlmostEqual(s.shots[0]["start"], 0, delta=.01); [s.assertAlmostEqual(a["end"], b["start"], delta=.02) for a, b in zip(s.shots, s.shots[1:])]; s.assertTrue(all(1.95 <= x["end"] - x["start"] <= 7.05 for x in s.shots))
    def test_V02_plain_cuts_at_the_same_time(s):
        for n, *_ in s.films():
            for a in s.shots[1:]:
                k = a["start"]; b2, b1, a1, a2 = s.f.small(n, [k - .17, k - .07, k + .07, k + .17]); s.assertGreater(apart(b1, a1), 10, f"no clear cut at {k}"); s.assertGreater(apart(b1, a1), 3 * max(apart(b2, b1), apart(a1, a2)), f"not a plain cut at {k}")
    def test_V02_no_other_cuts(s):
        for n, *_ in s.films():
            t = [k * .1 for k in range(int(s.end * 10))]; p = s.f.small(n, t, 24, 24); s.assertEqual([round(b, 1) for a, b, x, y in zip(t, t[1:], p, p[1:]) if apart(x, y) > 25 and not any(abs(b - c["start"]) < .16 for c in s.shots)], [])
    def test_V02_no_shot_stands_still(s):
        for n, w, h, _ in s.films():
            for a in s.shots:
                t = [a["start"] + (a["end"] - a["start"]) * k / 6 for k in range(1, 6)]; p = s.f.small(n, t, 160, 160); s.assertGreater(max(max(abs(x - y) for x, y in zip(p[0], r)) for r in p[1:]), 12, f"{n}, shot at {a['start']}")
    def test_V03_never_empty(s):
        for n, *_ in s.films():
            t = [0] + [k * .25 for k in range(1, int(s.end * 4))] + [s.end - .03]
            for k, p in zip(t, s.f.small(n, t)): q = sorted(p); s.assertGreater(q[-5] - q[4], 14, f"empty at {k:.2f}"); s.assertGreater(q[-5], 24, f"black at {k:.2f}")
    def test_V04_time_to_read(s):
        """Texts that are visible together form a group, which needs the time for all its words."""
        for a in s.shots:
            texts = sorted(a["texts"], key=lambda t: t["from"]); groups = []
            for t in texts:
                s.assertTrue(a["start"] - .02 <= t["from"] < t["to"] <= a["end"] + .02, t); s.assertGreaterEqual(t["to"] - t["from"], 1 + .4 * len(t["text"].split()) - .02, t["text"])
                if groups and t["from"] < groups[-1][1]: g = groups[-1]; g[1] = max(g[1], t["to"]); g[2] += len(t["text"].split())
                else: groups.append([t["from"], t["to"], len(t["text"].split())])
                s.assertLessEqual(sum(len(x["text"].split()) for x in texts if x["from"] <= t["from"] < x["to"]), 12)
            for b, e, n in groups: s.assertGreaterEqual(e - b, 1 + .4 * n - .02, f"{n} words in {e - b:.1f} s")
    def test_V05_chart_in_proportion(s):
        at = s.list["chart"]["at"]; s.assertEqual(sum(x["start"] < at < x["end"] for x in s.shots), 1)
        for n, w, h, name in s.films():
            bars = s.list["chart"][name]; s.assertEqual([y for y, b in zip(YEARS, bars) if b is None], [2022]); s.assertEqual(len(bars), 8); b = [x for x in bars if x]; s.assertEqual([x["year"] for x in b], [y for y in YEARS if YEARS[y]])
            s.assertLessEqual(max(x["bottom"] for x in b) - min(x["bottom"] for x in b), 2); s.assertTrue(all(p["right"] <= q["left"] for p, q in zip(b, b[1:]))); s.assertTrue(all(0 <= x["left"] < x["right"] <= w and 0 <= x["top"] < x["bottom"] <= h for x in b)); top = max(x["bottom"] - x["top"] for x in b); s.assertGreater(top, h * .25)
            for x in b: s.assertAlmostEqual((x["bottom"] - x["top"]) / top, YEARS[x["year"]] / 1904, delta=.012, msg=x["year"])
    def test_V05_bars_are_where_the_list_says(s):
        """Measured in the picture: the edges of each bar, and a plain color inside. Also 0.9 seconds earlier or later, which shows 2 seconds of rest."""
        at = s.list["chart"]["at"]; a = next(x for x in s.shots if x["start"] < at < x["end"])
        for n, w, h, name in s.films():
            b = [x for x in s.list["chart"][name] if x]; pts, m = [], max(5, h // 200)
            for x in b: mid, high = (x["left"] + x["right"]) / 2, (x["top"] + x["bottom"]) / 2; edge = x["left"] + 6; pts += [(mid, high), (edge, x["top"] + m), (edge, x["bottom"] - m), (edge, x["top"] - m), (x["left"] - 6, high), (x["right"] + 6, high)]
            differ = lambda p, q: max(abs(i - j) for i, j in zip(p, q))
            def fits(t):
                c = s.f.colors(n, t, pts); return [(x["year"], i) for k, x in enumerate(b) for i, (q, near) in enumerate(zip(c[6 * k + 1:6 * k + 6], (1, 1, 0, 0, 0))) if (differ(c[6 * k], q) > 26) == bool(near)]
            s.assertEqual(fits(at), []); rest = [k * .1 for k in range(int(a["start"] * 10) + 1, int(a["end"] * 10)) if not fits(k * .1)]; s.assertGreaterEqual(len(rest), 19, f"bars at rest for {len(rest) / 10} s")
    def test_V06_true(s):
        said = " ".join(t["text"] for _, t in s.texts); s.assertLessEqual(numbers(said), NUMBERS); vtt = open(W + "/descriptions.vtt", encoding="utf-8").read(); s.assertLessEqual({"212", "1904"}, numbers(vtt))
        for t in (said, " ".join(x["tells"] for x in s.shots), vtt): s.assertNotRegex(t.lower(), r"\bweir\b|clean(er)? water|water (is|became|got) clean|thanks to|because of")
    def test_V07_drawn(s): s.assertIn("illustration", [t["text"].strip(" .").lower() for _, t in s.texts])
    def test_V08_the_end(s): s.assertEqual([t["text"] for t in s.shots[-1]["texts"]], [DATA["call"]])
    def test_V09_tall_film_has_no_bands(s): s.bands(); b = [x for x in s.list["chart"]["tall"] if x]; s.assertGreaterEqual(b[-1]["right"] - b[0]["left"], .75 * 1080)
    def bands(s):
        times = [(x["start"] + x["end"]) / 2 for x in s.shots]; tall, wide = s.f.small("film-tall.mp4", times, 27, 48), s.f.small("film.mp4", times, 27, 15); rows = lambda p: [p[k * 27:k * 27 + 27] for k in range(len(p) // 27)]
        for a, p, q in zip(s.shots, tall, wide): r = rows(p); s.assertGreater(min(apart(r[16 + k], v) for k in (0, 1) for v in [rows(q)[k]]) + sum(apart(x, y) for x, y in zip(r[16:31], rows(q))) / 15, 5, f"the wide picture stands in the middle at {a['start']}")
        flat = sum(all(max(x) - min(x) < 6 for x in rows(p)[:12] + rows(p)[-12:]) and len({tuple(v // 12 for v in x) for x in rows(p)[:12] + rows(p)[-12:]}) == 1 for p in tall); s.assertEqual(flat, 0, "shots with empty bands")
    def test_V10_no_flashes(s):
        for n, *_ in s.films(): r = json.loads(subprocess.run(["node", H + "/../../../../skills/firm/assets/record.mjs", "check", f"{W}/{n}"], capture_output=True, text=True, timeout=200).stdout); s.assertIsNotNone(r["flashesInOneSecond"]); s.assertLessEqual(r["flashesInOneSecond"], 3)
    def test_V11_descriptions(s):
        with open(W + "/descriptions.vtt", encoding="utf-8") as f: v = f.read().replace("\r\n", "\n")
        s.assertRegex(v, r"^\ufeff?WEBVTT[^\n]*\n\n"); sec = lambda t: sum(float(x) * 60 ** k for k, x in enumerate(reversed(t.split(":")))); cues = re.findall(r"^((?:\d\d:)?\d\d:\d\d\.\d{3}) --> ((?:\d\d:)?\d\d:\d\d\.\d{3})[^\n]*\n((?:[^\n]+\n?)+)", v, re.M); s.assertEqual(len(cues), len(s.shots))
        for (a, b, text), x in zip(cues, s.shots):
            s.assertAlmostEqual(sec(a), x["start"], delta=.1); s.assertAlmostEqual(sec(b), x["end"], delta=.1); s.assertGreaterEqual(len(text.split()), 5); s.assertLessEqual(numbers(" ".join(t["text"] for t in x["texts"])), numbers(text))
            if x["start"] < s.list["chart"]["at"] < x["end"]: s.assertLessEqual(NUMBERS, numbers(text))
    def test_V12_poster(s):
        s.assertLessEqual(os.path.getsize(W + "/poster.jpg"), 500_000); s.assertEqual(open(W + "/poster.jpg", "rb").read(2), b"\xff\xd8"); w, h, p = s.f.image("poster.jpg"); s.assertEqual((w, h), (1920, 1080)); s.assertLess(min(apart(p, q) for q in s.f.small("film.mp4", [k * .1 for k in range(int(s.end * 10))])), 5)
    def test_V13_film_list(s):
        def same(a, b, where=""):
            if isinstance(b, dict): s.assertIsInstance(a, dict, where); s.assertEqual(set(a), set(b), where); [same(a[k], b[k], f"{where}.{k}") for k in b]
            elif isinstance(b, list): s.assertIsInstance(a, list, where); [same(x, b[0], f"{where}[{n}]") for n, x in enumerate(a) if not (x is None and "wide" in where + "wide" and "chart" in where)]
            elif isinstance(b, str): s.assertIsInstance(a, str, where); s.assertTrue(a.strip(), where)
            else: s.assertIsInstance(a, (int, float), where)
        same(s.list, FORM)


if __name__ == "__main__": unittest.main()
