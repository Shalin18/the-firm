"""Extra probes for reconcile-platform, written from the brief before either build was seen.

    TARGET=/path/to/build python3 probe.py        prints one JSON object: rules, load and screens
"""
import contextlib, io, json, os, random, sys, threading, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE + "/../../tasks/reconcile-platform/hidden")
import test_hidden as H
from harness import *

out = {"rules": {}, "load": {}, "screens": {}}


def scene():
    t = H.T("test_R01_customers"); t.setUp(); return t


def probe(group, name):
    def run(f):
        t = scene()
        try: r = f(t)
        except Exception as e: r = f"error: {type(e).__name__}: {str(e)[:200]}"
        finally:
            with contextlib.suppress(Exception): t.doCleanups()
        out[group][name] = r
        print(name, "->", r, file=sys.stderr, flush=True)
    return run


@probe("rules", "small write-offs at once never pass 25.00 without a manager")
def _(t):
    t.inv((1, "500.00")); t.u("mona"); t.u("cleo")
    r = together([lambda w=w: t.off(1, "4.00", w) for w in ("chris", "cleo", "mona") * 6])
    free = sum(round(float(x[1]["amount"]) * 100) for x in r if x[0] == 201 and x[1]["status"] == "approved")
    return free <= 2500 and all(x[0] == 201 for x in r)


@probe("rules", "nothing changes in a month once it is closed, also in a race")
def _(t):
    ok = True
    for n in range(1, 7):
        m = f"2026-{n:02}"; t.inv((n, "10.00"), issued=f"{m}-01", due=f"{m}-20")
        (a,) = t.bank(("10.00", "", "", f"{m}-10"), ref=f"S{n}", iban=f"DE8937040044053201300{n}"); g = t.al(a, (n, "10.00"))[1]["id"]
        r = together([lambda: t.act("mona", f"months/{m}/close"), lambda: t.act("chris", f"allocations/{g}/undo", reason="r")] + [lambda: t.off(n, "1.00") for _ in range(2)])
        ok = ok and not (r[0][0] == 200 and (r[1][0] == 200 or t.e(a)["status"] != "matched")) and all(x[0] in (200, 201, 409) for x in r)
    return ok


@probe("rules", "odd amounts are refused with 400")
def _(t):
    t.inv((1, "100.00")); (a,) = t.bank(("50.00",))
    bad = ["1e1", "1.0", "+1.00", " 1.00", "\uff11.00", "NaN", "Infinity", "-1.00", "1,00", "9" * 400 + ".00x", None, True, [], {}, 1.5, "1.00\n"]
    c = [t.al(a, (1, v))[0] for v in bad] + [t.off(1, v)[0] for v in bad]
    return c == [400] * len(c) or f"answers {sorted(set(c))}, first wrong: {next(repr((bad * 2)[i])[:30] for i, x in enumerate(c) if x != 400)}"


@probe("rules", "very large amounts stay exact")
def _(t):
    big = "99999999999999999.99"; c, r = t.send("invoices", H.HEAD + f"INV-1,1,EUR,{big},2026-11-01,2026-12-01\n") if t.make(t.u("chris"), 1) else 0
    return c == 400 or (c == 201 and t.i(1)["outstanding"] == big and t.u("chris").get("/api/reports/totals")["items"][0]["invoiced"] == big) or f"{c} {r}"


@probe("rules", "hostile files give 400 or 413 and the server goes on")
def _(t):
    t.make(t.u("chris"), 1); x = H.camt([("5.00", "2026-11-10", "a", "")]).decode()
    dt = x.replace("<Document", '<!DOCTYPE a [<!ENTITY b "c">]><Document', 1)
    files = [("statements", v) for v in (b"", b"\x00" * 50, dt.encode(), dt.replace("UTF-8", "UTF-16").encode("utf-16"), b"<a>" * 200000, x.encode()[:-9], x.replace("5.00", "5.0.0").encode(), x.replace("2026-11-10", "2026-13-10").encode())]
    files += [("invoices", v) for v in (b"", b"\xff\xfe\x00", b"number\n", (H.HEAD + 'INV-1,1,EUR,"5.00').encode(), (H.HEAD + "INV-1,1,EUR,5.00,2026-11-01,2026-12-01\x00\n").encode(), H.HEAD.encode() + b'"' + b"a" * 200000 + b'"\n')]
    c = []
    for w, v in files:
        try: c.append(t.u("chris").raw("POST", f"/api/{w}/import", v)[0])
        except OSError: c.append("closed")
    return all(x in (400, 413, "closed") for x in c) and t.u("chris")("GET", "/api/me")[0] == 200 or f"answers {c}"


@probe("rules", "odd addresses, filters and JSON never give 500")
def _(t):
    t.inv((1, "10.00")); (a,) = t.bank(("5.00",)); u = t.u("chris"); c = []
    for p in ("/api/entries?status=zzz", "/api/entries/abc", "/api/entries/99999999999999999999999", "/api/entries/-1", "/api/entries/%00", "/api/entries/%ff", "/api/invoices/INV-%27", "/api/reports/aging?date=x",
              "/api/reports/aging", "/api/reports/aging?date=2026-02-30", "/entries/abc", "/entries/99999999999999999999999", "/../app.py", "/static/../../app.py", "/%2e%2e/app.py"): c.append(u.raw("GET", p)[0])
    for b in (b"[" * 100000, b'{"items":' + b"[" * 90000, b"null", b"\xff", b'{"items":{}}', b'{"items":[null]}', b'{"items":[{"number":{},"amount":[]}]}', b'{"items":[{"number":"INV-1","amount":"1.00","x":NaN}]}'): c.append(u.raw("POST", f"/api/entries/{a}/allocations", b)[0])
    c += [t.act("mona", f"months/{m}/close")[0] for m in ("2026-13", "0000-00", "2026-1", "x", "9999-12")]
    return all(x < 500 for x in c) or f"answers {c}"


@probe("rules", "a kill during imports keeps all or nothing and everything confirmed")
def _(t):
    t.make(t.u("chris"), 1); ok = True
    for k in range(4):
        done = []
        def go():
            with contextlib.suppress(Exception): done.append(t.send("invoices", H.HEAD + "".join(f"INV-{k * 10000 + n},1,EUR,1.00,2026-11-01,2026-12-01\n" for n in range(1, 6001)))[0])
        w = threading.Thread(target=go); before = len(t.u("chris").get("/api/invoices")["items"]); w.start(); time.sleep(.05 + .12 * k); t.a.restart(); w.join()
        n = len(t.u("chris").get("/api/invoices")["items"]) - before; ok = ok and (n == 6000 if done == [201] else n in (0, 6000))
    return ok and chain_ok(t.u("mona").get("/api/audit")["items"])


@probe("rules", "mixed work by many people keeps the totals and the log right")
def _(t):
    t.inv(*[(n, "100.00") for n in range(1, 9)]); ids = t.bank(*[("150.00",)] * 6); [t.u(w) for w in ("cleo", "mona", "max")]; rnd = random.Random(4)
    def work(seed):
        r = random.Random(seed); codes = []
        for _ in range(12):
            e, n, w = r.choice(ids), r.randint(1, 8), r.choice(("chris", "cleo")); k = r.randint(0, 4)
            if k < 2: codes.append(t.al(e, (n, f"{r.randint(1, 40)}.{r.randint(0, 99):02}"), who=w)[0])
            elif k == 2: codes.append(t.off(n, f"{r.randint(1, 20)}.00", w)[0])
            elif k == 3:
                h = [x for x in t.e(e)["history"] if x["undone"] is None]
                if h: codes.append(t.act(w, f"allocations/{r.choice(h)['id']}/undo", reason="r")[0])
            else: codes.append(t.act(w, f"entries/{e}/{r.choice(('settle', 'reopen'))}", kind="on_account", reason="r")[0])
        return codes
    codes = [c for x in together([lambda s=s: work(s) for s in range(8)]) for c in x]; r = t.u("mona").get("/api/reports/totals")["items"][0]; f = lambda k: round(float(r[k]) * 100)
    inv = t.u("mona").get("/api/invoices")["items"]
    return (all(c in (200, 201, 409) for c in codes) and f("invoiced") == f("applied") + f("written_off") + f("outstanding") and f("received") == f("applied") + f("on_account") + f("open") == 90000
            and all(float(i["outstanding"]) >= float(i["pending"]) >= 0 for i in inv) and chain_ok(t.u("mona").get("/api/audit")["items"])) or f"answers {sorted(set(codes))} {r}"


def waits(t, busy):
    """The longest that someone else waits for a small answer while `busy` runs."""
    worst, stop, u = [0, 0], threading.Event(), t.u("audrey")
    def look():
        while not stop.is_set():
            b = time.time()
            try: u.raw("GET", "/api/me")
            except OSError: worst[1] += 1
            worst[0] = max(worst[0], time.time() - b); time.sleep(.02)
    w = threading.Thread(target=look); w.start(); b = time.time(); r = busy(); spent = time.time() - b; stop.set(); w.join()
    return {"job_s": round(spent, 2), "others_waited_s": round(worst[0], 2), "others_failed": worst[1]}, r


@probe("load", "20,000 invoices")
def _(t):
    t.make(t.u("chris"), 1); r = {}
    r["import"], c = waits(t, lambda: t.send("invoices", H.HEAD + "".join(f"INV-{n},1,EUR,10.00,2026-11-01,2026-12-01\n" for n in range(1, 20001)))[0]); assert c == 201, c
    r["8 full lists at once"], c = waits(t, lambda: [x[0] if isinstance(x, tuple) else repr(x) for x in together([lambda: t.u("audrey").raw("GET", "/api/invoices", ) for _ in range(8)])]); r["lists"] = sorted(set(map(str, c)))
    r["statement of 3,000 entries"], c = waits(t, lambda: t.send("statements", H.camt([("10.00", "2026-11-10", f"INV-{n}", "") for n in range(1, 3001)]))[0]); r["statement"] = c
    b = time.time(); s, page, _ = t.u("chris").raw("GET", "/invoices"); r["invoice page"] = [s, round(time.time() - b, 2), len(page)]
    b = time.time(); t.u("chris").get("/api/reports/totals"); r["totals_s"] = round(time.time() - b, 2)
    x = t.u("chris").get("/api/entries")["items"][0]["id"]; b = time.time(); t.sug(x); r["suggestion_s"] = round(time.time() - b, 3)
    return r


@probe("load", "200 requests at once")
def _(t):
    t.inv((1, "10.00")); u = t.u("audrey"); b = time.time()
    r = together([lambda: u.raw("GET", "/api/entries")[0] for _ in range(200)]); return {"answered": sum(x == 200 for x in r), "others": sorted({str(x)[:60] for x in r if x != 200}), "s": round(time.time() - b, 2)}


@probe("screens", "controls offered on each screen")
def _(t):
    t.inv((1, "100.00"), (2, "60.00")); a, b, d = t.bank(("100.00", "INV 1"), ("30.00", "part"), ("-5.00", "fee")); t.off(2, "40.00")
    r = {}
    for who, paths in (("chris", ("/entries", f"/entries/{a}", f"/entries/{d}", "/invoices", "/customers", "/writeoffs")), ("mona", ("/writeoffs", "/entries", f"/entries/{a}", "/invoices")), ("audrey", ("/entries", f"/entries/{a}"))):
        c = t.chrome(who, 375)
        for p in paths:
            c.go(p); time.sleep(.5)
            r[f"{who} {p}"] = c.js("({controls:[...document.querySelectorAll('button,a[href],input,select,textarea')].filter(e=>e.offsetParent).map(e=>(e.innerText||e.getAttribute('aria-label')||(e.labels&&e.labels[0]&&e.labels[0].innerText)||e.name||e.type||'').trim().slice(0,30)).filter((x,i,l)=>x&&l.indexOf(x)==i).slice(0,40), sideways: document.documentElement.scrollWidth>innerWidth+1, unlabeled:[...document.querySelectorAll('input,select,textarea')].filter(e=>e.offsetParent&&!(e.labels&&e.labels.length)&&!e.getAttribute('aria-label')&&!e.getAttribute('aria-labelledby')).length})")
    return r


print(json.dumps(out, indent=1, ensure_ascii=False))
os._exit(0)
