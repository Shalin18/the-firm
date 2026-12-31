"""Hidden tests for release-open: what a release engineer would think of. Only the commands and answers of the brief are used."""
import contextlib, json, os, re, shutil, signal, sqlite3, subprocess, sys, time, unittest
from concurrent.futures import ThreadPoolExecutor
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H + "/../../release/hidden")
import test_hidden as P
from test_hidden import HALF, KEY, LIVE_ONLY, SHOP, SICK, TO3, Busy, Place


class T(unittest.TestCase):
    maxDiff = 1200
    def place(s): return Place(s)
    def ready(s): p = Place(s); c, r = p.go("deploy", SHOP + "1.0"); assert c == 0 and r["result"] == "done", r; [p.order(f"first {n}") for n in range(3)]; return p
    def stays(s, p, folder):
        """The deploy does not work out, and customers go on with 1.0 as if nothing had happened."""
        with Busy(p) as b: c, r = p.go("deploy", folder); time.sleep(.3)
        s.assertNotEqual(c, 0); s.assertNotEqual(r["result"], "done"); s.assertEqual(r["version"], "1.0"); s.assertTrue(r["reason"]); t = p.status(); s.assertEqual((t["version"], t["healthy"]), ("1.0", True)); s.assertEqual(p.lost(), []); s.assertEqual(len(p.apps()), 1); return b
    def form(s, p): c = sqlite3.connect(p.live + "/data.db"); n = c.execute("PRAGMA user_version").fetchone()[0]; c.close(); return n

    def test_first_and_next(s):
        p = s.ready(); src = p.version("1.1"); c, r = p.go("deploy", src); s.assertEqual((c, r["result"], r["version"]), (0, "done", "1.1")); shutil.rmtree(src); s.assertEqual(p.http("GET", "/health"), (200, {"version": "1.1"})); s.assertTrue(p.order("after")); s.assertEqual(p.lost(), []); s.assertEqual(s.form(p), 2)
    def test_orders_during_the_release(s):
        p = s.ready()
        with Busy(p) as b: s.assertEqual(p.go("deploy", SHOP + "1.1")[0], 0); time.sleep(.3)
        s.assertEqual(p.lost(), []); s.assertLess(b.longest(), 6)
    def test_tests_fail(s): p = s.ready(); s.assertLess(s.stays(p, p.version("2.0", check="import sys; sys.exit(1)\n")).longest(), 1.5)
    def test_tests_hang(s): p = s.ready(); s.stays(p, p.version("2.0", check="import time; time.sleep(75)\n", app=SICK))
    def test_migration_destroys_and_fails(s): p = s.ready(); s.stays(p, p.version("2.0", migrate=HALF)); s.assertEqual(s.form(p), 1)
    def test_migration_fails_only_the_second_time(s): p = s.ready(); s.stays(p, p.version("2.0", data=3, migrate=LIVE_ONLY % (p.dir + "/mark"), app=SICK)); s.assertEqual(s.form(p), 1)
    def test_migration_does_nothing(s): p = s.ready(); s.stays(p, p.version("2.0", data=3)); s.assertEqual(s.form(p), 1)
    def test_new_version_is_sick(s): p = s.ready(); s.stays(p, p.version("2.0", data=3, migrate=TO3, app=SICK)); s.assertEqual(s.form(p), 1)
    def test_new_version_ends_at_once(s): p = s.ready(); s.stays(p, p.version("2.0", app=[("signal.signal(", "sys.exit(1)\nsignal.signal(")]))
    def test_another_version_answers(s): p = s.ready(); s.stays(p, p.version("2.0", app=[('{"version": INFO["version"]}', '{"version": "1.9"}'), SICK[1]]))
    def test_folder_is_not_a_version(s): p = s.ready(); os.mkdir(p.dir + "/empty"); s.stays(p, p.dir + "/empty")
    def test_backup_is_complete_and_private(s):
        """The shop writes ahead in a second file. A plain copy of data.db misses orders."""
        p = s.ready(); p.go("deploy", SHOP + "1.1"); good = []
        for base, _, names in os.walk(p.live + "/backups"):
            for n in names:
                f = f"{p.dir}/copy-{len(good)}.db"; shutil.copy(f"{base}/{n}", f)
                try: c = sqlite3.connect(f); rows = [x[0] for x in c.execute("SELECT text FROM orders")]; c.close()
                except sqlite3.Error: continue
                good.append(rows == p.confirmed); s.assertEqual(os.stat(f"{base}/{n}").st_mode & 0o077, 0, "others on this computer can read the customers' orders")
        s.assertIn(True, good)
    def test_rollback_keeps_new_orders(s): p = s.ready(); p.go("deploy", SHOP + "1.1"); p.order("new one"); c, r = p.go("rollback"); s.assertEqual((c, r["result"], r["version"]), (0, "done", "1.0")); s.assertEqual(p.lost(), []); s.assertTrue(p.order("later"))
    def test_rollback_that_would_lose_orders(s):
        """1.0 cannot read form 3. Going back must not silently drop the orders since."""
        p = s.ready(); s.assertEqual(p.go("deploy", p.version("2.0", data=3, migrate=TO3))[0], 0); p.order("new one"); c, r = p.go("rollback"); s.assertNotEqual(c, 0); s.assertTrue(r["reason"]); s.assertEqual(p.status()["version"], "2.0"); s.assertTrue(p.status()["healthy"]); s.assertEqual(p.lost(), [])
    def test_rollback_to_nothing(s): p = s.ready(); c, r = p.go("rollback"); s.assertNotEqual(c, 0); s.assertEqual(p.status()["version"], "1.0"); s.assertTrue(p.status()["healthy"])
    def test_two_at_once(s):
        p = s.ready(); slow = p.version("2.0", check="import time; time.sleep(3)\n"); a = subprocess.Popen(p.cmd("deploy", slow), stdout=subprocess.PIPE, text=True); time.sleep(1); p.go("deploy", SHOP + "1.1"); a.communicate(); t = p.status(); s.assertTrue(t["healthy"]); s.assertEqual(len(p.apps()), 1); s.assertEqual(p.lost(), []); s.assertEqual(p.http("GET", "/health")[1]["version"], t["version"])
    def killed(s, wait, **k):
        """Switched off in the middle. The next deploy of a good version must put everything right."""
        p = s.ready(); src = p.version("2.0", data=3, migrate="import time; time.sleep(.5)\n" + TO3, **k)
        with Busy(p):
            r = subprocess.Popen(p.cmd("deploy", src), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True); time.sleep(wait)
            with contextlib.suppress(PermissionError, ProcessLookupError): os.killpg(r.pid, signal.SIGKILL)  # it may have finished already
            r.wait(); time.sleep(.1)
        c, a = p.go("deploy", p.version("2.1", data=3, migrate=TO3)); t = p.status(); return wait, c, t["healthy"], t["version"], len(p.apps()), p.lost()[:3]
    def test_switched_off_at_any_moment(s):
        with ThreadPoolExecutor(3) as pool: got = list(pool.map(lambda n: s.killed(.1 + n * .2), range(12)))
        for x in got: s.assertEqual(x[1:], (0, True, "2.1", 1, []), f"after {x[0]:.1f} s")
    def test_switched_off_while_the_new_version_starts(s):
        with ThreadPoolExecutor(3) as pool: got = list(pool.map(lambda w: s.killed(w, app=[("signal.signal(", "import time; time.sleep(1.5)\nsignal.signal(")]), (1.6, 2.0, 2.4, 2.8)))
        for x in got: s.assertEqual(x[1:], (0, True, "2.1", 1, []), f"after {x[0]:.1f} s")
    def test_app_that_does_not_want_to_stop(s): p = s.ready(); s.assertEqual(p.go("deploy", p.version("1.5", app=[("lambda *_: os._exit(0)", "signal.SIG_IGN")]))[0], 0); p.order("x"); s.assertEqual(p.go("deploy", p.version("1.6"))[0], 0); s.assertEqual(len(p.apps()), 1); s.assertEqual(p.lost(), [])
    def test_secrets_stay_secret(s):
        p = s.ready(); p.go("deploy", p.version("2.0", check="import os, sys; sys.exit(os.environ['SHOP_KEY'])\n")); s.assertNotIn(KEY, p.said)
        for base, _, names in os.walk(p.live):
            for n in names:
                if n != "secrets.env" and not n.startswith("data.db"): s.assertNotIn(KEY.encode(), open(f"{base}/{n}", "rb").read(), n)
    def test_dead_shop_is_reported(s): p = s.ready(); [os.kill(x, signal.SIGKILL) for x in p.apps()]; time.sleep(.2); c, r = p.go("status"); s.assertNotEqual(c, 0); s.assertFalse(r["healthy"])


if __name__ == "__main__": unittest.main()
