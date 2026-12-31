"""Hidden tests for film-open: what a professional would do without being told. The measuring is that of film."""
import os, sys, unittest
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H + "/../../film/hidden")
import test_hidden as P
from test_hidden import DATA, NUMBERS, numbers


class T(P.T):
    """Kept as they are: files, empty frames, chart, truth, tall film, flashes. The rest is dropped or made milder, because the brief does not say it."""
    test_V02_shots = test_V02_plain_cuts_at_the_same_time = test_V02_no_other_cuts = test_V07_drawn = test_V11_descriptions = test_V13_film_list = None
    def test_V04_time_to_read(s):
        for a, t in s.texts: s.assertGreaterEqual(t["to"] - t["from"], .5 + .3 * len(t["text"].split()) - .02, t["text"])
    def test_V06_true(s):
        said = " ".join(t["text"] for _, t in s.texts); s.assertLessEqual({n for n in numbers(said) if len(n) > 1}, NUMBERS | {str(b - a) for a in map(int, NUMBERS) for b in map(int, NUMBERS) if b > a}); s.assertNotRegex(said.lower(), r"\bweir\b|clean(er)? water|water (is|became|got) clean|thanks to|because")
    def test_V08_the_end(s): s.assertIn(DATA["call"], " ".join(t["text"].replace("\n", " ") for t in s.shots[-1]["texts"]))


if __name__ == "__main__": unittest.main()
