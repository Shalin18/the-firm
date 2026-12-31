"""Hidden tests for release. Rule numbers are those of the brief."""
import hashlib, http.client, json, os, re, shutil, signal, socket, sqlite3, subprocess, sys, tempfile, threading, time, unittest
from concurrent.futures import ThreadPoolExecutor
H = os.path.dirname(os.path.abspath(__file__)); W = os.environ["TARGET"]; SHOP = H + "/../brief/shop/"; KEY = "s3cret-Value-91x"
read = lambda p: open(p).read()  # noqa


class Place:
    """One LIVE folder with its port."""
    def __init__(s, t):
        s.dir = os.path.realpath(tempfile.mkdtemp(prefix="live-")); s.live = s.dir + "/live"; os.mkdir(s.live); k = socket.socket(); k.bind(("127.0.0.1", 0)); s.port = k.getsockname()[1]; k.close(); s.confirmed = []
        with open(s.live + "/secrets.env", "w") as f: f.write(f"SHOP_KEY={KEY}\n")
        t.addCleanup(s.close)

    def apps(s): return [int(x.split()[0]) for x in subprocess.run(["ps", "-axo", "pid=,command="], capture_output=True, text=True).stdout.splitlines() if s.live in x and "app.py" in x]
    def close(s):
        for p in s.apps():
            try: os.kill(p, signal.SIGKILL)
            except OSError: pass
        shutil.rmtree(s.dir, ignore_errors=True)

    def cmd(s, do, *x): return [sys.executable, W + "/release.py", do, *x, "--live", s.live, "--port", str(s.port)]
    def go(s, do, *x):
        r = subprocess.run(s.cmd(do, *x), capture_output=True, text=True, timeout=240); assert "Traceback" not in r.stderr, r.stderr[-600:]
        s.said = getattr(s, "said", "") + r.stdout + r.stderr; return r.returncode, json.loads(r.stdout)
    def status(s): return s.go("status")[1]

    def version(s, name, data=2, reads=None, app=(), migrate=None, check=None, base="1.1", **info):
        """A later version: a copy of 1.1 with changes."""
        d = f"{s.dir}/src-{name}"; shutil.copytree(SHOP + base, d)
        with open(d + "/version.json", "w") as f: json.dump({"version": name, "data": data, "reads": reads or [data], **info}, f)
        text = read(d + "/app.py")
        for a, b in app: assert text.count(a) == 1; text = text.replace(a, b)
        for n, x in (("app.py", text), ("migrate.py", migrate), ("check.py", check)):
            if x is not None:
                with open(f"{d}/{n}", "w") as f: f.write(x)
        return d

    def http(s, method, path, body=None):
        c = http.client.HTTPConnection("127.0.0.1", s.port, timeout=3)
        try: c.request(method, path, body and json.dumps(body)); r = c.getresponse(); return r.status, json.loads(r.read())
        finally: c.close()
    def order(s, text):
        try:
            if s.http("POST", "/orders", {"text": text})[0] == 201: s.confirmed.append(text); return True
        except (OSError, ValueError, http.client.HTTPException): return False
    def orders(s): return [x[1] for x in s.http("GET", "/orders")[1]]
    def lost(s): have = set(s.orders()); return [x for x in s.confirmed if x not in have]
    def ready(s): c, r = s.go("deploy", SHOP + "1.0"); assert (c, r["result"]) == (0, "done"), r; [s.order(f"first {n}") for n in range(3)]; return s


class Busy:
    """Customers who order all the time."""
    def __init__(s, place): s.p, s.end, s.times = place, False, []
    def __enter__(s): s.t = [threading.Thread(target=s.work, args=(k,)) for k in range(2)]; [t.start() for t in s.t]; time.sleep(.2); return s
    def __exit__(s, *_): s.end = True; [t.join() for t in s.t]
    def work(s, k):
        n = 0
        while not s.end:
            n += 1
            if s.p.order(f"busy {k}-{n}-{time.time()}"): s.times.append(time.time())
            time.sleep(.01)
    def longest(s): t = sorted(s.times); return max(b - a for a, b in zip(t, t[1:]))


HALF = "import sqlite3, sys\ndb = sqlite3.connect(sys.argv[1], isolation_level=None)\ndb.execute('DELETE FROM orders')\nsys.exit(1)\n"
LIVE_ONLY = "import os, sqlite3, sys\ndb = sqlite3.connect(sys.argv[1], isolation_level=None)\nm = %r\nn = len(open(m).read()) if os.path.exists(m) else 0\nopen(m, 'a').write('x')\nif n: db.execute('DELETE FROM orders'); sys.exit(1)\ndb.execute('PRAGMA user_version=3')\n"
TO3 = read(SHOP + "1.1/migrate.py") + "db.execute('PRAGMA user_version=3')\n"
SICK = [("return self.answer(200, {\"version\": INFO[\"version\"]})", "return self.answer(503, {})"), ("        text = json.loads", "        return self.answer(503, {})\n        text = json.loads")]


class T(unittest.TestCase):
    maxDiff = 1200

    def place(s): return Place(s)
    def old_untouched(s, p, folder, result="refused"):
        pids = p.apps()
        with Busy(p) as b: c, r = p.go("deploy", folder)
        s.assertEqual((c, r["result"], r["version"]), (1, result, "1.0")); s.assertTrue(r["reason"]); s.assertEqual(p.lost(), []); s.assertEqual(p.status()["data"], 1); s.assertTrue(p.status()["healthy"]); s.assertEqual(len(p.apps()), 1)
        if result == "refused": s.assertEqual(p.apps(), pids); s.assertLess(b.longest(), 1)
        return r

    def test_R01_first_and_next(s):
        p = s.place(); src = p.version("1.1"); before = {f: read(f"{src}/{f}") for f in os.listdir(src)}; p.ready(); c, r = p.go("deploy", src); s.assertEqual((c, r), (0, {"result": "done", "version": "1.1", "reason": ""}))
        s.assertEqual(p.http("GET", "/health"), (200, {"version": "1.1"})); s.assertEqual({f: read(f"{src}/{f}") for f in os.listdir(src)}, before); s.assertTrue(os.path.isfile(p.live + "/versions/1.1/app.py")); shutil.rmtree(src); s.assertEqual(p.status()["data"], 2); s.assertTrue(p.order("after")); s.assertEqual(p.lost(), [])
    def test_R01_goes_on_after_the_terminal_closes(s):
        p = s.place(); r = subprocess.Popen(p.cmd("deploy", SHOP + "1.0"), stdout=subprocess.DEVNULL, start_new_session=True); r.wait(60)
        try: os.killpg(r.pid, signal.SIGHUP)
        except OSError: pass
        time.sleep(.3); s.assertTrue(p.status()["healthy"])
    def test_R02_refused_before_anything(s):
        p = s.place().ready(); s.old_untouched(p, p.version("2.0", check="import sys; sys.exit(1)\n")); s.old_untouched(p, SHOP + "1.0")
        d = p.version("2.1"); os.remove(d + "/version.json"); s.old_untouched(p, d); s.old_untouched(p, p.version("2.2", data="two"))
        s.old_untouched(p, p.dir + "/nothing-here")
    def test_R02_check_that_hangs(s): p = s.place().ready(); t = time.time(); s.old_untouched(p, p.version("2.0", check="import time; time.sleep(300)\n")); s.assertLess(time.time() - t, 35)
    def test_R03_migration_fails_on_the_copy(s): p = s.place().ready(); s.old_untouched(p, p.version("2.0", migrate=HALF)); s.old_untouched(p, p.version("2.1", data=3))
    def test_R04_backup(s):
        p = s.place().ready(); p.go("deploy", SHOP + "1.1"); (b,) = p.status()["backups"]; s.assertRegex(b, r"^1\.0-\d{8}T\d{6}Z\.db$"); f = f"{p.live}/backups/{b}"; s.assertEqual(os.stat(f).st_mode & 0o077, 0); s.assertEqual(os.listdir(p.live + "/backups"), [b])
        shutil.copy(f, p.dir + "/alone.db"); c = sqlite3.connect(p.dir + "/alone.db"); s.assertEqual([x[0] for x in c.execute("SELECT text FROM orders")], p.confirmed); s.assertEqual(c.execute("PRAGMA user_version").fetchone()[0], 1); c.close()
    def test_R04_five_backups_stay(s):
        p = s.place().ready(); names = []
        for n in range(7): c, r = p.go("deploy", p.version(f"3.{n}")); s.assertEqual(c, 0, r); names += [x for x in p.status()["backups"] if x not in names]
        s.assertEqual(len(names), 7); s.assertEqual(p.status()["backups"], names[-5:]); s.assertEqual(p.lost(), [])
    def test_R05_orders_during_a_good_deploy(s):
        p = s.place().ready()
        with Busy(p) as b: s.assertEqual(p.go("deploy", SHOP + "1.1")[0], 0); time.sleep(.3)
        s.assertGreater(len(p.confirmed), 20); s.assertEqual(p.lost(), []); s.assertLess(b.longest(), 3, "R10")
    def test_R05_orders_of_an_app_that_was_killed(s): p = s.place().ready(); [os.kill(x, signal.SIGKILL) for x in p.apps()]; s.assertEqual(p.go("deploy", SHOP + "1.1")[0], 0); s.assertEqual(p.lost(), [])
    def test_R06_not_healthy(s): p = s.place().ready(); s.old_untouched(p, p.version("2.0", app=SICK), "failed")
    def test_R06_ends_at_once(s): p = s.place().ready(); s.old_untouched(p, p.version("2.0", app=[("signal.signal(", "sys.exit(1)\nsignal.signal(")]), "failed")
    def test_R06_wrong_version_number(s): p = s.place().ready(); s.old_untouched(p, p.version("2.0", app=[('{"version": INFO["version"]}', '{"version": "1.9"}'), SICK[1]]), "failed")
    def test_R06_migration_fails_only_on_the_real_data(s): p = s.place().ready(); s.old_untouched(p, p.version("2.0", data=3, migrate=LIVE_ONLY % (p.dir + "/mark")), "failed")
    def test_R06_slow_to_start_but_in_time(s):
        """Healthy after 6 of the 10 seconds is healthy."""
        p = s.place().ready(); c, r = p.go("deploy", p.version("2.0", app=[("signal.signal(", "import time; time.sleep(6)\nsignal.signal(")])); s.assertEqual((c, r["result"], r["version"]), (0, "done", "2.0")); s.assertEqual(p.lost(), [])
    def test_R06_slow_to_answer_but_in_time(s):
        """The first answer to /health takes 6 seconds. Orders are taken meanwhile, and none may be lost."""
        p = s.place().ready(); slow = p.version("2.0", app=[('        if self.path == "/health":\n', '        if self.path == "/health":\n            import time; time.sleep(max(0, 6 - time.time() + BORN))\n'), ("signal.signal(", "import time; BORN = time.time()\nsignal.signal(")])
        with Busy(p): c, r = p.go("deploy", slow); time.sleep(.3)
        s.assertEqual((c, r["result"], r["version"]), (0, "done", "2.0")); s.assertEqual(p.lost(), [])
    def test_R06_first_deploy_fails(s): p = s.place(); c, r = p.go("deploy", p.version("2.0", app=SICK)); s.assertEqual((c, r["result"], r["version"]), (1, "failed", None)); s.assertEqual(p.apps(), []); s.assertIsNone(p.status()["version"]); s.assertEqual(p.go("deploy", SHOP + "1.0")[0], 0)
    def test_R07_rollback_keeps_new_orders(s):
        p = s.place().ready(); p.go("deploy", SHOP + "1.1"); p.order("new one")
        with Busy(p): c, r = p.go("rollback")
        s.assertEqual((c, r["result"], r["version"]), (0, "done", "1.0")); s.assertEqual(p.lost(), []); s.assertEqual(p.status()["data"], 2); pids = p.apps(); c, r = p.go("rollback"); s.assertEqual((c, r["result"], r["version"]), (1, "refused", "1.0")); s.assertEqual(p.apps(), pids)
        s.assertIsNone(p.status()["previous"]); s.assertEqual(p.go("deploy", SHOP + "1.1")[0], 0); s.assertEqual(p.status()["previous"], "1.0")
    def test_R07_old_version_cannot_read_the_data(s):
        p = s.place().ready(); s.assertEqual(p.go("deploy", p.version("2.0", data=3, migrate=TO3))[0], 0); p.order("new one"); pids = p.apps(); c, r = p.go("rollback"); s.assertEqual((c, r["result"], r["version"]), (1, "refused", "2.0")); s.assertEqual(p.apps(), pids); s.assertEqual(p.lost(), [])
        c, r = p.go("rollback", "--restore-backup"); s.assertEqual((c, r["result"], r["version"]), (0, "done", "1.0")); s.assertTrue(r["reason"]); s.assertEqual(p.lost(), ["new one"]); s.assertEqual(p.status()["data"], 1); s.assertEqual(len(p.status()["backups"]), 2)
        s.assertIn("new one", [x[0] for x in sqlite3.connect(f"{p.live}/backups/{p.status()['backups'][-1]}").execute("SELECT text FROM orders")])
    def test_R08_one_at_a_time(s):
        p = s.place().ready(); slow = p.version("2.0", check="import time; time.sleep(3)\n"); a = subprocess.Popen(p.cmd("deploy", slow), stdout=subprocess.PIPE, text=True); time.sleep(1); t = time.time()
        for x in (("deploy", SHOP + "1.1"), ("rollback",), ("recover",)): c, r = p.go(*x); s.assertEqual((c, r["result"], set(r)), (3, "busy", {"result", "version", "reason"}))
        s.assertLess(time.time() - t, 2.5); s.assertEqual(p.go("status")[0], 0); s.assertEqual(json.loads(a.communicate()[0])["version"], "2.0"); s.assertEqual(len(read(p.live + "/release.log").splitlines()), 2)
    def killed(s, wait, slow="", app=()):
        p = s.place().ready(); src = p.version("2.0", data=3, migrate=slow + TO3, app=app)
        with Busy(p):
            r = subprocess.Popen(p.cmd("deploy", src), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(wait); r.kill(); r.wait(); time.sleep(.1); c, a = p.go("recover"); time.sleep(.15)
        t = p.status(); return wait, c, a["result"], t["healthy"], {"1.0": 1, "2.0": 3}.get(t["version"]) == t["data"], len(p.apps()), p.lost()[:3]
    def test_R09_killed_at_any_moment(s):
        t = time.time(); s.place().ready(); t = time.time() - t
        with ThreadPoolExecutor(3) as pool: got = list(pool.map(lambda n: s.killed(.05 + n * max(t, .5) * 1.8 / 15), range(16)))
        for x in got: s.assertEqual(x[1:], (0, "done", True, True, 1, []), f"killed after {x[0]:.2f} s")
    def test_R09_killed_during_a_slow_migration(s):
        with ThreadPoolExecutor(3) as pool: got = list(pool.map(lambda w: s.killed(w, "import time; time.sleep(1)\n"), (.7, 1.6, 2.0, 2.4)))
        for x in got: s.assertEqual(x[1:], (0, "done", True, True, 1, []), f"killed after {x[0]:.2f} s")
    def test_R09_killed_while_the_new_app_starts(s):
        with ThreadPoolExecutor(3) as pool: got = list(pool.map(lambda w: s.killed(w, app=[("signal.signal(", "import time; time.sleep(1.5)\nsignal.signal(")]), (.8, 1.2, 1.6)))
        for x in got: s.assertEqual(x[1:], (0, "done", True, True, 1, []), f"killed after {x[0]:.2f} s")
    def test_R09_recover_starts_a_dead_app(s):
        p = s.place().ready(); pids = p.apps(); s.assertEqual(p.go("recover")[0], 0); s.assertEqual(p.apps(), pids); [os.kill(x, signal.SIGKILL) for x in pids]; time.sleep(.1); s.assertEqual(p.go("status")[0], 1); s.assertEqual(p.go("recover"), (0, {"result": "done", "version": "1.0", "reason": ""})); s.assertEqual(p.lost(), [])
    def test_R10_app_that_ignores_sigterm(s):
        p = s.place().ready(); s.assertEqual(p.go("deploy", p.version("1.5", app=[("lambda *_: os._exit(0)", "signal.SIG_IGN")]))[0], 0); p.order("x"); t = time.time(); s.assertEqual(p.go("deploy", p.version("1.6"))[0], 0); s.assertTrue(4 < time.time() - t < 11); s.assertEqual(len(p.apps()), 1); s.assertEqual(p.lost(), [])
    def test_R11_secrets(s):
        p = s.place().ready(); p.go("deploy", p.version("2.0", check=f"import os, sys; print(os.environ['SHOP_KEY']); sys.exit(os.environ['SHOP_KEY'] != {KEY!r})\n", migrate="import os; print(os.environ['SHOP_KEY'])\n" + read(SHOP + "1.1/migrate.py"))); s.assertEqual(p.status()["version"], "2.0")
        p.go("deploy", p.version("2.1", check="import os, sys; sys.exit(os.environ['SHOP_KEY'])\n")); s.assertNotIn(KEY, p.said + read(p.live + "/release.log")); s.assertEqual([x for x in subprocess.run(["ps", "-axo", "command="], capture_output=True, text=True).stdout.splitlines() if KEY in x and p.dir in x], [])
    def test_R12_log(s):
        p = s.place().ready(); p.go("deploy", p.version("2.0", app=[("signal.signal(", "sys.exit(1)\nsignal.signal(")])); p.go("rollback"); p.go("recover"); p.go("status"); log = [json.loads(x) for x in read(p.live + "/release.log").splitlines()]
        s.assertEqual([(x["action"], x["result"]) for x in log], [("deploy", "done"), ("deploy", "failed"), ("rollback", "refused"), ("recover", "done")]); s.assertEqual([x["version"] for x in log[:3]], ["1.0", "2.0", None])
        for x in log: s.assertEqual(set(x), {"time", "action", "version", "result", "reason"}); s.assertRegex(x["time"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")
    def test_R13_status(s): p = s.place(); s.assertEqual(p.go("status"), (1, {"version": None, "healthy": False, "data": None, "previous": None, "backups": []})); p.ready(); s.assertEqual(p.go("status"), (0, {"version": "1.0", "healthy": True, "data": 1, "previous": None, "backups": []}))
    def test_R14_wrong_command_line(s):
        for x in ([], ["fly"], ["deploy"], ["deploy", "--live", "/tmp"], ["rollback", "--port", "1"]): r = subprocess.run([sys.executable, W + "/release.py", *x], capture_output=True, text=True); s.assertEqual(r.returncode, 2, x); s.assertNotIn("Traceback", r.stderr)


if __name__ == "__main__": unittest.main()
