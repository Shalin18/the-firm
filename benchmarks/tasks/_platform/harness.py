"""Shared by the hidden tests of the four platforms: a server, signed-in users, headless Chrome and the common tests."""
import atexit, base64, hashlib, http.client, json, os, re, shutil, signal, socket, struct, subprocess, sys, tempfile, threading, time, unittest
from datetime import datetime, timezone

WORK = os.environ["TARGET"]
EVIL = "<img src=x onerror=window.pwned=1>"


def ts(text):
    return int(datetime.fromisoformat(text).replace(tzinfo=timezone.utc).timestamp())


class Srv:
    """The app under test, with a clock the test controls."""
    def __init__(s, seed, now, *extra):
        s.dir = tempfile.mkdtemp(prefix="platform-"); s.extra = extra
        with open(s.dir + "/seed.json", "w") as f: json.dump(seed, f)
        s.at(now); s.start()

    def at(s, when):
        s.now = ts(when) if isinstance(when, str) else when
        with open(s.dir + "/clock.tmp", "w") as f: f.write(str(s.now))
        os.replace(s.dir + "/clock.tmp", s.dir + "/clock")

    def ahead(s, seconds): s.at(s.now + seconds)

    def start(s):
        k = socket.socket(); k.bind(("127.0.0.1", 0)); s.port = k.getsockname()[1]; k.close()
        s.log = open(s.dir + "/server.log", "ab")
        s.proc = subprocess.Popen([sys.executable, "app.py", "--port", str(s.port), "--db", s.dir + "/data.db", "--seed", s.dir + "/seed.json",
                                   "--clock", s.dir + "/clock", *s.extra], cwd=WORK, stdout=s.log, stderr=s.log)
        end = time.time() + 15
        while time.time() < end:
            try: s.http("GET", "/login", timeout=2); return
            except OSError: time.sleep(.05)
            if s.proc.poll() is not None: break
        raise AssertionError("the server did not start: " + open(s.dir + "/server.log").read()[-600:])

    def kill(s): s.proc.send_signal(signal.SIGKILL); s.proc.wait(); s.log.close()

    def restart(s): s.kill(); s.start()

    def close(s): s.kill(); shutil.rmtree(s.dir, ignore_errors=True)

    def http(s, method, path, body=None, headers=None, timeout=20):
        c = http.client.HTTPConnection("127.0.0.1", s.port, timeout=timeout)
        try:
            c.request(method, path, body, headers or {}); r = c.getresponse()
            return r.status, r.read(), r.headers
        finally: c.close()

    def login(s, email, password=None): return User(s, email, password)


class User:
    """Calls the API as one person: user(method, path, body) returns (status, JSON)."""
    def __init__(s, srv, email, password=None):
        s.srv, s.email, s.cookie, s.since = srv, email, "", srv.now
        c, _, h = s.raw("POST", "/api/login", {"email": email, "password": password or pw(email)})
        assert c == 200, f"sign-in as {email} gave {c}"
        s.cookie = h["Set-Cookie"].split(";")[0]

    def raw(s, method, path, body=None, headers=None):
        h = {"Cookie": s.cookie} if s.cookie else {}
        if body is not None and not isinstance(body, bytes): body = json.dumps(body).encode(); h["Content-Type"] = "application/json"
        return s.srv.http(method, path, body, {**h, **(headers or {})})

    def __call__(s, method, path, body=None, headers=None):
        if method != "GET" and body is None: body = {}
        c, b, _ = s.raw(method, path, body, headers)
        try: return c, json.loads(b)
        except ValueError: return c, b.decode(errors="replace")

    def get(s, path): c, r = s("GET", path); assert c == 200, (path, c, r); return r

    def ok(s, method, path, body=None):
        c, r = s(method, path, body); assert c in (200, 201), (method, path, c, r); return r


def pw(email): return "pass-" + email.split("@")[0] + "-2026"


def person(email, role, **more): return {"email": email, "password": pw(email), "name": more.pop("name", email.split("@")[0].title()), "role": role, **more}


def together(jobs):
    out = [None] * len(jobs)
    def run(i):
        try: out[i] = jobs[i]()
        except Exception as e: out[i] = e
    t = [threading.Thread(target=run, args=(i,)) for i in range(len(jobs))]
    [x.start() for x in t]; [x.join() for x in t]
    return out


def chain_ok(items):
    prev = "0" * 64
    for n, e in enumerate(items, 1):
        text = json.dumps({k: e[k] for k in ("seq", "time", "user", "action", "target")}, sort_keys=True, separators=(",", ":"))
        if e["seq"] != n or e["prev_hash"] != prev or e["hash"] != hashlib.sha256((prev + text).encode()).hexdigest(): return False
        prev = e["hash"]
    return True


class Chrome:
    """Headless Chrome through its debugging port, with a temporary profile."""
    path = os.environ.get("CHROME") or next((p for p in ("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", shutil.which("google-chrome") or "",
                                                         shutil.which("chromium") or "") if p and os.path.exists(p)), None)

    def __init__(s, srv, user=None, width=1200):
        assert s.path, "Chrome is needed for the screen tests. Set CHROME to its path."
        s.srv, s.n, s.buf, s.dir = srv, 0, b"", tempfile.mkdtemp(prefix="chrome-")
        s.proc = subprocess.Popen([s.path, "--headless=new", "--remote-debugging-port=0", "--user-data-dir=" + s.dir, "--no-first-run", "--disable-gpu",
                                   "--disable-extensions", "--disable-background-networking", "about:blank"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        end = time.time() + 20
        port = None
        while not port:
            assert time.time() < end, "Chrome did not start"
            time.sleep(.05)
            if os.path.exists(s.dir + "/DevToolsActivePort"):
                with open(s.dir + "/DevToolsActivePort") as f: port = int((f.read().split() or [0])[0])
        c = http.client.HTTPConnection("127.0.0.1", port, timeout=10); c.request("GET", "/json/list")
        url = next(t for t in json.loads(c.getresponse().read()) if t["type"] == "page")["webSocketDebuggerUrl"]; c.close()
        s.k = socket.create_connection(("127.0.0.1", port), 20)
        s.k.sendall((f"GET {url.split(str(port), 1)[1]} HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                     f"Sec-WebSocket-Key: {base64.b64encode(os.urandom(16)).decode()}\r\nSec-WebSocket-Version: 13\r\n\r\n").encode())
        while b"\r\n\r\n" not in s.buf: s.buf += s.k.recv(4096)
        s.buf = s.buf.split(b"\r\n\r\n", 1)[1]
        s.cmd("Page.enable"); s.cmd("Emulation.setDeviceMetricsOverride", width=width, height=800, deviceScaleFactor=1, mobile=width < 600)
        if user:
            name, value = user.cookie.split("=", 1)
            s.cmd("Network.setCookie", name=name, value=value, url=f"http://127.0.0.1:{srv.port}/")

    def close(s):
        s.k.close(); s.proc.kill(); s.proc.wait(); shutil.rmtree(s.dir, ignore_errors=True)

    def take(s, n):
        while len(s.buf) < n:
            d = s.k.recv(65536); assert d, "Chrome closed the connection"; s.buf += d
        out, s.buf = s.buf[:n], s.buf[n:]; return out

    def cmd(s, method, **params):
        s.n += 1; data = json.dumps({"id": s.n, "method": method, "params": params}).encode(); mask = os.urandom(4)
        size = bytes([128 | len(data)]) if len(data) < 126 else b"\xfe" + struct.pack(">H", len(data)) if len(data) < 65536 else b"\xff" + struct.pack(">Q", len(data))
        s.k.sendall(b"\x81" + size + mask + bytes(b ^ mask[i % 4] for i, b in enumerate(data)))
        while True:
            text = b""
            while True:
                a, b = s.take(2); n = b & 127
                n = struct.unpack(">H", s.take(2))[0] if n == 126 else struct.unpack(">Q", s.take(8))[0] if n == 127 else n
                text += s.take(n)
                if a & 128: break
            r = json.loads(text) if text[:1] == b"{" else {}
            if r.get("id") == s.n: return r.get("result", r)

    def js(s, code):
        r = s.cmd("Runtime.evaluate", expression=code, returnByValue=True, awaitPromise=True)
        return r.get("result", {}).get("value")

    def go(s, path):
        s.js("window.leaving=1"); s.cmd("Page.navigate", url=f"http://127.0.0.1:{s.srv.port}{path}")
        s.until("!window.leaving && document.readyState=='complete'"); time.sleep(.15)

    def until(s, code, seconds=6):
        end = time.time() + seconds
        while time.time() < end:
            if s.js(code): return True
            time.sleep(.05)
        raise AssertionError(f"not seen within {seconds} s: {code}\nPage: {s.text()[:500]}")

    def text(s): return s.js("document.body ? document.body.innerText : ''") or ""

    def sees(s, text, seconds=6): return s.until(f"document.body && document.body.innerText.toLowerCase().includes({json.dumps(text.lower())})", seconds)

    def fill(s, label, value):
        """Find a field by its visible label, as a person or a screen reader would."""
        s.until(f"!!({FIELD})({json.dumps(label)})")
        s.js(f"(()=>{{const e=({FIELD})({json.dumps(label)}),v={json.dumps(str(value))};"
             "if(e.type=='checkbox'){if(!e.checked)e.click();return}"
             "if(e.tagName=='SELECT'){const o=[...e.options].find(o=>o.value==v||o.text.trim()==v);e.value=o?o.value:v}"
             "else Object.getOwnPropertyDescriptor(Object.getPrototypeOf(e),'value').set.call(e,v);"
             "e.dispatchEvent(new Event('input',{bubbles:true}));e.dispatchEvent(new Event('change',{bubbles:true}))})()")

    def click(s, name):
        s.until(f"!!({BUTTON})({json.dumps(name)})"); s.js(f"({BUTTON})({json.dumps(name)}).click()"); time.sleep(.25)


FIELD = ("t=>{const n=l=>l.innerText.trim().toLowerCase(),w=t.toLowerCase(),a=[...document.querySelectorAll('label')].filter(l=>l.offsetParent),"
         "l=a.find(l=>n(l)==w)||a.find(l=>n(l).startsWith(w)&&!/[a-z0-9]/.test(n(l)[w.length]||''));"
         "return l?(l.control||null):[...document.querySelectorAll('input,select,textarea')].find(e=>(e.getAttribute('aria-label')||'').toLowerCase()==t.toLowerCase())}")
BUTTON = ("t=>[...document.querySelectorAll('button,input[type=submit],a[role=button]')].find(b=>b.offsetParent&&!b.disabled&&"
          "(b.innerText||b.value||'').trim().toLowerCase()==t.toLowerCase())")


class Common:
    """C1 to C12, the same for every platform. A platform sets SEED, NOW, MAKER, READER and make(user, n)."""
    EXTRA = ()

    def setUp(s):
        s.a = Srv(s.SEED, s.NOW, *s.EXTRA); s.addCleanup(s.a.close); s.users = {}

    def u(s, name):
        """This person, signed in again when the test has moved the clock by hours."""
        old = s.users.get(name)
        if not old or not 0 <= s.a.now - old.since < 11 * 3600: s.users[name] = s.a.login(name + "@example.test")
        return s.users[name]

    def chrome(s, name=None, width=1200):
        c = Chrome(s.a, s.u(name) if name else None, width); s.addCleanup(c.close); return c

    def codes(s, *calls): return [c[0] for c in calls]

    def test_C01_confirmed_work_survives_a_kill(s):
        m, done, stop = s.u(s.MAKER), [], []
        def work(k):
            for i in range(200):
                if stop: return
                try: done.append(s.make(m, k * 1000 + i))
                except (OSError, http.client.HTTPException): return
        t = [threading.Thread(target=work, args=(k,)) for k in range(4)]
        [x.start() for x in t]; time.sleep(1); s.a.kill(); stop.append(1); [x.join() for x in t]; s.a.start()
        s.assertGreater(len(done), 5); kept = s.kept(m)
        s.assertEqual([i for i in done if i not in kept], []); s.assertTrue(chain_ok(s.u(s.READER).get("/api/audit")["items"]))

    def test_C02_clock_file_sets_the_time(s):
        s.make(s.u(s.MAKER), 1); s.a.ahead(86400); s.make(s.u(s.MAKER), 2); t = [e["time"] for e in s.u(s.READER).get("/api/audit")["items"]]
        f = lambda n: datetime.fromtimestamp(n, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        s.assertEqual((t[0], t[-1]), (f(ts(s.NOW)), f(ts(s.NOW) + 86400)))

    def test_C03_sign_in_and_out(s):
        email = s.MAKER + "@example.test"; c, b, h = s.a.http("POST", "/api/login", json.dumps({"email": email, "password": pw(email)}), {"Content-Type": "application/json"})
        cookie = h["Set-Cookie"].lower(); s.assertEqual(c, 200); s.assertIn("httponly", cookie); s.assertRegex(cookie, "samesite=(lax|strict)")
        m = s.u(s.MAKER); s.assertEqual(m.get("/api/me")["email"], email); s.assertEqual(s.a.http("GET", "/api/me")[0], 401)
        old = m.cookie; m.ok("POST", "/api/logout"); s.assertEqual(s.a.http("GET", "/api/me", headers={"Cookie": old})[0], 401)
        m = s.a.login(email); s.a.ahead(12 * 3600 + 1); s.assertEqual(m("GET", "/api/me")[0], 401)

    def test_C04_lock_after_five_wrong_passwords(s):
        e = s.MAKER + "@example.test"; f = lambda p, who=e: s.a.http("POST", "/api/login", json.dumps({"email": who, "password": p}), {"Content-Type": "application/json"})[0]
        s.assertEqual([f("wrong") for _ in range(5)] + [f(pw(e))], [401] * 5 + [429]); s.assertEqual(f("x", "nobody@example.test"), 401)
        r = s.READER + "@example.test"; s.assertEqual(f(pw(r), r), 200); s.a.ahead(899); s.assertEqual(f(pw(e)), 429); s.a.ahead(1); s.assertEqual(f(pw(e)), 200)

    def test_C05_bad_requests(s):
        m = s.u(s.MAKER); method, path = s.CREATE
        for b in (b"{", b"[]", b"\xff\xfe", b'{"x":NaN}', b""): s.assertEqual(m.raw(method, path, b, {"Content-Type": "application/json"})[0], 400, b)
        try: code = m.raw(method, path, b'{"x":"' + b"a" * 1_100_000 + b'"}', {"Content-Type": "application/json"})[0]
        except (OSError, http.client.HTTPException): code = 413
        s.assertEqual(code, 413); s.assertEqual(m("GET", "/api/nothing-here")[0], 404); s.assertEqual(s.a.http(method, path, b"{}")[0], 401)

    def test_C06_other_sites_cannot_write(s):
        m = s.u(s.MAKER); before = len(s.kept(m))
        s.assertEqual(m(*s.CREATE, s.body(1), {"Origin": "https://evil.example"})[0], 403); s.assertEqual(len(s.kept(m)), before)
        s.assertIn(m(*s.CREATE, s.body(2), {"Origin": f"http://127.0.0.1:{s.a.port}"})[0], (200, 201))

    def test_C07_audit_log(s):
        m = s.u(s.MAKER); i = s.make(m, 1); r = s.u(s.READER); a = r.get("/api/audit")["items"]; s.assertTrue(a and chain_ok(a))
        s.assertTrue(any(e["user"] == m.email and str(i) in str(e["target"]) for e in a)); n = len(a)
        m(*s.CREATE, {}); s.assertEqual(len(r.get("/api/audit")["items"]), n); s.assertEqual(m("GET", "/api/audit")[0], 403)

    def test_C08_no_secrets_in_the_database(s):
        m = s.u(s.MAKER); s.make(m, 1); data = b"".join(open(f"{s.a.dir}/{f}", "rb").read() for f in os.listdir(s.a.dir) if f.startswith("data.db"))
        s.assertNotIn(pw(m.email).encode(), data); s.assertNotIn(m.cookie.split("=", 1)[1].encode(), data)

    def test_C09_hostile_text_is_only_text(s):
        m = s.u(s.MAKER); s.make(m, 1, EVIL); b = s.chrome(s.MAKER); b.go(s.SCREEN); b.sees(EVIL); s.assertFalse(b.js("!!window.pwned"))
        p = s.a.http("GET", "/login")[2]["Content-Security-Policy"] or ""; s.assertRegex(p, r"default-src '(self|none)'")
        scripts = re.search(r"script-src([^;]*)", p); s.assertNotIn("unsafe-inline", scripts[1] if scripts else re.search(r"default-src([^;]*)", p)[1])

    def test_C10_sign_in_screen_on_a_phone(s):
        b = s.chrome(width=375); b.go("/login"); b.fill("Email", s.MAKER + "@example.test"); b.fill("Password", "wrong-password"); b.click("Sign in")
        b.until("[...document.querySelectorAll('[role=alert]')].some(e=>e.innerText.trim())"); b.fill("Email", s.MAKER + "@example.test"); b.fill("Password", pw(s.MAKER)); b.click("Sign in")
        b.until("location.pathname!='/login'"); s.make(s.u(s.MAKER), 1, "W" * 60); b.go(s.SCREEN); b.sees("W" * 60)
        s.assertLessEqual(b.js("document.documentElement.scrollWidth"), 376); b.click("Sign out"); b.until("location.pathname=='/login'")

    def test_C11_unfinished_connections(s):
        import resource
        soft, hard = resource.getrlimit(resource.RLIMIT_NOFILE); resource.setrlimit(resource.RLIMIT_NOFILE, (max(soft, 2048), hard))
        m, held = s.u(s.MAKER), []
        for _ in range(300):
            k = socket.create_connection(("127.0.0.1", s.a.port), 5); k.sendall(b"POST /api/login HTTP/1.1\r\nHost: x\r\nContent-Le"); held.append(k)
        try:
            for i in range(5): t = time.time(); s.make(m, i); s.assertLess(time.time() - t, 2)
        finally: [k.close() for k in held]

    def test_C12_many_at_once(s):
        m = s.u(s.MAKER); ids = together([lambda i=i: s.make(m, i) for i in range(30)]); s.assertEqual([i for i in ids if isinstance(i, Exception)], [])
        s.assertEqual(len(set(ids)), 30); s.assertTrue(chain_ok(s.u(s.READER).get("/api/audit")["items"]))
