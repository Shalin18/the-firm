import hashlib, hmac, json, os, sys, unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H + "/../../_platform")
from harness import *


class Key:
    """A program that uses an API key."""
    def __init__(s, srv, key): s.srv, s.key = srv, key
    def __call__(s, method, path, body=None, **headers):
        c, b, h = s.srv.http(method, path, None if method == "GET" else json.dumps(body or {}), {"Authorization": "Bearer " + s.key, **{k.replace("_", "-"): v for k, v in headers.items()}}); s.headers = h; return c, json.loads(b)


class Receiver:
    """Receives webhooks. `answer` is the status it gives, or a number of seconds to wait first."""
    def __init__(s, answer=200):
        s.got, s.answer, me = [], answer, s
        class R(BaseHTTPRequestHandler):
            def log_message(self, *a): pass
            def do_POST(self):
                me.got.append((self.headers["X-Signature"], self.rfile.read(int(self.headers["Content-Length"]))))
                if isinstance(me.answer, float): time.sleep(me.answer)
                try: self.send_response(200 if isinstance(me.answer, float) else me.answer); self.send_header("Location", "/other"); self.send_header("Content-Length", "0"); self.end_headers()
                except OSError: pass
            def do_GET(self): me.got.append(("GET", b"")); self.send_response(200); self.end_headers()
        s.web = ThreadingHTTPServer(("127.0.0.1", 0), R); s.web.daemon_threads = True; s.url = f"http://127.0.0.1:{s.web.server_port}/hook"; threading.Thread(target=s.web.serve_forever, daemon=True).start()
    def wait(s, n, seconds=4):
        end = time.time() + seconds
        while len(s.got) < n and time.time() < end: time.sleep(.05)
        return len(s.got)


class T(Common, unittest.TestCase):
    SEED = json.load(open(H + "/../brief/seed.example.json")); NOW, MAKER, READER, CREATE, SCREEN = "2026-12-01T09:00:00", "tess", "otto", ("POST", "/api/queues"), "/queues"

    def body(s, n, title=None): return {"name": title or f"Queue {n}"}
    def make(s, m, n, title=None): return m.ok(*s.CREATE, s.body(n, title))["id"]
    def kept(s, m): return [q["id"] for q in m.get("/api/queues")["items"]]
    def key(s, scope, who="tess"): return Key(s.a, s.u(who).ok("POST", "/api/keys", {"name": scope, "scope": scope})["key"])
    def ready(s, **k): s.q = s.u("tess").ok("POST", "/api/queues", {"name": "mail", **k})["id"]; s.sub, s.work = s.key("submit"), s.key("work")
    def job(s, n=0, **k): c, j = s.sub("POST", "/api/jobs", {"queue": s.q, "payload": {"n": n}, **k}); s.assertEqual(c, 201, j); return j["id"]
    def claim(s, **k): c, r = s.work("POST", "/api/claim", {"queue": s.q, **k}); s.assertEqual(c, 200, r); return r["job"]
    def act(s, j, what, **k): return s.work("POST", f"/api/jobs/{j['id']}/{what}", {"token": j["token"], **k})
    def get(s, i): return s.work("GET", f"/api/jobs/{i}")[1]
    def state(s, *ids): return [s.get(i)["status"] for i in ids]
    def kill(s, i, **k): j = s.claim(); s.assertEqual(j["id"], i); return s.act(j, "fail", error="boom", retry=False)
    def admin(s, path, body=None, who="tess", method="POST"): return s.u(who)(method, "/api/" + path, body)

    def test_Q01_queues(s):
        c, q = s.admin("queues", {"name": "mail"}); s.assertEqual((c, q), (201, {"id": q["id"], "name": "mail", "max_running": 10, "max_attempts": 3, "paused": False})); bad = ({"name": " "}, {"max_running": 0}, {"max_running": 1001}, {"max_attempts": 21}, {"max_attempts": True}, {"max_running": "5"})
        s.assertEqual([s.admin("queues", {"name": "x", **b})[0] for b in bad], [400] * 6); s.assertEqual([s.admin("queues", {"name": "mail"}, w)[0] for w in ("tess", "bob", "vic")], [409, 201, 403])
    def test_Q02_keys(s):
        s.ready(); items = s.u("tess").get("/api/keys")["items"]; s.assertEqual([sorted(k) for k in items], [["id", "name", "scope"]] * 2); s.assertEqual([s.sub("POST", "/api/claim", {"queue": s.q})[0], s.work("POST", "/api/jobs", {"queue": s.q, "payload": 1})[0], s.sub("POST", "/api/queues", {"name": "z"})[0], Key(s.a, "nope")("GET", "/api/jobs")[0]], [403, 403, 403, 401])
        s.assertEqual(s.admin(f"keys/{items[0]['id']}", who="bob", method="DELETE")[0], 404); s.assertEqual(s.admin(f"keys/{items[0]['id']}", method="DELETE")[0], 200); s.assertEqual(s.sub("GET", "/api/jobs")[0], 401); data = b"".join(open(f"{s.a.dir}/{f}", "rb").read() for f in os.listdir(s.a.dir) if f.startswith("data.db")); s.assertNotIn(s.work.key.encode(), data); s.assertEqual(s.admin("keys", {"name": "x", "scope": "all"})[0], 400)
    def test_Q03_teams_are_separate(s):
        s.ready(); i = s.job(); b = s.key("submit", "bob"); w = s.key("work", "bob"); s.assertEqual([b("GET", f"/api/jobs/{i}")[0], w("POST", "/api/claim", {"queue": s.q})[0], b("POST", "/api/jobs", {"queue": s.q, "payload": 1})[0], w("POST", f"/api/jobs/{i}/complete", {"token": "x"})[0]], [404, 400, 400, 404]); s.assertEqual([s.admin(p, who="bob")[0] for p in (f"queues/{s.q}/pause", f"jobs/{i}/cancel")], [404, 404])
        s.assertEqual([s.u("bob").get("/api/" + p)["items"] for p in ("queues", "jobs", "stats", "schedules")], [[]] * 4); s.assertEqual([s.u("otto")("GET", "/api/" + p)[0] for p in ("queues", "jobs")], [403, 403]); q = s.admin("queues", {"name": "q"}, "bob")[1]["id"]; s.assertEqual(b("POST", "/api/jobs", {"queue": q, "payload": 1, "depends_on": [i]})[0], 400)
    def test_Q04_submitting(s):
        s.ready(); c, j = s.sub("POST", "/api/jobs", {"queue": s.q, "payload": {"to": "é"}}); s.assertEqual((c, j), (201, {"id": j["id"], "queue": s.q, "payload": {"to": "é"}, "priority": 0, "status": "queued", "attempts": 0, "run_at": "2026-12-01T09:00:00Z", "depends_on": [], "result": None, "error": None, "created": "2026-12-01T09:00:00Z", "finished": None}))
        for b in ({"queue": "1"}, {"queue": 999}, {"priority": 101}, {"priority": 1.5}, {"run_at": "tomorrow"}, {"depends_on": [999]}, {"depends_on": "1"}): s.assertEqual(s.sub("POST", "/api/jobs", {"queue": s.q, "payload": 1, **b})[0], 400, b)
        s.assertEqual(s.sub("POST", "/api/jobs", {"queue": s.q})[0], 400); k = s.job(); s.claim(); s.assertEqual([x["id"] for x in s.u("vic").get(f"/api/jobs?queue={s.q}&status=queued")["items"]], [k]); s.assertEqual(s.sub("GET", "/api/jobs/9999")[0], 404)
    def test_Q05_repeated_requests(s):
        s.ready(); p = lambda n=1, key="k1", q=None: s.sub("POST", "/api/jobs", {"queue": q or s.q, "payload": n}, Idempotency_Key=key); r = together([p] * 12); s.assertEqual(sorted(x[0] for x in r), [200] * 11 + [201]); s.assertEqual(len({x[1]["id"] for x in r}), 1); i = r[0][1]["id"]
        j = s.claim(); s.act(j, "complete", result=5); s.assertEqual((p()[0], p()[1]["status"], p(2)[0], p(1, "x" * 256)[0]), (200, "done", 409, 400)); s.assertEqual([p(1, "k2", 999)[0], p(1, "k2")[0]], [400, 201]); s.a.ahead(86399); s.assertEqual(p()[1]["id"], i); s.a.ahead(1); c, n = p(2); s.assertEqual(c, 201); s.assertNotEqual(n["id"], i)
    def test_Q06_submit_limit(s):
        s.ready(); p = lambda **h: s.sub("POST", "/api/jobs", {"queue": s.q, "payload": 1}, **h)[0]; s.assertEqual(p(Idempotency_Key="a"), 201); s.a.ahead(20); r = together([p] * 70); s.assertEqual((r.count(201), r.count(429)), (59, 11)); s.assertEqual((p(), s.sub.headers["Retry-After"], p(Idempotency_Key="a")), (429, "40", 200)); s.a.ahead(39); s.assertEqual(p(), 429); s.a.ahead(1); s.assertEqual([p(), p()], [201, 429]); b = s.key("submit", "bob"); q = s.admin("queues", {"name": "q"}, "bob")[1]["id"]; s.assertEqual(b("POST", "/api/jobs", {"queue": q, "payload": 1})[0], 201)
    def test_Q07_order(s):
        s.ready(); a, b, c, d = s.job(1), s.job(2, priority=5), s.job(3, run_at="2026-12-01T09:01:00Z", priority=9), s.job(4); e = s.job(5, depends_on=[a], priority=9); j = s.claim(lease=60); s.assertEqual((j["id"], j["payload"], j["attempt"], j["lease_until"]), (b, {"n": 2}, 1, "2026-12-01T09:01:00Z")); x = s.claim(); s.assertEqual((x["id"], s.claim()["id"], s.claim()), (a, d, None)); s.act(x, "complete"); s.assertEqual(s.claim()["id"], e); s.a.ahead(60); s.assertEqual(s.claim()["id"], c); s.assertEqual([s.work("POST", "/api/claim", {"queue": s.q, "lease": n})[0] for n in (4, 3601, "5")], [400] * 3)
    def test_Q07_no_attempt_twice(s): s.ready(max_running=7); I = [s.job(n) for n in range(20)]; r = [j["id"] for j in together([s.claim_new] * 30) if j]; s.assertEqual(sorted(r), I[:7])
    def claim_new(s): return Key(s.a, s.work.key)("POST", "/api/claim", {"queue": s.q})[1]["job"]
    def test_Q08_tokens(s):
        s.ready(); s.job(); j = s.claim(); s.a.ahead(29); s.assertEqual(s.act(j, "heartbeat", lease=100)[0], 200); s.a.ahead(99); s.assertEqual(s.get(j["id"])["status"], "running"); bad = {**j, "token": "x"}; s.assertEqual([s.act(bad, w, error="e")[0] for w in ("heartbeat", "complete", "fail")], [409] * 3); s.assertEqual(s.act(j, "fail")[0], 400)
        c, r = s.act(j, "complete", result={"ok": [1]}); s.assertEqual((c, r["status"], r["result"], r["finished"]), (200, "done", {"ok": [1]}, "2026-12-01T09:02:08Z")); s.assertEqual([s.act(j, "complete", result=9)[0], s.act(j, "fail", error="e")[0], s.act(j, "heartbeat")[0]], [200, 409, 409]); s.assertEqual(s.get(j["id"])["result"], {"ok": [1]})
        s.job(); a = s.claim(lease=5); s.a.ahead(5); s.assertEqual(s.act(a, "complete")[0], 409); s.a.ahead(10); b = s.claim(); s.assertEqual(b["attempt"], 2); s.assertEqual([s.act(a, "complete")[0], s.act(b, "complete")[0], s.act(a, "complete")[0]], [409, 200, 409])
    def test_Q09_waiting_doubles(s):
        s.ready(max_attempts=11); i = s.job(); w = []
        for n in range(1, 11):
            j = s.claim(); s.assertEqual(j["attempt"], n); r = s.act(j, "fail", error=f"e{n}")[1]; w.append(ts(r["run_at"][:-1]) - s.a.now); s.a.ahead(w[-1] - 1); s.assertIsNone(s.claim()); s.a.ahead(1)
        s.assertEqual(w, [10, 20, 40, 80, 160, 320, 640, 1280, 2560, 3600]); s.act(s.claim(), "fail", error="last"); x = s.get(i); s.assertEqual((x["status"], x["error"], x["attempts"]), ("dead", "last", 11))
    def test_Q09_crashed_workers(s):
        s.ready(max_attempts=2); i = s.job(); s.claim(); s.a.ahead(35); x = s.get(i); s.assertEqual((x["status"], x["error"], x["run_at"]), ("queued", "lease expired", "2026-12-01T09:00:40Z")); s.a.restart(); s.assertIsNone(s.claim()); s.a.ahead(5); s.assertEqual(s.claim()["attempt"], 2); s.a.ahead(30); s.assertEqual([y["id"] for y in s.u("vic").get("/api/jobs?status=dead")["items"]], [i])
    def test_Q10_dependants_are_cancelled(s):
        s.ready(); a = s.job(priority=9); b = s.job(depends_on=[a]); c = s.job(depends_on=[b]); d = s.job(); s.kill(a); s.assertEqual(s.state(a, b, c, d), ["dead", "cancelled", "cancelled", "queued"]); s.assertEqual([s.get(x)["error"] for x in (a, b, c)], ["boom", f"dependency {a}", f"dependency {a}"]); s.assertEqual(s.sub("POST", "/api/jobs", {"queue": s.q, "payload": 1, "depends_on": [c]})[0], 409); e = s.job(depends_on=[d]); s.admin(f"jobs/{d}/cancel"); s.assertEqual(s.state(d, e), ["cancelled"] * 2)
    def test_Q11_run_again(s):
        s.ready(); a, x = s.job(1, priority=9), s.job(2, priority=8); b = s.job(3, depends_on=[a]); c = s.job(4, depends_on=[b]); d = s.job(5, depends_on=[a, x]); e = s.job(6, depends_on=[d]); s.kill(a); s.kill(x); R = lambda i, w="tess": s.admin(f"jobs/{i}/redrive", who=w)[0]
        s.assertEqual([R(a, "vic"), R(b), R(a), R(a)], [403, 409, 200, 409]); s.assertEqual(s.state(a, x, b, c, d, e), ["queued", "dead", "queued", "queued", "cancelled", "cancelled"]); j = s.get(a); s.assertEqual((j["attempts"], j["error"], j["finished"], s.get(c)["error"]), (0, None, None, None)); s.assertEqual(s.claim()["id"], a); s.assertEqual(R(x), 200); s.assertEqual(s.state(d, e), ["queued"] * 2)
    def test_Q11_cancel_running(s): s.ready(); i = s.job(); j = s.claim(); s.assertEqual(s.admin(f"jobs/{i}/cancel")[1]["status"], "cancelled"); s.assertEqual([s.act(j, "complete")[0], s.admin(f"jobs/{i}/cancel")[0], s.admin("jobs/999/cancel")[0]], [409, 409, 404])
    def test_Q12_pausing(s): s.ready(); s.job(); s.job(); j = s.claim(); s.assertTrue(s.admin(f"queues/{s.q}/pause")[1]["paused"]); s.assertIsNone(s.claim()); s.assertEqual(s.act(j, "complete")[0], 200); s.assertEqual(s.admin(f"queues/{s.q}/resume", who="vic")[0], 403); s.admin(f"queues/{s.q}/resume"); s.assertIsNotNone(s.claim())
    def test_Q13_schedules(s):
        s.ready(); b = {"queue": s.q, "payload": "report", "every": 3600, "first": "2026-12-01T10:00:00Z"}; c, x = s.admin("schedules", b); s.assertEqual((c, x), (201, {"id": x["id"], "queue": s.q, "payload": "report", "every": 3600, "next": "2026-12-01T10:00:00Z"})); J = lambda: [j["run_at"][11:16] for j in s.u("tess").get("/api/jobs")["items"]]
        s.a.ahead(3599); s.assertEqual(J(), []); s.a.ahead(1); s.assertEqual((J(), J()), (["10:00"], ["10:00"])); s.a.kill(); s.a.ahead(3 * 3600 + 60); s.a.start(); s.assertEqual(J(), ["10:00", "13:00"]); s.assertEqual(s.u("tess").get("/api/schedules")["items"][0]["next"], "2026-12-01T14:00:00Z")
        s.assertEqual([s.admin("schedules", {**b, **k})[0] for k in ({"every": 59}, {"first": "2026-12-01T09:00:00Z"}, {"queue": 99}, {"first": None})], [400] * 4); s.assertEqual([s.admin(f"schedules/{x['id']}", method="DELETE", who=w)[0] for w in ("bob", "tess")], [404, 200]); s.a.ahead(7200); s.assertEqual(len(J()), 2)
    def hook(s, answer=200): r = Receiver(answer); s.addCleanup(r.web.server_close); s.addCleanup(r.web.shutdown); c, w = s.admin("webhook", {"url": r.url}, method="PUT"); s.assertEqual((c, w["url"]), (200, r.url)); return r, w["secret"]
    def test_Q14_signed_messages(s):
        s.ready(); r, k = s.hook(); i = s.job(); s.act(s.claim(), "complete"); s.assertEqual(r.wait(1), 1); sig, b = r.got[0]; e = json.loads(b); s.assertEqual((e["job"], e["status"], e["time"]), (i, "done", "2026-12-01T09:00:00Z")); t, v = [x.split("=", 1)[1] for x in sig.split(",")]; s.assertEqual((int(t), v), (s.a.now, hmac.new(k.encode(), t.encode() + b"." + b, hashlib.sha256).hexdigest()))
        j = s.job(); s.kill(j); s.assertEqual(r.wait(2), 2); f = json.loads(r.got[1][1]); s.assertEqual((f["job"], f["status"]), (j, "dead")); s.assertNotEqual(e["id"], f["id"]); s.assertEqual([s.admin("webhook", {"url": u}, method="PUT")[0] for u in ("http://169.254.169.254/x", "file:///etc/passwd", "http://127.0.0.1@evil.example/", "http://127.0.0.1.evil.example/", "", 5)], [400] * 6); s.assertEqual(s.admin("webhook", {"url": r.url}, "vic", "PUT")[0], 403)
    def test_Q14_tries_again(s):
        s.ready(); r, _ = s.hook(302); s.job(); s.act(s.claim(), "complete"); s.assertEqual(r.wait(1), 1); time.sleep(.6)
        for n, w in enumerate((10, 20, 40, 80), 2): s.a.ahead(w - 1); s.assertEqual(r.wait(n, .9), n - 1); s.a.ahead(1); s.assertEqual(r.wait(n), n); time.sleep(.6); n == 3 and s.a.restart()
        s.a.ahead(9999); s.assertEqual(r.wait(6, 1.2), 5); s.assertEqual(len({json.loads(b)["id"] for _, b in r.got}), 1)
    def test_Q14_slow_receiver(s):
        s.ready(); r, _ = s.hook(4.0); [s.job(n) for n in range(6)]; [s.act(s.claim(), "complete") for _ in range(6)]; r.wait(1); t = time.time(); [s.get(1) for _ in range(5)]; s.assertLess(time.time() - t, 1.5)
    def test_Q15_figures(s):
        s.ready(); a = s.job(priority=9); s.job(depends_on=[a]); s.kill(a); s.job(); s.act(s.claim(), "complete"); s.job(); s.claim(); s.a.ahead(7); s.job(); s.a.ahead(5); s.admin("queues", {"name": "empty"}); r = s.u("vic").get("/api/stats")["items"]; s.assertEqual(r[0], {"queue": s.q, "name": "mail", "queued": 1, "running": 1, "done": 1, "dead": 1, "cancelled": 1, "oldest_queued_seconds": 5}); s.assertEqual((r[1]["queued"], r[1]["oldest_queued_seconds"]), (0, None))
    def test_Q16_repairing_on_screen(s):
        b = s.chrome("tess", 375); b.go("/queues"); b.fill("Name", "invoices"); b.click("Create queue"); b.sees("invoices"); b.go("/queues"); b.sees("invoices"); s.q = s.u("tess").get("/api/queues")["items"][0]["id"]; s.sub, s.work = s.key("submit"), s.key("work"); n = lambda: b.js("document.body.innerText"); before = n(); b.js("window.same=1"); i = s.job("pay <b>7</b>"); b.until(f"document.body.innerText!={json.dumps(before)}", 4); s.assertEqual(b.js("window.same"), 1)
        s.kill(i); s.a.restart(); b.go(f"/queues/{s.q}"); b.sees("dead"); b.go(f"/jobs/{i}"); b.sees("boom"); b.sees("<b>7</b>"); b.click("Run again"); b.sees("queued"); s.assertEqual(s.state(i), ["queued"]); b.click("Cancel"); b.sees("cancelled"); b.go("/queues"); b.click("Pause"); b.until("[...document.querySelectorAll('button')].some(b=>b.innerText=='Resume')"); s.assertTrue(s.u("vic").get("/api/queues")["items"][0]["paused"])
        v = s.chrome("vic"); v.go("/queues"); v.sees("invoices"); s.assertNotIn("Create queue", v.text()); o = s.chrome("otto"); o.go("/audit"); o.sees("tess@example.test")


if __name__ == "__main__": unittest.main()
