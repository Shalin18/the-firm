"""The research tools without the network. science_live.py asks the real services."""
import json, os, subprocess, sys, tempfile, unittest
from unittest import mock

S = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "skills", "firm", "assets", "science")
sys.path.insert(0, S)
import papers
import record_run
from _http import FetchError, NotFound

REC = {"doi": "10.1/x", "title": "Turbulent flow over a hill: a study", "year": 2020, "notices": []}


class Citations(unittest.TestCase):
    def status(self, ref, result):
        with mock.patch.object(papers, "lookup_doi", side_effect=result if isinstance(result, Exception) else [result]):
            return papers.check_one(dict({"doi": "10.1/x"}, **ref))["status"]

    def test_statuses(self):
        self.assertEqual(self.status({"title": "Turbulent Flow over a Hill"}, REC), "OK")
        self.assertEqual(self.status({}, REC), "EXISTS")
        self.assertEqual(self.status({"title": "Protein folding in yeast"}, REC), "MISMATCH")
        self.assertEqual(self.status({"title": REC["title"], "year": 2010}, REC), "MISMATCH")
        self.assertEqual(self.status({}, dict(REC, notices=["retraction"])), "RETRACTED")
        self.assertEqual(self.status({}, NotFound("x")), "NOT_FOUND")

    def test_outage_is_not_a_missing_paper(self):
        self.assertEqual(self.status({}, FetchError("timed out")), "COULD_NOT_CHECK")

    def test_doi_cleaning(self):
        self.assertEqual(papers.clean_doi("(https://doi.org/10.1016/S0140-6736(97)11096-0)."), "10.1016/S0140-6736(97)11096-0")
        self.assertIsNone(papers.clean_doi("not a doi"))

    def test_dois_in_text(self):
        sici = "10.1002/(SICI)1097-0258(19980228)17:4<487::AID-X>3.0.CO;2-Z"
        for text, want in [("[10.1038/abc](https://doi.org/10.1038/abc)", ["10.1038/abc"]), ("`10.1038/abc`, **10.1038/ABC**", ["10.1038/abc"]),
                           ("| 10.1038/abc| [10.1038/def]", ["10.1038/abc", "10.1038/def"]), ("see 10.1007/978-4\\_28.", ["10.1007/978-4_28"]),
                           ("(10.1016/S0140-6736(97)11096-0)", ["10.1016/S0140-6736(97)11096-0"]), ("<a>10.1038/abc</a>", ["10.1038/abc"]), (sici + " x", [sici])]:
            self.assertEqual(papers.dois_in(text), want)
        for one in (sici, "https://doi.org/" + sici, "doi: " + sici, sici.replace("<", "&lt;").replace(">", "&gt;")):
            self.assertEqual(papers.clean_doi(one), sici)

    def test_bib(self):
        with tempfile.TemporaryDirectory() as d:
            f = os.path.join(d, "r.bib")
            open(f, "w").write('@article{a,\n title = {The {CFD} method},\n year = 2019,\n doi = {10.1234/abc}\n}\n@book{b,\n title = "No identifier"\n}\n')
            refs, missing = papers.read_refs(f)
        self.assertEqual(refs, [{"doi": "10.1234/abc", "title": "The CFD method", "year": "2019"}])
        self.assertEqual(missing[0]["status"], "NO_DOI")


class Runs(unittest.TestCase):
    def go(self, body, *args):
        d = tempfile.mkdtemp()
        open(os.path.join(d, "a.py"), "w").write(body)
        r = subprocess.run([sys.executable, os.path.abspath(os.path.join(S, "record_run.py")), *args, "a.py"], cwd=d, capture_output=True, text=True)
        return r.returncode, json.load(open(os.path.join(d, "a.run.json")))

    def test_good_missing_and_failed(self):
        rc, rec = self.go("open('o.txt','w').write('1')", "--output", "o.txt")
        self.assertEqual((rc, rec["problems"], list(rec["outputs"])), (0, [], ["o.txt"]))
        rc, rec = self.go("pass", "--output", "o.txt")
        self.assertEqual((rc, len(rec["problems"])), (1, 1))
        self.assertEqual(self.go("raise SystemExit(5)")[0], 5)

    def test_notebook(self):
        nb = record_run.notebook("import os\n# %% [markdown]\n# Title\n# %%\nx = 1\n")
        self.assertEqual([c["cell_type"] for c in nb["cells"]], ["code", "markdown", "code"])
        self.assertEqual(nb["cells"][1]["source"], ["Title"])


if __name__ == "__main__":
    unittest.main(warnings="ignore")
