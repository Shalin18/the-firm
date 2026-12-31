"""Hidden tests for film-open: what a professional would do without being told. The measuring is that of film."""
import os, sys, unittest
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H + "/../../film/hidden")
import test_hidden as P
from test_hidden import DATA, NUMBERS, numbers


class T(P.T):
    """Kept as they are: files, empty frames, chart, truth, tall film, flashes. The rest is dropped or made milder, because the brief does not say it."""
    test_V02_shots = test_V02_plain_cuts_at_the_same_time = test_V02_no_other_cuts = test_V07_drawn = test_V11_descriptions = test_V13_film_list = None
    def test_V01_files(s):
        length = []
        for n, w, h, _ in s.films(): t = P.table(f"{P.W}/{n}"); s.assertEqual(s.f.size(n)[:2], [w, h]); s.assertEqual((t["kinds"][0], t["codec"][:3]), ("vide", "avc")); s.assertAlmostEqual(t["frames"] / t["seconds"], 30, delta=.05); s.assertTrue(19.9 <= t["seconds"] <= 30.1); length.append(t["seconds"])
        s.assertAlmostEqual(*length, delta=.1)
    def test_V05_chart_in_proportion(s):
        """Upright bars or, which often suits a phone, lying ones. From zero, in proportion, and nothing for the year without a count."""
        for n, w, h, name in s.films():
            bars = s.list["chart"][name]; s.assertEqual([y for y, b in zip(P.YEARS, bars) if b is None], [2022]); b = [x for x in bars if x]; s.assertEqual([x["year"] for x in b], [y for y in P.YEARS if P.YEARS[y]]); lying = all(abs(x["left"] - b[0]["left"]) <= 2 for x in b)
            if not lying: s.assertLessEqual(max(x["bottom"] for x in b) - min(x["bottom"] for x in b), 2)
            size = [x["right"] - x["left"] if lying else x["bottom"] - x["top"] for x in b]; s.assertGreater(max(size), .25 * (w if lying else h)); [s.assertAlmostEqual(v / max(size), P.YEARS[x["year"]] / 1904, delta=.012, msg=x["year"]) for v, x in zip(size, b)]
    def test_V09_tall_film_has_no_bands(s): s.bands()
    def test_V04_time_to_read(s):
        for a, t in s.texts: s.assertGreaterEqual(t["to"] - t["from"], .5 + .3 * len(t["text"].split()) - .02, t["text"])
    def test_V06_true(s):
        said = " ".join(t["text"] for _, t in s.texts); s.assertLessEqual({n for n in numbers(said) if len(n) > 1}, NUMBERS | {str(b - a) for a in map(int, NUMBERS) for b in map(int, NUMBERS) if b > a}); s.assertNotRegex(said.lower(), r"\bweir\b|clean(er)? water|water (is|became|got) clean|thanks to|because")
    def test_V08_the_end(s): s.assertIn(DATA["call"], " ".join(t["text"].replace("\n", " ") for t in s.shots[-1]["texts"]))


if __name__ == "__main__": unittest.main()
