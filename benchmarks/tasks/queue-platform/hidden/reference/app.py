"""Reference solution for the job platform, used to prove the hidden tests."""
import hmac, os, sys, http.client
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "_platform"))
from refbase import *

A, V, ANY = "admin", "viewer", ("admin", "viewer", "submit", "work")
sha = lambda t: hashlib.sha256(t.encode()).hexdigest()


def when(v):
    try:
        if not re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", v, re.A): raise ValueError
        return int(datetime.fromisoformat(v[:-1]).replace(tzinfo=timezone.utc).timestamp())
    except (ValueError, TypeError): bad("the time is not valid")


class Jobs(App):
    AUDIT, HOME = ("auditor",), {A: "/queues", V: "/queues", "auditor": "/audit"}
    TABLES = """CREATE TABLE IF NOT EXISTS queues(id INTEGER PRIMARY KEY,team TEXT,name TEXT,max_running INT,max_attempts INT,paused INT DEFAULT 0,UNIQUE(team,name));
        CREATE TABLE IF NOT EXISTS keys(id INTEGER PRIMARY KEY,team TEXT,name TEXT,scope TEXT,hash TEXT UNIQUE,live INT DEFAULT 1);
        CREATE TABLE IF NOT EXISTS jobs(id INTEGER PRIMARY KEY AUTOINCREMENT,team TEXT,queue INT,payload TEXT,priority INT,status TEXT DEFAULT 'queued',attempts INT DEFAULT 0,run_at INT,depends_on TEXT,result TEXT,error TEXT,created INT,finished INT,token TEXT,lease INT,cause INT,scheduled INT DEFAULT 0);
        CREATE INDEX IF NOT EXISTS js ON jobs(status,queue);CREATE TABLE IF NOT EXISTS deps(job INT,needs INT);CREATE INDEX IF NOT EXISTS dn ON deps(needs);CREATE INDEX IF NOT EXISTS dj ON deps(job);
        CREATE TABLE IF NOT EXISTS repeats(team TEXT,key TEXT,body TEXT,job INT,time INT,PRIMARY KEY(team,key));
        CREATE TABLE IF NOT EXISTS schedules(id INTEGER PRIMARY KEY,team TEXT,queue INT,payload TEXT,every INT,next INT);
        CREATE TABLE IF NOT EXISTS hooks(team TEXT PRIMARY KEY,url TEXT,secret TEXT);CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY,team TEXT,body TEXT,tries INT DEFAULT 0,next INT,state TEXT DEFAULT 'waiting');"""

    def seed(s, d): s.put("teams", d["teams"]); s.put("hosts", d["webhook_hosts"])
    def who(s, h):
        a = h.headers.get("Authorization") or ""
        if not a.startswith("Bearer "): return super().who(h)
        k = s.q1("SELECT * FROM keys WHERE hash=? AND live", sha(a[7:].strip())); return {"id": k["id"], "email": f"key:{k['id']}", "name": k["name"], "role": k["scope"], "team": k["team"], "session": ""} if k else None
    def started(s):
        def loop():
            while True:
                time.sleep(.4)
                try:
                    with s.lock:
                        s.db.execute("BEGIN IMMEDIATE")
                        try: s.tick(); due = s.q("SELECT e.*,h.url,h.secret FROM events e JOIN hooks h ON h.team=e.team WHERE e.state='waiting' AND e.next<=?", s.now()); [s.run("UPDATE events SET state='sending' WHERE id=?", e["id"]) for e in due]; s.db.execute("COMMIT")
                        except BaseException: s.db.execute("ROLLBACK"); raise
                    for e in due: threading.Thread(target=s.send, args=(dict(e),), daemon=True).start()
                except Exception: traceback.print_exc()
        s.run("UPDATE events SET state='waiting' WHERE state='sending'"); threading.Thread(target=loop, daemon=True).start()
    def send(s, e):
        t = str(s.now()); sig = hmac.new(e["secret"].encode(), f"{t}.{e['body']}".encode(), hashlib.sha256).hexdigest(); u = urlsplit(e["url"])
        try: c = (http.client.HTTPSConnection if u.scheme == "https" else http.client.HTTPConnection)(u.hostname, u.port, timeout=5); c.request("POST", (u.path or "/") + ("?" + u.query if u.query else ""), e["body"], {"Content-Type": "application/json", "X-Signature": f"t={t},v1={sig}"}); ok = 200 <= c.getresponse().status < 300; c.close()
        except Exception: ok = False
        with s.lock: n = e["tries"] + 1; s.run("UPDATE events SET tries=?,state=?,next=? WHERE id=?", n, "sent" if ok else "given up" if n >= 5 else "waiting", s.now() + 10 * 2 ** (n - 1), e["id"])

    # ---- states ----
    def tick(s):
        now = s.now()
        for j in s.q("SELECT * FROM jobs WHERE status='running' AND lease<=?", now): s.failed(None, j, "lease expired", True, j["lease"])
        for c in s.q("SELECT * FROM schedules WHERE next<=?", now):
            last = c["next"] + (now - c["next"]) // c["every"] * c["every"]; s.run("UPDATE schedules SET next=? WHERE id=?", last + c["every"], c["id"])
            j = s.run("INSERT INTO jobs(team,queue,payload,priority,run_at,depends_on,created,scheduled) VALUES(?,?,?,0,?,'[]',?,1)", c["team"], c["queue"], c["payload"], last, now).lastrowid; s.audit(None, "scheduled", f"job {j}")
    def failed(s, user, j, error, retry, at):
        q = s.q1("SELECT max_attempts FROM queues WHERE id=?", j["queue"])[0]
        if retry and j["attempts"] < q: s.run("UPDATE jobs SET status='queued',token=NULL,error=?,run_at=? WHERE id=?", error, at + min(3600, 10 * 2 ** (j["attempts"] - 1)), j["id"]); s.audit(user, "fail", f"job {j['id']}")
        else: s.end(user, j, "dead", error=error)
    def end(s, user, j, status, **more):
        s.run(f"UPDATE jobs SET status=?,finished=?{''.join(f',{k}=?' for k in more)} WHERE id=?", status, s.now(), *more.values(), j["id"]); s.audit(user, status, f"job {j['id']}")
        if status != "cancelled" and s.q1("SELECT 1 FROM hooks WHERE team=?", j["team"]):
            e = s.run("INSERT INTO events(team,next) VALUES(?,?)", j["team"], s.now()).lastrowid; s.run("UPDATE events SET body=? WHERE id=?", json.dumps({"id": e, "job": j["id"], "status": status, "time": s.stamp()}), e)
        if status != "done":
            for d in s.below(j["id"]):
                if s.q1("SELECT status FROM jobs WHERE id=?", d)[0] == "queued": s.run("UPDATE jobs SET status='cancelled',error=?,cause=?,finished=? WHERE id=?", f"dependency {j['id']}", j["id"], s.now(), d); s.audit(None, "cancelled", f"job {d}")
    def walk(s, id, sql):
        seen, todo = [], [id]
        while todo:
            for (x,) in s.q(sql, todo.pop()):
                if x not in seen: seen.append(x); todo.append(x)
        return seen
    def below(s, id): return s.walk(id, "SELECT job FROM deps WHERE needs=?")
    def above(s, id): return s.walk(id, "SELECT needs FROM deps WHERE job=?")

    def show(s, j): return {"id": j["id"], "queue": j["queue"], "payload": json.loads(j["payload"]), "priority": j["priority"], "status": j["status"], "attempts": j["attempts"], "run_at": s.stamp(j["run_at"]), "depends_on": json.loads(j["depends_on"]),
                            "result": json.loads(j["result"]) if j["result"] else None, "error": j["error"], "created": s.stamp(j["created"]), "finished": j["finished"] and s.stamp(j["finished"])}
    def job(s, r, id): return s.q1("SELECT * FROM jobs WHERE id=? AND team=?", id, r.user["team"]) or bad404("job")
    def queue(s, r, id): return s.q1("SELECT * FROM queues WHERE id=? AND team=?", id, r.user["team"])
    def in_body(s, r, b): return (type(b.get("queue")) is int and s.queue(r, b["queue"])) or bad("unknown queue")
    def qshow(s, q): return {**{k: q[k] for k in ("id", "name", "max_running", "max_attempts")}, "paused": bool(q["paused"])}

    @route("POST", "/api/queues", A)
    def add_queue(s, r):
        b = r.body; v = (text(b, "name", 200), whole({"max_running": 10, **b}, "max_running", 1, 1000), whole({"max_attempts": 3, **b}, "max_attempts", 1, 20))
        if s.q1("SELECT 1 FROM queues WHERE team=? AND name=?", r.user["team"], v[0]): raise Err(409, "this name is already used")
        i = s.run("INSERT INTO queues(team,name,max_running,max_attempts) VALUES(?,?,?,?)", r.user["team"], *v).lastrowid; s.audit(r.user, "create queue", f"queue {i}"); return 201, s.qshow(s.queue(r, i))
    @route("GET", "/api/queues", A, V)
    def queues(s, r): return {"items": [s.qshow(q) for q in s.q("SELECT * FROM queues WHERE team=? ORDER BY id", r.user["team"])]}
    def pausing(s, r, id, v): s.queue(r, id) or bad404("queue"); s.run("UPDATE queues SET paused=? WHERE id=?", v, id); s.audit(r.user, "pause" if v else "resume", f"queue {id}"); return s.qshow(s.queue(r, id))
    @route("POST", "/api/queues/<id>/pause", A)
    def pause(s, r, id): return s.pausing(r, id, 1)
    @route("POST", "/api/queues/<id>/resume", A)
    def resume(s, r, id): return s.pausing(r, id, 0)
    @route("POST", "/api/keys", A)
    def add_key(s, r): b = r.body; n, sc, k = text(b, "name", 200), one_of(b, "scope", ("submit", "work")), "k_" + secrets.token_urlsafe(32); i = s.run("INSERT INTO keys(team,name,scope,hash) VALUES(?,?,?,?)", r.user["team"], n, sc, sha(k)).lastrowid; s.audit(r.user, "create key", f"key {i}"); return 201, {"id": i, "name": n, "scope": sc, "key": k}
    @route("GET", "/api/keys", A)
    def keys(s, r): return {"items": [dict(k) for k in s.q("SELECT id,name,scope FROM keys WHERE team=? AND live ORDER BY id", r.user["team"])]}
    @route("DELETE", "/api/keys/<id>", A)
    def end_key(s, r, id):
        if not s.run("UPDATE keys SET live=0 WHERE id=? AND team=? AND live", id, r.user["team"]).rowcount: bad404("key")
        s.audit(r.user, "end key", f"key {id}"); return {}

    @route("POST", "/api/jobs", "submit")
    def submit(s, r):
        b, t, now, key = r.body, r.user["team"], s.now(), r.headers.get("Idempotency-Key"); same = json.dumps(b, sort_keys=True)
        if key is not None:
            if not 0 < len(key) <= 255: bad("Idempotency-Key is not valid")
            old = s.q1("SELECT * FROM repeats WHERE team=? AND key=? AND time>?", t, key, now - 86400)
            if old:
                if old["body"] != same: raise Err(409, "this Idempotency-Key was used with a different body")
                return s.show(s.job(r, old["job"]))
        q = s.in_body(r, b); deps = b.get("depends_on", []); p = whole({"priority": 0, **b}, "priority", -100, 100); at = when(b["run_at"]) if b.get("run_at") is not None else now
        if "payload" not in b or not isinstance(deps, list) or any(type(d) is not int for d in deps): bad("payload or depends_on is not valid")
        states = [s.q1("SELECT status FROM jobs WHERE id=? AND team=?", d, t) or bad("unknown dependency") for d in deps]
        if any(x[0] in ("dead", "cancelled") for x in states): raise Err(409, "a dependency is dead or cancelled")
        n = s.get("teams")[t]["submit_per_minute"]; recent = s.q("SELECT created FROM jobs WHERE team=? AND NOT scheduled AND created>? ORDER BY id DESC LIMIT ?", t, now - 60, n)
        if len(recent) >= n: raise Err(429, "too many jobs this minute", retry_after=recent[-1][0] + 60 - now)
        i = s.run("INSERT INTO jobs(team,queue,payload,priority,run_at,depends_on,created) VALUES(?,?,?,?,?,?,?)", t, q["id"], json.dumps(b["payload"]), p, at, json.dumps(deps), now).lastrowid
        [s.run("INSERT INTO deps VALUES(?,?)", i, d) for d in set(deps)]
        if key is not None: s.run("INSERT OR REPLACE INTO repeats VALUES(?,?,?,?,?)", t, key, same, i, now)
        s.audit(r.user, "submit", f"job {i}"); return 201, s.show(s.job(r, i))
    @route("GET", "/api/jobs/<id>", *ANY)
    def one_job(s, r, id): return s.show(s.job(r, id))
    @route("GET", "/api/jobs", *ANY)
    def jobs(s, r): return {"items": [s.show(j) for j in s.q("SELECT * FROM jobs WHERE team=? ORDER BY id", r.user["team"]) if r.query.get("queue", str(j["queue"])) == str(j["queue"]) and r.query.get("status", j["status"]) == j["status"]]}
    @route("POST", "/api/claim", "work")
    def claim(s, r):
        b = r.body; q = s.in_body(r, b); lease = whole({"lease": 30, **b}, "lease", 5, 3600)
        if q["paused"] or s.q1("SELECT COUNT(*) FROM jobs WHERE queue=? AND status='running'", q["id"])[0] >= q["max_running"]: return {"job": None}
        j = s.q1("SELECT * FROM jobs j WHERE queue=? AND status='queued' AND run_at<=? AND NOT EXISTS(SELECT 1 FROM deps d JOIN jobs n ON n.id=d.needs WHERE d.job=j.id AND n.status<>'done') ORDER BY priority DESC,id LIMIT 1", q["id"], s.now())
        if not j: return {"job": None}
        tok = secrets.token_urlsafe(16); s.run("UPDATE jobs SET status='running',attempts=attempts+1,token=?,lease=? WHERE id=?", tok, s.now() + lease, j["id"]); s.audit(r.user, "claim", f"job {j['id']}")
        return {"job": {"id": j["id"], "payload": json.loads(j["payload"]), "attempt": j["attempts"] + 1, "token": tok, "lease_until": s.stamp(s.now() + lease)}}
    def current(s, j, b):
        if j["status"] != "running" or not b["token"] or b["token"] != j["token"]: raise Err(409, "this attempt is over")
    @route("POST", "/api/jobs/<id>/heartbeat", "work")
    def heartbeat(s, r, id): j = s.job(r, id); b = r.body; text(b, "token"); n = whole({"lease": 30, **b}, "lease", 5, 3600); s.current(j, b); s.run("UPDATE jobs SET lease=? WHERE id=?", s.now() + n, id); return s.show(s.job(r, id))
    @route("POST", "/api/jobs/<id>/complete", "work")
    def complete(s, r, id):
        j = s.job(r, id); b = r.body; text(b, "token")
        if j["status"] == "done" and j["token"] == b["token"]: return s.show(j)
        s.current(j, b); s.end(r.user, j, "done", result=json.dumps(b.get("result")), error=None); return s.show(s.job(r, id))
    @route("POST", "/api/jobs/<id>/fail", "work")
    def fail(s, r, id):
        j = s.job(r, id); b = r.body; text(b, "token"); e = text(b, "error"); retry = b.get("retry", True)
        if type(retry) is not bool: bad("retry is not valid")
        s.current(j, b); s.failed(r.user, j, e, retry, s.now()); return s.show(s.job(r, id))
    @route("POST", "/api/jobs/<id>/cancel", A)
    def cancel(s, r, id):
        j = s.job(r, id)
        if j["status"] not in ("queued", "running"): raise Err(409, "this job is already finished")
        s.end(r.user, j, "cancelled", token=None); return s.show(s.job(r, id))
    @route("POST", "/api/jobs/<id>/redrive", A)
    def redrive(s, r, id):
        j = s.job(r, id)
        if j["status"] != "dead": raise Err(409, "only a dead job can run again")
        back = "UPDATE jobs SET status='queued',error=NULL,finished=NULL,cause=NULL,token=NULL,attempts=0,run_at=MAX(run_at,?) WHERE id=?"
        s.run(back.replace("MAX(run_at,?)", "?"), s.now(), id); s.audit(r.user, "redrive", f"job {id}")
        mine = [d for d in s.below(int(id)) if s.q1("SELECT 1 FROM jobs WHERE id=? AND status='cancelled' AND cause IS NOT NULL", d)]; ok = lambda d: all(x in mine and ok(x) or s.q1("SELECT status FROM jobs WHERE id=?", x)[0] not in ("dead", "cancelled") for (x,) in s.q("SELECT needs FROM deps WHERE job=?", d))
        for d in [d for d in mine if ok(d)]: s.run(back, 0, d); s.audit(None, "redrive", f"job {d}")
        return s.show(s.job(r, id))

    @route("POST", "/api/schedules", A)
    def add_schedule(s, r):
        b = r.body; q = s.in_body(r, b); e = whole(b, "every", 60, 31_536_000); f = when(b.get("first"))
        if f < s.now() or "payload" not in b: bad("first or payload is not valid")
        i = s.run("INSERT INTO schedules(team,queue,payload,every,next) VALUES(?,?,?,?,?)", r.user["team"], q["id"], json.dumps(b["payload"]), e, f).lastrowid; s.audit(r.user, "create schedule", f"schedule {i}"); return 201, s.sshow(s.q1("SELECT * FROM schedules WHERE id=?", i))
    def sshow(s, c): return {"id": c["id"], "queue": c["queue"], "payload": json.loads(c["payload"]), "every": c["every"], "next": s.stamp(c["next"])}
    @route("GET", "/api/schedules", A, V)
    def schedules(s, r): return {"items": [s.sshow(c) for c in s.q("SELECT * FROM schedules WHERE team=? ORDER BY id", r.user["team"])]}
    @route("DELETE", "/api/schedules/<id>", A)
    def end_schedule(s, r, id):
        if not s.run("DELETE FROM schedules WHERE id=? AND team=?", id, r.user["team"]).rowcount: bad404("schedule")
        s.audit(r.user, "end schedule", f"schedule {id}"); return {}
    @route("PUT", "/api/webhook", A)
    def webhook(s, r):
        u = text(r.body, "url")
        try: p = urlsplit(u); p.port
        except ValueError: bad("url is not valid")
        if p.scheme not in ("http", "https") or p.hostname not in s.get("hosts") or p.username is not None or re.search(r"[\s\\]", u): bad("this address is not allowed")
        k = secrets.token_urlsafe(32); s.run("INSERT OR REPLACE INTO hooks VALUES(?,?,?)", r.user["team"], u, k); s.audit(r.user, "set webhook", f"team {r.user['team']}"); return {"url": u, "secret": k}
    @route("GET", "/api/stats", A, V)
    def stats(s, r):
        out = []
        for q in s.q("SELECT * FROM queues WHERE team=? ORDER BY id", r.user["team"]):
            n = dict(s.q("SELECT status,COUNT(*) FROM jobs WHERE queue=? GROUP BY status", q["id"])); o = s.q1("SELECT MIN(created) FROM jobs WHERE queue=? AND status='queued'", q["id"])[0]; out.append({"queue": q["id"], "name": q["name"], **{k: n.get(k, 0) for k in ("queued", "running", "done", "dead", "cancelled")}, "oldest_queued_seconds": None if o is None else s.now() - o})
        return {"items": out}

    # ---- screens ----
    def nav(s, u): return [("Audit", "/audit")] if u["role"] == "auditor" else [("Queues", "/queues")]
    @route("GET", "/audit", "auditor")
    def audit_page(s, r): return s.page(r, "Audit log", table(("No.", "Time", "Who", "What", "Target"), [(e["seq"], e["time"], e["user"], e["action"], e["target"]) for e in s.q("SELECT * FROM audit ORDER BY seq DESC LIMIT 500")]))
    @route("GET", "/queues", A, V)
    def queues_page(s, r):
        ks = ("queued", "running", "done", "dead", "cancelled"); b = "<div data-live>" + table(("Queue", *(k.title() for k in ks)), [(link(f"/queues/{x['queue']}", x["name"]), *(x[k] for k in ks)) for x in s.stats(r)["items"]]) + "</div>"
        if r.user["role"] == A: b += form("/api/queues", "Create queue", field("Name", "name")) + "".join(f"<p>{esc(q['name'])}</p>" + form(f"/api/queues/{q['id']}/{'resume' if q['paused'] else 'pause'}", "Resume" if q["paused"] else "Pause") for q in s.queues(r)["items"])
        return s.page(r, "Queues", b)
    @route("GET", "/queues/<id>", A, V)
    def queue_page(s, r, id): q = s.queue(r, id) or bad404("queue"); return s.page(r, q["name"], table(("Job", "Status", "Attempts", "Error"), [(link(f"/jobs/{j['id']}", j["id"]), j["status"], j["attempts"], j["error"]) for j in s.q("SELECT * FROM jobs WHERE queue=? ORDER BY id DESC LIMIT 500", id)]))
    @route("GET", "/jobs/<id>", A, V)
    def job_page(s, r, id):
        j = s.show(s.job(r, id)); b = table(("What", "Value"), [(k.replace("_", " "), json.dumps(j[k], ensure_ascii=False) if k in ("payload", "result") else j[k]) for k in ("status", "payload", "attempts", "error", "result", "run_at", "created", "finished")])
        if r.user["role"] == A and j["status"] in ("queued", "running"): b += form(f"/api/jobs/{id}/cancel", "Cancel")
        if r.user["role"] == A and j["status"] == "dead": b += form(f"/api/jobs/{id}/redrive", "Run again")
        return s.page(r, f"Job {id}", b)


def bad404(what): raise Err(404, "unknown " + what)


if __name__ == "__main__": Jobs().main()
