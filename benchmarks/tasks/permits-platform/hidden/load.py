"""Faults that the reviewers of either pilot build reported, tried on every build alike: TARGET=<build folder> python3 -B load.py [names]
Written after the builds, so these are findings, not scores."""
from test_hidden import *
from test_hidden import T as Base


class Kept(User):
    """The same calls over one kept connection, so that filling does not use up this computer's ports."""
    def raw(s, method, path, body=None, headers=None):
        if not s.cookie: return super().raw(method, path, body, headers)
        h = {"Cookie": s.cookie, **(headers or {})}
        if body is not None and not isinstance(body, bytes): body = json.dumps(body).encode(); h["Content-Type"] = "application/json"
        s.k = getattr(s, "k", None) or http.client.HTTPConnection("127.0.0.1", s.srv.port, timeout=60)
        s.k.request(method, path, body, h); r = s.k.getresponse(); return r.status, r.read(), r.headers


class L(Base):
    def runTest(s): pass
    def watch(s, jobs, probe):
        """Run the jobs together and return (their errors, their total time, the longest wait of someone else)."""
        waits, stop = [], []
        def other():
            while not stop:
                t = time.time()
                try: probe()
                except Exception as e: waits.append(99); return
                waits.append(time.time() - t); time.sleep(.02)
        w = threading.Thread(target=other); w.start(); t = time.time(); r = together(jobs); took = time.time() - t; stop.append(1); w.join()
        return {"errors": sorted({str(x)[:60] if isinstance(x, Exception) else str(x[0]) for x in r if isinstance(x, Exception) or x[0] != 200}), "failed": sum(isinstance(x, Exception) or (isinstance(x, tuple) and x[0] != 200) for x in r), "of": len(jobs), "all_done_s": round(took, 1), "others_waited_s": round(max(waits), 2)}

    def big_data(s):
        us = [Kept(s.a, "amal@example.test") for _ in range(8)]; dan = Kept(s.a, "dan@example.test"); me = lambda: dan.get("/api/me")
        def fill(k):
            u = us[k]
            for x in range(k, 20000, 8):
                i = u.ok(*s.CREATE, s.body(x))["id"]
                if x < 2400:
                    c = u.raw("POST", f"/api/applications/{i}/documents?name=p.pdf", PDF)[0]; assert c == 201, c
                    fee = u.ok("POST", f"/api/applications/{i}/submit")["fee"]; u.ok("POST", f"/api/applications/{i}/pay", {"amount": fee})
        t = time.time(); assert not [r for r in together([lambda k=k: fill(k) for k in range(8)]) if r]; out = {"filled_s": round(time.time() - t)}
        many = [Kept(s.a, "ada@example.test") for _ in range(8)]
        out["8 audit downloads"] = s.watch([lambda u=u: u("GET", "/api/audit") for u in many], me)
        out["8 full lists"] = s.watch([lambda u=u: u("GET", "/api/applications") for u in us], me)
        out["holiday, 2400 in review"] = s.watch([lambda: (200,) if s.u("ada")("POST", "/api/holidays", {"date": "2026-12-08"})[0] == 201 else (0,)], me)
        z, m = [Kept(s.a, "zoe@example.test") for _ in range(4)], [Kept(s.a, "sam@example.test") for _ in range(4)]; ids = [a["id"] for a in s.u("zoe").get("/api/queue")["items"]]
        def ok(u, mine): [u.ok("POST", f"/api/applications/{i}/decisions", {"decision": "approve", "comments": []}) for i in mine]
        assert not [r for r in together([lambda u=u, k=k: ok(u, ids[k::4]) for v in (z, m) for k, u in enumerate(v)]) if r]
        out["200 public searches, 2400 permits"] = s.watch([lambda: s.a.http("GET", "/?q=zzz", timeout=60) for _ in range(200)], me)
        return out
    def abandoned_sign_ins(s):
        dan = s.u("dan")
        for n in range(300):
            k = socket.create_connection(("127.0.0.1", s.a.port), 5); b = json.dumps({"email": f"x{n}@example.test", "password": "wrong"}).encode()
            k.sendall(b"POST /api/login HTTP/1.1\r\nHost: 127.0.0.1\r\nContent-Type: application/json\r\nContent-Length: %d\r\n\r\n" % len(b) + b); k.close()
        t = time.time(); s.a.login("amal@example.test"); return {"honest_sign_in_s": round(time.time() - t, 2)}
    def slow_download(s):
        i = s.make(s.u("amal"), 1); data = b"%PDF-1.4\n" + b"a" * 4_900_000; d = s.plan(i, data=data)[1]["id"]
        k = socket.socket(); k.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 32768); k.connect(("127.0.0.1", s.a.port)); k.settimeout(20)
        k.sendall(f"GET /api/documents/{d} HTTP/1.1\r\nHost: 127.0.0.1\r\nConnection: close\r\nCookie: {s.u('amal').cookie}\r\n\r\n".encode()); n, t = 0, time.time()
        try:
            while b := k.recv(8192): n += len(b); time.sleep(max(0, n / 65000 - (time.time() - t)))
        except OSError: pass
        return {"complete": n > len(data), "bytes": n, "seconds": round(time.time() - t)}
    def old_officer_tab(s):
        i = s.new(); z = s.chrome("zoe"); z.go("/applications/" + i); z.until(f"!!({FIELD})('Decision')"); s.dec("zoe", i, "request_changes", "wider"); s.dec("sam", i); s.fix(i)
        z.fill("Decision", "approve"); z.click("Record decision"); time.sleep(1); return {"approved_without_seeing_the_new_plan": s.get(i)["status"] == "approved"}
    def typed_answers(s):
        i = s.new(); s.dec("zoe", i, "request_changes", "one", "two"); s.dec("sam", i); b = s.chrome("amal"); b.go("/applications/" + i); b.until("document.querySelectorAll('textarea').length>=2")
        b.js("(()=>{const t=[...document.querySelectorAll('textarea')];['first answer','second answer'].forEach((v,k)=>{t[k].value=v;t[k].dispatchEvent(new Event('input',{bubbles:true}))})})()"); b.click("Send answer"); time.sleep(1.2)
        return {"other_typed_answer_kept": bool(b.js("[...document.querySelectorAll('textarea')].some(t=>t.value=='second answer')"))}


if __name__ == "__main__":
    for name in sys.argv[1:] or ["abandoned_sign_ins", "old_officer_tab", "typed_answers", "big_data", "slow_download"]:
        x = L(); x.setUp()
        try: print(name, json.dumps(getattr(x, name)()), flush=True)
        except Exception as e: print(name, "ERROR", type(e).__name__, str(e)[:300], flush=True)
        finally: x.doCleanups()
