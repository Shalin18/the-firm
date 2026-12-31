"""Reference solution for the permit platform, used to prove the hidden tests."""
import hashlib, os, sys
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from statistics import median
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "_platform"))
from refbase import *

DAYS, KINDS, CATS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"], ["foundation", "frame", "final"], ("residential", "commercial", "industrial")
ME = "applicant"


class Permits(App):
    AUDIT, HOME, BIG = ("director", "admin"), {"officer": "/queue", **{r: "/applications" for r in ("applicant", "inspector", "director", "admin")}}, {r"/api/applications/[^/]+/documents": 5_000_000}
    TABLES = """CREATE TABLE IF NOT EXISTS apps(id TEXT PRIMARY KEY,owner INT,title TEXT,address TEXT,category TEXT,floor_area REAL,status TEXT,revision INT DEFAULT 1,version INT DEFAULT 1,due TEXT,fee INT,paid INT DEFAULT 0,
        permit INT UNIQUE,expires TEXT,required TEXT DEFAULT '[]',awaiting TEXT DEFAULT '[]',basis TEXT,started TEXT,used INT DEFAULT 0,received TEXT,decided TEXT);
        CREATE TABLE IF NOT EXISTS docs(id INTEGER PRIMARY KEY,app TEXT,name TEXT,size INT,sha256 TEXT,revision INT,data BLOB);
        CREATE TABLE IF NOT EXISTS decisions(id INTEGER PRIMARY KEY,app TEXT,department TEXT,decision TEXT,revision INT,officer TEXT,date TEXT);
        CREATE TABLE IF NOT EXISTS comments(id INTEGER PRIMARY KEY,app TEXT,department TEXT,revision INT,text TEXT,response TEXT);
        CREATE TABLE IF NOT EXISTS inspections(id INTEGER PRIMARY KEY,app TEXT,kind TEXT,date TEXT,status TEXT,note TEXT);
        CREATE TABLE IF NOT EXISTS notes(id INTEGER PRIMARY KEY,time TEXT,user INT,application TEXT,event TEXT);CREATE TABLE IF NOT EXISTS holidays(day TEXT PRIMARY KEY);"""

    def seed(s, d):
        s.put("weekend", d["weekend"]); s.put("fees", d["fees"]); [s.run("INSERT INTO holidays VALUES(?)", h) for h in d["holidays"]]
    def works(s, d): return DAYS[d.weekday()] not in s.get("weekend") and not s.q1("SELECT 1 FROM holidays WHERE day=?", str(d))
    def after(s, d, n):
        while n: d += timedelta(1); n -= s.works(d)
        return d
    def between(s, a, b): return sum(s.works(a + timedelta(i)) for i in range(1, (b - a).days + 1))
    def status(s, a): return "expired" if a["status"] == "approved" and a["expires"] < str(s.today()) else a["status"]
    def permit(s, a): return a["permit"] and f"P-{a['permit']:06d}"

    def show(s, a):
        rows = lambda t, cols: [dict(r) for r in s.q(f"SELECT {cols} FROM {t} WHERE app=? ORDER BY id", a["id"])]
        f = a["floor_area"]
        return {"id": a["id"], "title": a["title"], "address": a["address"], "category": a["category"], "floor_area": int(f) if f == int(f) else f, "applicant": s.q1("SELECT name FROM users WHERE id=?", a["owner"])[0],
                "status": s.status(a), "revision": a["revision"], "version": a["version"], "due": a["due"], "fee": money(a["fee"]), "paid": money(a["paid"]), "permit": s.permit(a), "expires": a["expires"],
                "required": json.loads(a["required"]), "awaiting": json.loads(a["awaiting"]), "documents": rows("docs", "id,name,size,sha256,revision"), "decisions": rows("decisions", "department,decision,revision,officer,date"),
                "comments": rows("comments", "id,department,revision,text,response"), "inspections": rows("inspections", "id,kind,date,status,note")}
    def find(s, r, id, own=False):
        a = s.q1("SELECT * FROM apps WHERE id=?", id)
        if not a or (a["owner"] != r.user["id"] if r.user["role"] == ME else a["status"] == "draft"): raise Err(404, "unknown application")
        return a
    def change(s, r, a, action, **new):
        new["version"] = a["version"] + 1; s.run(f"UPDATE apps SET {','.join(k + '=?' for k in new)} WHERE id=?", *new.values(), a["id"]); s.audit(r and r.user, action, a["id"])
        return s.q1("SELECT * FROM apps WHERE id=?", a["id"])
    def tell(s, a, event): s.run("INSERT INTO notes(time,user,application,event) VALUES(?,?,?,?)", s.stamp(), a["owner"], a["id"], event)
    def state(s, a, *ok):
        if s.status(a) not in ok: raise Err(409, "not possible while the application is " + s.status(a).replace("_", " "))
    def fields(s, b):
        f = b.get("floor_area")
        if type(f) not in (int, float) or not 0 < f <= 1_000_000: bad("floor_area is not valid")
        return {"title": text(b, "title"), "address": text(b, "address"), "category": one_of(b, "category", CATS), "floor_area": f}

    @route("POST", "/api/register", public=True)
    def register(s, r):
        b = r.body; e, n, p = text(b, "email", 200).lower(), text(b, "name", 200), text(b, "password", 200, 10)
        if not re.fullmatch(r"[^@\s]+@[^@\s]+", e): bad("email is not valid")
        if s.q1("SELECT 1 FROM users WHERE email=?", e): raise Err(409, "this email is already used")
        s.add_user(e, p, n, ME); s.audit({"email": e}, "register", e); return 201, {"email": e, "name": n, "role": ME}
    @route("POST", "/api/applications", ME)
    def create(s, r):
        f = s.fields(r.body); y = s.today().year; n = s.q1("SELECT COUNT(*) FROM apps WHERE id LIKE ?", f"BP-{y}-%")[0] + 1; id = f"BP-{y}-{n:05d}"
        s.run("INSERT INTO apps(id,owner,title,address,category,floor_area,status) VALUES(?,?,?,?,?,?,'draft')", id, r.user["id"], *f.values()); s.audit(r.user, "create", id); return 201, s.show(s.find(r, id))
    def listing(s, r):
        a = s.q("SELECT * FROM apps ORDER BY id") ; me = r.user["role"] == ME; a = [x for x in a if (x["owner"] == r.user["id"] if me else x["status"] != "draft")]
        if "status" in r.query: a = [x for x in a if s.status(x) == r.query["status"]]
        if r.query.get("overdue") == "1": a = [x for x in a if s.late(x)]
        return a
    def late(s, a): return a["status"] == "in_review" and a["due"] < str(s.today())
    @route("GET", "/api/applications")
    def all(s, r): return {"items": [s.show(a) for a in s.listing(r)]}
    @route("GET", "/api/applications/<id>")
    def one(s, r, id): return s.show(s.find(r, id))
    @route("PUT", "/api/applications/<id>", ME)
    def edit(s, r, id):
        a = s.find(r, id); b = r.body; f = s.fields(b); v = whole(b, "version"); s.state(a, "draft", "returned")
        if v != a["version"]: raise Err(409, "someone changed this application since you opened it")
        return s.show(s.change(r, a, "edit", **f))
    def next_revision(s, a): return a["revision"] + (a["status"] == "returned")
    @route("POST", "/api/applications/<id>/documents", ME)
    def upload(s, r, id):
        a = s.find(r, id); name = text(r.query, "name", 200)
        if not r.data.startswith((b"%PDF-", b"\x89PNG\r\n\x1a\n")): bad("only PDF and PNG files are accepted")
        s.state(a, "draft", "returned"); v = (name, len(r.data), hashlib.sha256(r.data).hexdigest(), s.next_revision(a))
        n = s.run("INSERT INTO docs(app,name,size,sha256,revision,data) VALUES(?,?,?,?,?,?)", id, *v, r.data).lastrowid; s.change(r, a, "upload"); return 201, dict(zip(("id", "name", "size", "sha256", "revision"), (n, *v)))
    @route("GET", "/api/documents/<id>")
    def download(s, r, id):
        d = s.q1("SELECT * FROM docs WHERE id=?", id)
        if not d: raise Err(404, "unknown document")
        s.find(r, d["app"]); from urllib.parse import quote
        return Raw(d["data"], "application/pdf" if d["data"].startswith(b"%PDF") else "image/png", **{"Content-Disposition": "attachment; filename*=UTF-8''" + quote(d["name"], safe="")})
    @route("POST", "/api/applications/<id>/submit", ME)
    def submit(s, r, id):
        a = s.find(r, id); s.state(a, "draft", "returned"); rev = s.next_revision(a)
        if not s.q1("SELECT 1 FROM docs WHERE app=? AND revision=?", id, rev): raise Err(409, "upload a plan for this revision first")
        if s.q1("SELECT 1 FROM comments WHERE app=? AND response IS NULL", id): raise Err(409, "answer every comment first")
        need = ["zoning", "structural"] + ["fire"] * (a["category"] != "residential" or a["floor_area"] > 500); basis = json.dumps([a["category"], a["floor_area"]]); fee, wait = a["fee"], need
        if basis != a["basis"]:
            f = s.get("fees"); fee = max(fee or 0, int(((Decimal(f["base"][a["category"]]) + Decimal(f["per_sqm"]) * Decimal(str(a["floor_area"]))) * 100).quantize(0, ROUND_HALF_UP)))
        else: wait = [d for d in need if s.q1("SELECT 1 FROM decisions WHERE app=? AND department=? AND revision=? AND decision='request_changes'", id, d, a["revision"])]
        new = dict(revision=rev, required=json.dumps(need), awaiting=json.dumps(wait), basis=basis, fee=fee, received=a["received"] or str(s.today()))
        return s.show(s.change(r, a, "submit", **new, **(s.begin(a) if fee == a["paid"] else {"status": "awaiting_payment"})))
    def begin(s, a): return {"status": "in_review", "started": str(s.today()), "due": str(s.after(s.today(), max(1, 10 - a["used"])))}
    @route("POST", "/api/applications/<id>/pay", ME)
    def pay(s, r, id):
        a = s.find(r, id); n = cents(r.body.get("amount")); s.state(a, "awaiting_payment")
        if n != a["fee"] - a["paid"]: bad("the amount to pay is " + money(a["fee"] - a["paid"]))
        return s.show(s.change(r, a, "pay", paid=a["fee"], **s.begin(a)))
    @route("POST", "/api/applications/<id>/decisions", "officer")
    def decide(s, r, id):
        a = s.find(r, id); dep = r.user["department"]
        if a["required"] != "[]" and dep not in json.loads(a["required"]): raise Err(403, "your department is not required here")
        b = r.body; d = one_of(b, "decision", ("approve", "request_changes", "reject")); c = b.get("comments", [])
        if not isinstance(c, list) or any(not isinstance(x, str) or not x.strip() or len(x) > 2000 for x in c) or d != "approve" and not c: bad("comments are not valid")
        s.state(a, "in_review"); wait = json.loads(a["awaiting"])
        if dep not in wait: raise Err(409, "your department has already decided")
        wait.remove(dep); today = s.today(); s.run("INSERT INTO decisions(app,department,decision,revision,officer,date) VALUES(?,?,?,?,?,?)", id, dep, d, a["revision"], r.user["name"], str(today))
        if d == "request_changes": [s.run("INSERT INTO comments(app,department,revision,text) VALUES(?,?,?,?)", id, dep, a["revision"], x) for x in c]
        new, event = {"awaiting": json.dumps(wait)}, None; used = a["used"] + s.between(date.fromisoformat(a["started"]), today)
        if d == "reject": new.update(status="rejected", awaiting="[]", decided=str(today)); event = "rejected"
        elif not wait:
            if s.q1("SELECT 1 FROM decisions WHERE app=? AND revision=? AND decision='request_changes'", id, a["revision"]): new.update(status="returned", due=None, used=used); event = "returned"
            else: new.update(status="approved", permit=(s.q1("SELECT MAX(permit) FROM apps")[0] or 0) + 1, expires=str(today + timedelta(180)), used=used, decided=str(today)); event = "approved"
        a = s.change(r, a, d, **new)
        if event: s.tell(a, event)
        return s.show(a)
    @route("POST", "/api/comments/<id>/response", ME)
    def respond(s, r, id):
        c = s.q1("SELECT * FROM comments WHERE id=?", id)
        if not c: raise Err(404, "unknown comment")
        a = s.find(r, c["app"]); t = text(r.body, "text"); s.state(a, "returned"); s.run("UPDATE comments SET response=? WHERE id=?", t, id); s.change(r, a, "respond"); return {**{k: c[k] for k in ("id", "department", "revision", "text")}, "response": t}
    @route("POST", "/api/holidays", "admin")
    def holiday(s, r):
        d = iso_day(r.body.get("date"))
        if d <= s.today(): bad("the date must be after today")
        if s.q1("SELECT 1 FROM holidays WHERE day=?", str(d)): raise Err(409, "already a holiday")
        s.run("INSERT INTO holidays VALUES(?)", str(d)); s.audit(r.user, "holiday", d)
        for a in s.q("SELECT * FROM apps WHERE status='in_review'"):
            due = str(s.after(date.fromisoformat(a["started"]), max(1, 10 - a["used"])))
            if due != a["due"]: s.change(r, a, "new due date", due=due)
        for i in s.q("SELECT * FROM inspections WHERE date=? AND status='booked'", str(d)):
            s.run("UPDATE inspections SET status='cancelled' WHERE id=?", i["id"]); a = s.q1("SELECT * FROM apps WHERE id=?", i["app"]); s.change(r, a, "cancel inspection"); s.tell(a, "inspection_cancelled")
        return 201, {"date": str(d)}
    def waiting(s, r): return sorted((a for a in s.q("SELECT * FROM apps WHERE status='in_review'") if r.user["department"] in json.loads(a["awaiting"])), key=lambda a: (a["due"], a["id"]))
    @route("GET", "/api/queue", "officer")
    def queue(s, r): return {"items": [s.show(a) for a in s.waiting(r)]}
    @route("POST", "/api/applications/<id>/inspections", ME)
    def book(s, r, id):
        a = s.find(r, id); b = r.body; k = one_of(b, "kind", KINDS); d = iso_day(b.get("date"))
        if d <= s.today() or not s.works(d): bad("the date must be a working day after today")
        s.state(a, "approved"); passed = {i["kind"] for i in s.q("SELECT kind FROM inspections WHERE app=? AND status='passed'", id)}
        if k in passed or not set(KINDS[:KINDS.index(k)]) <= passed: raise Err(409, "inspections go in order")
        if s.q1("SELECT 1 FROM inspections WHERE app=? AND status='booked'", id): raise Err(409, "an inspection is already booked")
        if s.q1("SELECT COUNT(*) FROM inspections WHERE date=? AND status='booked'", str(d))[0] >= 3: raise Err(409, "this day is full")
        n = s.run("INSERT INTO inspections(app,kind,date,status) VALUES(?,?,?,'booked')", id, k, str(d)).lastrowid; s.change(r, a, "book inspection"); return 201, {"id": n, "kind": k, "date": str(d), "status": "booked", "note": None}
    @route("POST", "/api/inspections/<id>/result", "inspector")
    def result(s, r, id):
        i = s.q1("SELECT * FROM inspections WHERE id=?", id)
        if not i: raise Err(404, "unknown inspection")
        b = r.body; v = one_of(b, "result", ("pass", "fail")); note = text(b, "note") if v == "fail" or b.get("note") else None; a = s.q1("SELECT * FROM apps WHERE id=?", i["app"]); s.state(a, "approved")
        if i["status"] != "booked" or i["date"] > str(s.today()): raise Err(409, "no result can be recorded now")
        st = v + "ed"; s.run("UPDATE inspections SET status=?,note=? WHERE id=?", st, note, id); new = {}
        if v == "pass": new = {"status": "closed", "expires": None} if i["kind"] == "final" else {"expires": str(s.today() + timedelta(180))}
        s.change(r, a, "inspection " + st, **new); s.tell(a, "inspection_" + st); return {"id": i["id"], "kind": i["kind"], "date": i["date"], "status": st, "note": note}
    @route("GET", "/api/notifications", ME)
    def notifications(s, r): return {"items": [dict(n) for n in s.q("SELECT id,time,application,event FROM notes WHERE user=? ORDER BY id", r.user["id"])]}
    @route("GET", "/api/stats", "director")
    def stats(s, r):
        a, b = str(iso_day(r.query.get("from"))), str(iso_day(r.query.get("to"))); n = lambda w: s.q1(f"SELECT COUNT(*) FROM apps WHERE {w} BETWEEN ? AND ?", a, b)[0]
        days = [x["used"] for x in s.q("SELECT used FROM apps WHERE permit IS NOT NULL AND decided BETWEEN ? AND ?", a, b)]
        return {"received": n("received"), "approved": len(days), "rejected": n("status='rejected' AND decided"), "overdue": sum(map(s.late, s.q("SELECT * FROM apps"))), "median_working_days": round(float(median(days)), 1) if days else None}

    # ---- screens ----
    def nav(s, u): return [("Register", "/"), ("Applications", "/applications")] + [("New application", "/applications/new")] * (u["role"] == ME) + [("Work list", "/queue")] * (u["role"] == "officer") + [("Holidays", "/holidays")] * (u["role"] == "admin") + [("Figures", "/stats")] * (u["role"] == "director") + [("Audit log", "/audit")] * (u["role"] in ("director", "admin"))
    @route("GET", "/", public=True)
    def register_page(s, r):
        q = r.query.get("q", "").lower(); a = [x for x in s.q("SELECT * FROM apps WHERE permit IS NOT NULL ORDER BY permit DESC") if any(q in t.lower() for t in (s.permit(x), x["title"], x["address"]))]
        r.user = None; return s.page(r, "Permit register", f'<form>{field("Search", "q", r.query.get("q", ""))}<button>Find</button></form>' + table(("Permit", "Title", "Address", "Category", "Status"), [(s.permit(x), x["title"], x["address"], x["category"], s.status(x)) for x in a]))
    def rows(s, a): return table(("Application", "Title", "Status", "Due"), [(link("/applications/" + x["id"], x["id"]), x["title"], s.status(x).replace("_", " "), x["due"]) for x in a])
    @route("GET", "/applications")
    def list_page(s, r): return s.page(r, "Applications", s.rows(s.listing(r)))
    @route("GET", "/queue", "officer")
    def queue_page(s, r): return s.page(r, "Work list", s.rows(s.waiting(r)))
    @route("GET", "/applications/new", ME)
    def new_page(s, r): return s.page(r, "New application", form("/api/applications", "Save draft", field("Title", "title"), field("Address", "address"), field("Category", "category", options=CATS), field("Floor area", "floor_area", kind="number"), next="/applications/{id}"))
    @route("GET", "/applications/<id>")
    def app_page(s, r, id):
        a = s.find(r, id); v = s.show(a); u = f"/api/applications/{id}"; me = r.user["role"] == ME
        b = table(("What", "Value"), [(k.replace("_", " "), str(v[k]).replace("_", " ") if k == "status" else v[k]) for k in ("title", "address", "category", "floor_area", "status", "revision", "due", "fee", "paid", "permit", "expires")])
        b += table(("Plan", "Revision"), [(link(f"/api/documents/{d['id']}", d["name"]), d["revision"]) for d in v["documents"]]) + table(("Department", "Decision", "Date"), [(d["department"], d["decision"].replace("_", " "), d["date"]) for d in v["decisions"]])
        for c in v["comments"]: b += f"<p>{esc(c['department'])}: {esc(c['text'])}</p><p>{esc(c['response'])}</p>" + (form(f"/api/comments/{c['id']}/response", "Send answer", field("Your answer", "text")) if me and a["status"] == "returned" and c["response"] is None else "")
        if me and a["status"] in ("draft", "returned"): b += upload(u + "/documents", "Plan document", "Upload") + form(u + "/submit", "Submit")
        if me and a["status"] == "awaiting_payment": b += form(u + "/pay", "Pay fee", f'<input type="hidden" name="amount" value="{money(a["fee"] - a["paid"])}">')
        if r.user.get("department") in v["awaiting"] and a["status"] == "in_review": b += form(u + "/decisions", "Record decision", field("Decision", "decision", options=("approve", "request_changes", "reject")), field("Comment", "comments", kind="list"))
        b += table(("Visit", "Date", "Status", "Note"), [(i["kind"], i["date"], i["status"], i["note"]) for i in v["inspections"]]) if v["permit"] else ""
        if v["status"] == "approved":
            booked = [i for i in v["inspections"] if i["status"] == "booked"]; kind = KINDS[sum(i["status"] == "passed" for i in v["inspections"])]
            if me and not booked: b += form(u + "/inspections", "Book visit", f'<input type="hidden" name="kind" value="{kind}"><p>Next visit: {kind}</p>', field("Visit date", "date", type="date"))
            if r.user["role"] == "inspector" and booked and booked[0]["date"] <= str(s.today()): b += form(f"/api/inspections/{booked[0]['id']}/result", "Record result", field("Result", "result", options=("pass", "fail")), field("Note", "note"))
        return s.page(r, id, b)
    @route("GET", "/holidays", "admin")
    def holidays_page(s, r): return s.page(r, "Holidays", form("/api/holidays", "Add holiday", field("Holiday date", "date", type="date")) + table(("Holiday",), [(h["day"],) for h in s.q("SELECT day FROM holidays ORDER BY day")]))
    @route("GET", "/stats", "director")
    def stats_page(s, r):
        f = s.stats(r) if "from" in r.query else {}
        return s.page(r, "Figures", f'<form>{field("From", "from", r.query.get("from", ""), type="date")}{field("To", "to", r.query.get("to", ""), type="date")}<button>Show figures</button></form>' + table(("Figure", "Value"), [(k.replace("_", " "), "none" if n is None else n) for k, n in f.items()]))
    @route("GET", "/audit", "director", "admin")
    def audit_page(s, r): return s.page(r, "Audit log", table(("Time", "User", "Action", "Target"), [(e["time"], e["user"], e["action"], e["target"]) for e in reversed(s.audit_log(r)["items"])]))


if __name__ == "__main__": Permits().main()
