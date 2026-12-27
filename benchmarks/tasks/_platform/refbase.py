"""The common half of the four reference solutions. They prove that the hidden tests can be passed; they are not products."""
import argparse, hashlib, html, json, re, secrets, sqlite3, threading, time, traceback
from datetime import date, datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

esc = lambda v: html.escape("" if v is None else str(v), quote=True)


class Err(Exception):
    def __init__(s, code, text, **more): s.code, s.body = code, {"error": text, **more}


class Raw:
    def __init__(s, data, kind="text/html; charset=utf-8", code=200, **headers): s.data, s.kind, s.code, s.headers = data, kind, code, headers


def bad(text="invalid input"): raise Err(400, text)
def text(b, k, most=2000, least=1):
    v = b.get(k)
    if not isinstance(v, str) or len(v) > most or len(v.strip()) < least: bad(f"{k} is not valid")
    return v
def whole(b, k, low=1, high=10**9):
    v = b.get(k)
    if type(v) is not int or not low <= v <= high: bad(f"{k} is not valid")
    return v
def one_of(b, k, options):
    if b.get(k) not in options or not isinstance(b.get(k), str): bad(f"{k} is not valid")
    return b[k]
def cents(v, low=1):
    if not isinstance(v, str) or not re.fullmatch(r"\d{1,12}\.\d\d", v, re.A) or int(v.replace(".", "")) < low: bad("amount is not valid")
    return int(v.replace(".", ""))
def money(c): return None if c is None else f"{'-' if c < 0 else ''}{abs(c) // 100}.{abs(c) % 100:02d}"
def iso_day(v):
    try:
        if not isinstance(v, str) or not re.fullmatch(r"\d{4}-\d\d-\d\d", v, re.A): raise ValueError
        return date.fromisoformat(v)
    except ValueError: bad("date is not valid")
def refuse(_): raise ValueError


STYLE = """body{font:16px/1.5 system-ui;margin:0 auto;max-width:60rem;padding:1rem}*{overflow-wrap:anywhere}table{width:100%;table-layout:fixed;border-collapse:collapse}
td,th{text-align:left;padding:.4rem;border-bottom:1px solid #ccc;vertical-align:top}label{display:block;margin:.6rem 0}input,select,textarea{display:block;font:inherit;max-width:100%}button{font:inherit;margin:.3rem 0}"""
SCRIPT = """document.addEventListener('submit',async e=>{const f=e.target;if(!f.dataset.api)return;e.preventDefault();const b={};
for(const x of f.elements){if(!x.name)continue;b[x.name]=x.dataset.kind=='number'?Number(x.value):x.dataset.kind=='list'?(x.value?[x.value]:[]):x.value;if(x.dataset.kind=='optional'&&!x.value)delete b[x.name]}
const up=f.querySelector('[type=file]');let u=f.dataset.api,o={method:f.dataset.method||'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(b)};
if(up){const g=up.files[0];if(!g)return;u+='?name='+encodeURIComponent(g.name);o={method:'POST',headers:{'Content-Type':up.dataset.type||g.type||'application/octet-stream'},body:g}}
const r=await fetch(u,o),j=await r.json();if(!r.ok){document.querySelector('[role=alert]').textContent=j.error;return}
location.href=f.dataset.next?f.dataset.next.replace('{id}',j.id):location.href;});
const live=document.querySelector('[data-live]');if(live)setInterval(async()=>{const r=await fetch(location.href),d=new DOMParser().parseFromString(await r.text(),'text/html').querySelector('[data-live]');if(d)live.replaceChildren(...d.childNodes)},1000);"""


def field(label, name, value="", kind="", options=None, type="text"):
    k = f' data-kind="{kind}"' if kind else ""
    if options: return f'<label>{esc(label)}<select name="{name}"{k}>' + "".join(f"<option>{esc(o)}</option>" for o in options) + "</select></label>"
    return f'<label>{esc(label)}<input name="{name}" type="{type}" value="{esc(value)}"{k}></label>'
def form(api, button, *fields, next="", method="POST"): return f'<form data-api="{esc(api)}" data-method="{method}" data-next="{esc(next)}">{"".join(fields)}<button>{esc(button)}</button></form>'
def upload(api, label, button, type=""): return f'<form data-api="{esc(api)}"><label>{esc(label)}<input type="file" data-type="{type}"></label><button>{esc(button)}</button></form>'
def table(head, rows): return "<table><tr>" + "".join(f"<th>{esc(h)}</th>" for h in head) + "</tr>" + "".join("<tr>" + "".join(f"<td>{c if isinstance(c, Html) else esc(c)}</td>" for c in r) + "</tr>" for r in rows) + "</table>"
class Html(str): pass
def link(url, label): return Html(f'<a href="{esc(url)}">{esc(label)}</a>')


class Base:
    AUDIT = ()            # roles that may read the audit log
    HOME = {}             # role to first page
    TABLES = ""
    BIG = {}              # path pattern to larger body limit
    def __init__(s):
        s.routes, s.lock, s.fails = [], threading.RLock(), {}
        for name in dir(type(s)):
            f = getattr(s, name)
            for m, p, roles in getattr(f, "routes", ()): s.routes.append((m, re.compile("^" + re.sub(r"<(\w+)>", r"(?P<\1>[^/]+)", p) + "$"), roles, f))
        s.routes.sort(key=lambda r: "(?P<" in r[1].pattern)  # fixed addresses before those with an id

    def options(s, parser): pass
    def seed(s, data): pass
    def tick(s): pass     # work that depends on the time, run before each request

    def main(s):
        p = argparse.ArgumentParser()
        p.add_argument("--port", type=int, default=8080); p.add_argument("--db", default="data.db"); p.add_argument("--seed"); p.add_argument("--clock"); s.options(p)
        s.args = p.parse_args(); s.db = sqlite3.connect(s.args.db, check_same_thread=False, isolation_level=None); s.db.row_factory = sqlite3.Row
        s.db.execute("PRAGMA journal_mode=WAL"); s.db.execute("PRAGMA synchronous=FULL")
        s.db.executescript("""CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY,email TEXT UNIQUE,name TEXT,role TEXT,salt BLOB,hash BLOB,more TEXT);
            CREATE TABLE IF NOT EXISTS sessions(hash TEXT PRIMARY KEY,user INT,expires INT);CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY,value TEXT);
            CREATE TABLE IF NOT EXISTS audit(seq INTEGER PRIMARY KEY,time TEXT,user TEXT,action TEXT,target TEXT,prev_hash TEXT,hash TEXT);""" + s.TABLES)
        if s.args.seed and not s.q1("SELECT 1 FROM users"):
            data = json.load(open(s.args.seed, encoding="utf-8")); s.db.execute("BEGIN")
            for u in data["users"]: s.add_user(u["email"], u["password"], u["name"], u["role"], {k: v for k, v in u.items() if k not in ("email", "password", "name", "role")})
            s.seed(data); s.db.execute("COMMIT")
        app = s
        class H(BaseHTTPRequestHandler):
            timeout = 15
            def log_message(self, *a): pass
            def handle_one(self): app.handle(self)
            do_GET = do_POST = do_PUT = do_DELETE = handle_one
        class Server(ThreadingHTTPServer): request_queue_size, daemon_threads = 512, True
        s.started()
        Server(("127.0.0.1", s.args.port), H).serve_forever()

    def started(s): pass
    def now(s): return int(open(s.args.clock).read()) if s.args.clock else int(time.time())
    def stamp(s, t=None): return datetime.fromtimestamp(s.now() if t is None else t, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    def today(s): return datetime.fromtimestamp(s.now(), timezone.utc).date()
    def q(s, sql, *a): return s.db.execute(sql, a).fetchall()
    def q1(s, sql, *a): return s.db.execute(sql, a).fetchone()
    def run(s, sql, *a): return s.db.execute(sql, a)
    def get(s, key, default=None): r = s.q1("SELECT value FROM settings WHERE key=?", key); return json.loads(r[0]) if r else default
    def put(s, key, value): s.run("INSERT OR REPLACE INTO settings VALUES(?,?)", key, json.dumps(value))
    def digest(s, password, salt): return hashlib.scrypt(password.encode(), salt=salt, n=4096, r=8, p=1)
    def add_user(s, email, password, name, role, more=None):
        salt = secrets.token_bytes(16); return s.run("INSERT INTO users(email,name,role,salt,hash,more) VALUES(?,?,?,?,?,?)", email.lower(), name, role, salt, s.digest(password, salt), json.dumps(more or {})).lastrowid

    def audit(s, user, action, target):
        last = s.q1("SELECT seq,hash FROM audit ORDER BY seq DESC LIMIT 1"); prev = last["hash"] if last else "0" * 64
        e = {"seq": last["seq"] + 1 if last else 1, "time": s.stamp(), "user": user["email"] if user else "system", "action": action, "target": str(target)}
        h = hashlib.sha256((prev + json.dumps(e, sort_keys=True, separators=(",", ":"))).encode()).hexdigest()
        s.run("INSERT INTO audit VALUES(?,?,?,?,?,?,?)", *e.values(), prev, h)

    # ---- one request ----
    def handle(s, h):
        try: r = s.answer(h)
        except Err as e: r = Raw(json.dumps(e.body), "application/json", e.code, **({"Retry-After": str(e.body["retry_after"])} if "retry_after" in e.body else {}))
        except (ConnectionError, TimeoutError): h.close_connection = True; return
        except Exception: traceback.print_exc(); r = Raw('{"error":"server error"}', "application/json", 500)
        if not isinstance(r, Raw): code, body = r if isinstance(r, tuple) else (200, r); r = Raw(json.dumps(body), "application/json", code)
        data = r.data.encode() if isinstance(r.data, str) else r.data
        try:
            h.send_response(r.code)
            for k, v in {"Content-Type": r.kind, "Content-Length": str(len(data)), "X-Content-Type-Options": "nosniff", "Cache-Control": "no-store", "X-Frame-Options": "DENY",
                         "Content-Security-Policy": "default-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'", **r.headers}.items(): h.send_header(k, v)
            h.end_headers(); h.wfile.write(data)
        except OSError: pass

    def answer(s, h):
        url = urlsplit(h.path); s_path = url.path; method = h.command; query = {k: v[-1] for k, v in parse_qs(url.query, keep_blank_values=True).items()}
        size = h.headers.get("Content-Length") or "0"
        if not size.isdigit() or h.headers.get("Transfer-Encoding"): bad("Content-Length is needed")
        size = int(size); limit = next((n for p, n in s.BIG.items() if re.fullmatch(p, s_path)), 1_000_000)
        if size > limit:
            left = min(size, 12_000_000)
            while left > 0:
                d = h.rfile.read(min(65536, left))
                if not d: break
                left -= len(d)
            raise Err(413, "too large")
        data = h.rfile.read(size)
        if len(data) < size: raise ConnectionError
        if method != "GET":
            origin = h.headers.get("Origin")
            if origin and origin != f"http://{h.headers.get('Host')}": raise Err(403, "request from another site")
        if s_path == "/app.js": return Raw(SCRIPT, "text/javascript")
        if s_path == "/api/login": return s.login(s.json(data))
        with s.lock:
            s.db.execute("BEGIN IMMEDIATE")
            try:
                s.tick(); s.db.execute("COMMIT"); s.db.execute("BEGIN IMMEDIATE")
                user = s.who(h); r = s.route(h, method, s_path, query, data, user); s.db.execute("COMMIT"); return r
            except BaseException:
                s.db.execute("ROLLBACK"); raise

    def who(s, h):
        m = re.search(r"(?:^|;\s*)session=([\w-]+)", h.headers.get("Cookie") or "")
        r = m and s.q1("SELECT u.*,s.hash AS session FROM sessions s JOIN users u ON u.id=s.user WHERE s.hash=? AND s.expires>?", hashlib.sha256(m[1].encode()).hexdigest(), s.now())
        return {**{k: r[k] for k in ("id", "email", "name", "role", "session")}, **json.loads(r["more"])} if r else None

    def route(s, h, method, path, query, data, user):
        found = False
        for m, p, roles, f in s.routes:
            match = p.match(path)
            if not match: continue
            found = True
            if m != method: continue
            if roles is not None:
                if not user: 
                    if path.startswith("/api/"): raise Err(401, "sign in first")
                    return Raw("", code=303, Location="/login")
                if roles and user["role"] not in roles: raise Err(403, "not allowed for your role")
            return f(Req(user, query, data, h.headers, s), **match.groupdict())
        raise Err(405 if found else 404, "not found")

    def json(s, data):
        try: b = json.loads(data.decode("utf-8"), parse_constant=refuse)
        except (ValueError, RecursionError): bad("the body is not valid JSON")
        if not isinstance(b, dict): bad("the body must be an object")
        return b

    def login(s, b):
        email, password = text(b, "email", 200).lower(), text(b, "password", 200, 0)
        with s.lock:
            n, until = s.fails.get(email, (0, 0)); now = s.now()
            if until > now: raise Err(429, "too many wrong passwords", retry_after=until - now)
            u = s.q1("SELECT * FROM users WHERE email=?", email)
            if not u or not secrets.compare_digest(s.digest(password, u["salt"]), u["hash"]):
                n += 1; s.fails[email] = (0, now + 900) if n >= 5 else (n, 0); raise Err(401, "wrong email or password")
            s.fails.pop(email, None); token = secrets.token_urlsafe(32); s.run("INSERT INTO sessions VALUES(?,?,?)", hashlib.sha256(token.encode()).hexdigest(), u["id"], now + 43200)
            return Raw(json.dumps({"email": u["email"], "name": u["name"], "role": u["role"]}), "application/json", **{"Set-Cookie": f"session={token}; HttpOnly; SameSite=Strict; Path=/"})

    def page(s, r, title, body):
        out = form("/api/logout", "Sign out", next="/login") if r.user else ""
        nav = " ".join(link(u, n) for n, u in s.nav(r.user)) if r.user else link("/login", "Sign in")
        return Raw(f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{esc(title)}</title><style>{STYLE}</style>'
                   f'<script src="/app.js" defer></script></head><body><nav>{nav}</nav>{out}<main><h1>{esc(title)}</h1><p role="alert"></p>{body}</main></body></html>')
    def nav(s, user): return [("Home", "/home")]


class Req:
    def __init__(s, user, query, data, headers, app): s.user, s.query, s.data, s.headers, s.app = user, query, data, headers, app
    @property
    def body(s): return s.app.json(s.data)


def route(method, path, *roles, public=False):
    def mark(f): f.routes = getattr(f, "routes", []) + [(method, path, None if public else roles)]; return f
    return mark


class App(Base):
    @route("GET", "/api/me")
    def me(s, r): return {k: v for k, v in r.user.items() if k not in ("id", "session")}
    @route("POST", "/api/logout")
    def logout(s, r): s.run("DELETE FROM sessions WHERE hash=?", r.user["session"]); return {}
    @route("GET", "/api/audit")
    def audit_log(s, r):
        if r.user["role"] not in s.AUDIT: raise Err(403, "not allowed for your role")
        return {"items": [dict(e) for e in s.q("SELECT * FROM audit ORDER BY seq")]}
    @route("GET", "/login", public=True)
    def login_page(s, r): r.user = None; return s.page(r, "Sign in", form("/api/login", "Sign in", field("Email", "email", type="email"), field("Password", "password", type="password"), next="/home"))
    @route("GET", "/home")
    def home(s, r): return Raw("", code=303, Location=s.HOME.get(r.user["role"], "/"))
