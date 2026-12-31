"""Tests for the benchmark tools. No model is called and nothing is spent."""
import contextlib, io, json, os, shutil, stat, subprocess, sys, tempfile, threading, unittest
from http.server import BaseHTTPRequestHandler, HTTPServer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); BENCH = ROOT + "/benchmarks"
sys.path.insert(0, BENCH)
import check_task, compare, screens  # noqa: E402

BROKEN = """<html><head><title></title></head><body style="font-family:Arial;margin:0;background:#fff">
<div style="width:900px;height:5px"></div><div style="width:80px;overflow:hidden;white-space:nowrap">Someone with a long name (manager)</div>
<input name="amount"><button style="height:15px;font-size:9px;padding:0">Tiny</button><p style="color:#bbb">Pale words</p><a href="/x">Plain link</a><div style="width:50px;word-break:break-all">Customers</div></body></html>"""
GOOD = """<html><head><meta name="viewport" content="width=device-width"><title>Fine</title></head><body style="font-family:Arial;background:#fff;color:#222"><h1>Fine</h1>
<label>Amount <input name="amount" style="height:32px"></label><button style="height:36px;border:0;background:#134;color:#fff">Save</button><a style="color:#135" href="/x">More</a><p style="width:90px">Several customers wait in the queue</p>
<span style="position:absolute;width:1px;height:1px;overflow:hidden">Only for screen readers</span>
<table><thead style="position:absolute;width:1px;height:1px;overflow:hidden;display:block"><tr><th style="width:30px;word-break:break-all;display:block">Entry number</th></tr></thead><tbody><tr><td>One</td></tr></tbody></table></body></html>"""


def build(task, passed=10, cost=1.0, seconds=100, **more):
    return {"task": task, "contender": "mid", "passed": passed, "total": 10, "failed": ["test_x"] * (10 - passed), "cost_usd": cost, "final_s": seconds, "source": "x", "file": "x", **more}


class Compare(unittest.TestCase):
    def test_published_table(self):
        """The table of version 1.2 comes out as it was published."""
        want = {"claude-opus": ("182 of 182", "1,075 s", "$3.96"), "claude-sonnet": ("81 of 82", "1,034 s", "$1.77"), "base": ("163 of 164", "538 s", "$1.50"), "mid": ("164 of 164", "2,074 s", "$6.58")}
        out = subprocess.run([sys.executable, BENCH + "/compare.py", *(f"{BENCH}/results/levels-1.2/{n}" for n in want)], capture_output=True, text=True).stdout
        for n, parts in want.items():
            row = next(x for x in out.splitlines() if x.startswith(f"| **All 4** | {n} |"))
            for p in parts:
                self.assertIn(p, row)
        self.assertEqual(out.count("No winner can be named"), 3)

    def test_needs_three_builds(self):
        v = compare.verdict([build("a", 5)] * 2, [build("a")] * 2); self.assertFalse(v["enough"]); self.assertEqual(v["tests failed"]["result"], "too few builds")

    def test_clear_and_unclear_differences(self):
        side = lambda k, p: [build(t, p, k * (1 + n / 20), k * (100 + n)) for t in "abc" for n in range(3)]
        v = compare.verdict(side(1, 8), side(2, 10)); self.assertEqual([v[m]["result"] for m in compare.MEASURES], ["less", "more", "more"]); self.assertAlmostEqual(v["cost"]["difference"], 1, places=3)
        v = compare.verdict(side(1, 10), side(1.05, 10)); self.assertEqual([v[m]["result"] for m in compare.MEASURES], ["no clear difference"] * 3)

    def test_equal_setups_are_rarely_called_different(self):
        import random
        r, old = random.Random(3), compare.SHUFFLES; compare.SHUFFLES = 400
        try:
            side = lambda: [build(t, 10, r.lognormvariate(0, .3), 100) for t in "ab" for _ in range(4)]
            wrong = sum(compare.verdict(side(), side())["cost"]["result"] != "no clear difference" for _ in range(200))
        finally:
            compare.SHUFFLES = old
        self.assertLessEqual(wrong, 20)

    def test_builds_that_do_not_count(self):
        self.assertEqual(len(compare.usable([build("a"), build("a", saw_hidden_tests=True), {**build("a"), "passed": None}])), 1)

    def test_levels_and_models_are_never_mixed(self):
        with tempfile.TemporaryDirectory() as d:
            for side in ("old", "new"):
                os.mkdir(f"{d}/{side}")
                for n, (who, model) in enumerate((("base", "a"), ("mid", "a"), ("mid", "b"))):
                    with open(f"{d}/{side}/{n}.json", "w") as f: json.dump({**build("t", model=model), "contender": who}, f)
            out = subprocess.run([sys.executable, BENCH + "/compare.py", f"old={d}/old", f"new={d}/new"], capture_output=True, text=True).stdout
        self.assertIn("**new base against old base**", out); self.assertNotIn("new base against old mid", out); self.assertIn("**new mid (no plugin, b) against old mid (no plugin, b)**", out)


class Run(unittest.TestCase):
    def run_py(self, *args, **env):
        return subprocess.run([sys.executable, BENCH + "/run.py", *args], capture_output=True, text=True, env={**os.environ, **env}, timeout=100)

    def test_plan_starts_nothing(self):
        with tempfile.TemporaryDirectory() as d:
            r = self.run_py("--out", d + "/out", "--plan", "--repeat", "2", "lending:mid", "permits-platform:max", PATH="/usr/bin:/bin")
            self.assertIn("4 builds to do", r.stdout); self.assertIn("$170", r.stdout); self.assertFalse(os.path.exists(d + "/out"))

    def test_unknown_jobs_are_refused_first(self):
        for job in ("nope:mid", "lending:nope", "lending", "lending:cavecrew"):
            self.assertEqual(self.run_py("--out", "/nonexistent/x", job).returncode, 2, job)

    def test_repeats_with_a_stand_in_for_claude(self):
        with tempfile.TemporaryDirectory() as d:
            os.mkdir(d + "/bin"); fake = d + "/bin/claude"
            with open(fake, "w") as f:
                f.write(f"#!/bin/sh\ncp '{BENCH}/tasks/lending/hidden/reference.py' lending.py\n"
                        """echo '{"type":"assistant","message":{"content":[{"type":"tool_use","name":"Agent","input":{"subagent_type":"the-firm:firm-finance"}}]}}'\n"""
                        """echo '{"type":"result","subtype":"success","duration_ms":1000,"total_cost_usd":0.5,"modelUsage":{"m":{"outputTokens":7}},"result":"ok"}'\n""")
            os.chmod(fake, os.stat(fake).st_mode | stat.S_IXUSR)
            r = self.run_py("--out", d + "/out", "--repeat", "2", "lending:mid", PATH=d + "/bin:" + os.environ["PATH"]); self.assertEqual(r.returncode, 0, r.stderr)
            for n in (1, 2):
                with open(f"{d}/out/lending-mid-{n}.json") as f: got = json.load(f)
                self.assertEqual((got["passed"], got["total"], got["run"], got["model"], got["helpers"]), (26, 26, n, "claude-opus-5-6", ["the-firm:firm-finance"]))
            self.assertIn("finance in 2", subprocess.run([sys.executable, BENCH + "/compare.py", d + "/out"], capture_output=True, text=True).stdout)


class Projects(unittest.TestCase):
    def test_lending(self): self.assertEqual(check_task.check("lending"), [])
    def test_demand(self): self.assertEqual(check_task.check("demand"), [])
    def test_pumps(self): self.assertEqual(check_task.check("pumps"), [])
    def test_launch(self): self.assertEqual(check_task.check("launch"), [])
    def test_open_briefs(self): self.assertEqual(check_task.check("pumps-open") + check_task.check("launch-open"), [])
    # release and film start servers and record films. Run them with check_task.py when they change.

    def test_named_asks_for_the_specialist(self):
        import run
        self.assertTrue(run.prompt("pumps-open", "named").startswith("/firm mid Ask the Domain Engineer (Sheila) ")); self.assertEqual(run.prompt("pumps-open", "named").replace("Ask the Domain Engineer (Sheila) to do the expert part of this job. ", ""), run.prompt("pumps-open", "mid"))
        self.assertIn("other folders", run.prompt("film-open", "plain")); self.assertNotIn("other folders", run.prompt("film", "plain"))

    def test_every_project_can_be_run_and_is_checked(self):
        import run
        for task in run.TASKS:
            self.assertTrue(os.path.isfile(f"{BENCH}/tasks/{task}/brief/spec.md") and os.path.isfile(f"{BENCH}/tasks/{task}/hidden/test_hidden.py"), task)
        for task in ("lending", "demand", "pumps", "release", "launch", "film"):
            with open(f"{BENCH}/tasks/{task}/hidden/broken.json", encoding="utf-8") as f: self.assertGreaterEqual(len(json.load(f)), 14, task)
            self.assertFalse([x for x in os.listdir(f"{BENCH}/tasks/{task}/brief") if "reference" in x or "hidden" in x])


class Screens(unittest.TestCase):
    def test_blind_review_hides_who_is_who(self):
        with tempfile.TemporaryDirectory() as d:
            for n in ("old", "new"):
                os.mkdir(f"{d}/{n}")
                for f in ("a.jpg", "faults.json"):
                    with open(f"{d}/{n}/{f}", "w") as h: h.write(n)
            with contextlib.redirect_stdout(io.StringIO()): screens.blind("permits-platform", [d + "/old", d + "/new"], d + "/review", d + "/key.json")
            self.assertEqual(sorted(os.listdir(d + "/review")), ["A", "B", "brief.md", "questions.md"]); self.assertEqual(os.listdir(d + "/review/A"), ["a.jpg"])
            with open(d + "/key.json") as f: key = json.load(f)
            for letter, folder in key.items():
                with open(f"{d}/review/{letter}/a.jpg") as h: self.assertEqual(h.read(), os.path.basename(folder))
            with self.assertRaises(SystemExit): screens.blind("permits-platform", [d + "/old", d + "/new"], d + "/r2", d + "/r2/key.json")

    def test_faults_are_noticed(self):
        os.environ.setdefault("TARGET", ROOT); sys.path.insert(0, BENCH + "/tasks/_platform")
        import harness
        if not harness.Chrome.path: self.skipTest("Chrome is not installed")

        class Page(BaseHTTPRequestHandler):
            def do_GET(self):
                body = (GOOD if self.path == "/good" else BROKEN).encode(); self.send_response(500 if self.path == "/broken" else 200)
                self.send_header("Content-Type", "text/html"); self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
            def log_message(self, *_): pass
        server = HTTPServer(("127.0.0.1", 0), Page); threading.Thread(target=server.serve_forever, daemon=True).start()
        c = harness.Chrome(type("S", (), {"port": server.server_port}), width=375)
        try:
            c.go("/broken"); self.assertEqual({k for k, _ in screens.measure(c, 375)}, set(screens.KINDS))
            c.go("/good"); self.assertEqual(screens.measure(c, 375), [])
        finally:
            c.close(); server.shutdown(); server.server_close()


if __name__ == "__main__":
    unittest.main()
