"""Reference solution for the paper-trading platform, used to prove the hidden tests."""
import csv, io, os, sys
from fractions import Fraction as F
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "_platform"))
from refbase import *

T, S = "teacher", "student"


def half_up(x, places=0): k = 10 ** places; return (2 * x * k + 1) // 2 if x >= 0 else -((-2 * x * k + 1) // 2)
def dec(x, places): n = int(half_up(x, places)); return f"{'-' if n < 0 else ''}{abs(n) // 10 ** places}.{abs(n) % 10 ** places:0{places}d}"
def when(v):
    try:
        if not re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", v, re.A): raise ValueError
        return int(datetime.fromisoformat(v[:-1]).replace(tzinfo=timezone.utc).timestamp())
    except (ValueError, TypeError): bad("the time is not valid")
def symbol(b):
    v = b.get("symbol")
    return v if isinstance(v, str) and re.fullmatch("[A-Z]{1,6}", v) else bad("symbol is not valid")


class Desk(App):
    AUDIT, HOME = ("admin",), {T: "/classes", S: "/classes", "feed": "/prices", "admin": "/audit"}
    TABLES = """CREATE TABLE IF NOT EXISTS classes(id INTEGER PRIMARY KEY,teacher INT,name TEXT,cash INT,fee INT,pct INT,min_buy INT,start INT,end INT,code TEXT UNIQUE,final TEXT);
        CREATE TABLE IF NOT EXISTS members(class INT,user INT,cash INT,realised TEXT DEFAULT '0',frozen INT DEFAULT 0,PRIMARY KEY(class,user));
        CREATE TABLE IF NOT EXISTS prices(symbol TEXT PRIMARY KEY,price INT,time INT);CREATE TABLE IF NOT EXISTS holdings(class INT,user INT,symbol TEXT,quantity INT,cost TEXT,PRIMARY KEY(class,user,symbol));
        CREATE TABLE IF NOT EXISTS orders(id INTEGER PRIMARY KEY AUTOINCREMENT,class INT,user INT,client_id TEXT,symbol TEXT,side TEXT,type TEXT,quantity INT,limit_price INT,status TEXT,reason TEXT,fill_price INT,created INT,UNIQUE(class,user,client_id));"""

    # ---- time and money ----
    def tick(s):
        for c in s.q("SELECT * FROM classes WHERE final IS NULL AND end<=?", s.now()):
            s.stop("class=?", "ended", c["id"]); prices = {p["symbol"]: p["price"] for p in s.q("SELECT * FROM prices")}; s.run("UPDATE classes SET final=? WHERE id=?", json.dumps(prices), c["id"]); s.audit(None, "ended", f"class {c['id']}")
    def stop(s, where, why, *a):
        for o in s.q(f"SELECT * FROM orders WHERE status='open' AND {where} ORDER BY id", *a): s.run("UPDATE orders SET status='cancelled',reason=? WHERE id=?", why, o["id"]); s.audit(None, "cancel order", f"order {o['id']}")
    def prices(s, c): return json.loads(c["final"]) if c["final"] else {p["symbol"]: p["price"] for p in s.q("SELECT * FROM prices")}
    def held(s, c, u): return {h["symbol"]: (h["quantity"], F(h["cost"])) for h in s.q("SELECT * FROM holdings WHERE class=? AND user=? AND quantity>0 ORDER BY symbol", c["id"], u)}
    def member(s, c, u): return s.q1("SELECT * FROM members WHERE class=? AND user=?", c["id"], u)
    def equity(s, c, u): p = s.prices(c); return s.member(c, u)["cash"] + sum(n * p.get(k, 0) for k, (n, _) in s.held(c, u).items())
    def reserved(s, c, u): return sum(o["quantity"] * o["limit_price"] + c["fee"] if o["side"] == "buy" else max(0, c["fee"] - o["quantity"] * o["limit_price"]) for o in s.q("SELECT * FROM orders WHERE class=? AND user=? AND status='open'", c["id"], u))
    def growth(s, c, e): return dec(F((e - c["cash"]) * 100, c["cash"]), 2)
    def fill(s, c, o, price):
        u, k, n = o["user"], o["symbol"], o["quantity"]; q, cost = s.held(c, u).get(k, (0, F(0))); real = F(s.member(c, u)["realised"]) - c["fee"]; cash = n * price
        if o["side"] == "buy": q, cost, cash = q + n, cost + cash, -cash
        else: real += cash - cost * n / q; cost, q = cost * (q - n) / q, q - n
        s.run("INSERT OR REPLACE INTO holdings VALUES(?,?,?,?,?)", c["id"], u, k, q, str(cost)); s.run("UPDATE members SET cash=cash+?,realised=? WHERE class=? AND user=?", cash - c["fee"], str(real), c["id"], u)
        s.run("UPDATE orders SET status='filled',fill_price=? WHERE id=?", price, o["id"])

    # ---- classes ----
    def cls(s, r, id):
        c = s.q1("SELECT * FROM classes WHERE id=?", id)
        if not c or (c["teacher"] != r.user["id"] if r.user["role"] == T else not s.member(c, r.user["id"])): raise Err(404, "unknown class")
        return c
    def status(s, c): return "waiting" if s.now() < c["start"] else "running" if s.now() < c["end"] else "ended"
    def show(s, r, c):
        out = {"id": c["id"], "name": c["name"], "starting_cash": money(c["cash"]), "fee": money(c["fee"]), "max_position_percent": c["pct"], "min_buy": c["min_buy"], "start": s.stamp(c["start"]), "end": s.stamp(c["end"]), "status": s.status(c)}
        return {**out, "code": c["code"]} if r.user["role"] == T else out
    @route("POST", "/api/classes", T)
    def create(s, r):
        b = r.body; n, cash, fee, pct, mb, a, z = text(b, "name", 200), cents(b.get("starting_cash"), 10000), cents(b.get("fee"), 0), whole(b, "max_position_percent", 1, 100), whole(b, "min_buy", 1, 1000), when(b.get("start")), when(b.get("end"))
        if cash > 1_000_000_000 or fee > 10000 or z <= a or z <= s.now(): bad("cash, fee or times are not valid")
        code = "".join(secrets.choice("ABCDEFGHJKLMNPQRSTUVWXYZ23456789") for _ in range(8)); i = s.run("INSERT INTO classes(teacher,name,cash,fee,pct,min_buy,start,end,code) VALUES(?,?,?,?,?,?,?,?,?)", r.user["id"], n, cash, fee, pct, mb, a, z, code).lastrowid
        s.audit(r.user, "create class", f"class {i}"); return 201, s.show(r, s.cls(r, i))
    def mine(s, r): return s.q("SELECT * FROM classes WHERE teacher=? ORDER BY id" if r.user["role"] == T else "SELECT c.* FROM classes c JOIN members m ON m.class=c.id WHERE m.user=? ORDER BY c.id", r.user["id"])
    @route("GET", "/api/classes", T, S)
    def classes(s, r): return {"items": [s.show(r, c) for c in s.mine(r)]}
    @route("GET", "/api/classes/<id>", T, S)
    def one(s, r, id): return s.show(r, s.cls(r, id))
    @route("POST", "/api/join", S)
    def join(s, r):
        c = s.q1("SELECT * FROM classes WHERE code=?", text(r.body, "code", 20).strip().upper())
        if not c: raise Err(404, "unknown code")
        if s.member(c, r.user["id"]) or s.status(c) == "ended": raise Err(409, "already joined, or ended")
        s.run("INSERT INTO members(class,user,cash) VALUES(?,?,?)", c["id"], r.user["id"], c["cash"]); s.audit(r.user, "join", f"class {c['id']}"); return 201, s.show(r, c)

    # ---- prices ----
    @route("POST", "/api/ticks", "feed")
    def price(s, r):
        b = r.body; k, p = symbol(b), cents(b.get("price")); s.run("INSERT OR REPLACE INTO prices VALUES(?,?,?)", k, p, s.now())
        for o in s.q("SELECT o.* FROM orders o JOIN classes c ON c.id=o.class WHERE o.status='open' AND symbol=? ORDER BY o.id", k):
            if p <= o["limit_price"] if o["side"] == "buy" else p >= o["limit_price"]: s.fill(s.q1("SELECT * FROM classes WHERE id=?", o["class"]), o, p); s.audit(None, "fill", f"order {o['id']}")
        return {"symbol": k, "price": money(p), "time": s.stamp()}
    def plist(s): return [{"symbol": p["symbol"], "price": money(p["price"]), "time": s.stamp(p["time"])} for p in s.q("SELECT * FROM prices ORDER BY symbol")]
    @route("GET", "/api/prices")
    def price_list(s, r): return {"items": s.plist()}
    @route("POST", "/api/splits", "feed")
    def split(s, r):
        b = r.body; k, n = symbol(b), whole(b, "ratio", 2, 20); p = s.q1("SELECT * FROM prices WHERE symbol=?", k)
        if not p: raise Err(409, "this symbol has no price")
        s.stop("symbol=?", "split", k); s.run("UPDATE holdings SET quantity=quantity*? WHERE symbol=? AND class IN (SELECT id FROM classes WHERE final IS NULL)", n, k); s.run("UPDATE prices SET price=? WHERE symbol=?", max(1, int(half_up(F(p["price"], n)))), k); s.audit(r.user, "split", k); return 201, {"symbol": k, "ratio": n}

    # ---- orders ----
    def oshow(s, o, teacher=False):
        out = {**{k: o[k] for k in ("id", "client_id", "symbol", "side", "type", "quantity", "status", "reason")}, "limit_price": money(o["limit_price"]), "fill_price": money(o["fill_price"]), "created": s.stamp(o["created"])}
        return {**out, "student": s.q1("SELECT email FROM users WHERE id=?", o["user"])[0]} if teacher else out
    @route("POST", "/api/classes/<id>/orders", S)
    def order(s, r, id):
        c, u, b = s.cls(r, id), r.user["id"], r.body; cid, k, side, kind, n = text(b, "client_id", 100), symbol(b), one_of(b, "side", ("buy", "sell")), one_of(b, "type", ("market", "limit")), whole(b, "quantity", 1, 1_000_000); lim = b.get("limit_price")
        if kind == "limit": lim = cents(lim)
        elif lim is not None: bad("limit_price is only for limit orders")
        if side == "buy" and n < c["min_buy"]: bad(f"buy at least {c['min_buy']} shares")
        no = lambda why: (_ for _ in ()).throw(Err(409, why)); old = s.q1("SELECT * FROM orders WHERE class=? AND user=? AND client_id=?", id, u, cid)
        if old: return s.oshow(old) if (old["symbol"], old["side"], old["type"], old["quantity"], old["limit_price"]) == (k, side, kind, n, lim) else no("client_id was used for a different order")
        if s.status(c) != "running": no("trading is closed")
        m = s.member(c, u)
        if m["frozen"]: no("your teacher has frozen this account")
        p = s.q1("SELECT * FROM prices WHERE symbol=?", k); fresh = p and s.now() - p["time"] <= 900
        if kind == "market" and not fresh: no("there is no recent price")
        now = fresh and (kind == "market" or (p["price"] <= lim if side == "buy" else p["price"] >= lim)); at = p["price"] if now else lim; cash = m["cash"] - s.reserved(c, u); q = s.held(c, u).get(k, (0, 0))[0]
        opened = s.q("SELECT * FROM orders WHERE class=? AND user=? AND symbol=? AND status='open'", id, u, k)
        if side == "buy":
            if n * at + c["fee"] > cash: no("not enough free cash")
            if (q * (p["price"] if p else lim) + sum(o["quantity"] * o["limit_price"] for o in opened if o["side"] == "buy") + n * at) * 100 > c["pct"] * s.equity(c, u): no("too much in one company")
        else:
            if n > q - sum(o["quantity"] for o in opened if o["side"] == "sell"): no("not enough free shares")
            if n * at + cash < c["fee"]: no("the fee is not covered")
        i = s.run("INSERT INTO orders(class,user,client_id,symbol,side,type,quantity,limit_price,status,created) VALUES(?,?,?,?,?,?,?,?,'open',?)", id, u, cid, k, side, kind, n, lim, s.now()).lastrowid; o = s.q1("SELECT * FROM orders WHERE id=?", i)
        if now: s.fill(c, o, at)
        s.audit(r.user, "order", f"order {i}"); return 201, s.oshow(s.q1("SELECT * FROM orders WHERE id=?", i))
    @route("GET", "/api/classes/<id>/orders", T, S)
    def orders(s, r, id): s.cls(r, id); t = r.user["role"] == T; return {"items": [s.oshow(o, t) for o in s.q("SELECT * FROM orders WHERE class=? ORDER BY id", id) if t or o["user"] == r.user["id"]]}
    @route("DELETE", "/api/classes/<id>/orders/<n>", S)
    def cancel(s, r, id, n):
        s.cls(r, id); o = s.q1("SELECT * FROM orders WHERE id=? AND class=? AND user=?", n, id, r.user["id"])
        if not o: raise Err(404, "unknown order")
        if o["status"] != "open": raise Err(409, "this order is not open")
        s.run("UPDATE orders SET status='cancelled',reason='student' WHERE id=?", n); s.audit(r.user, "cancel order", f"order {n}"); return s.oshow(s.q1("SELECT * FROM orders WHERE id=?", n))
    def folio(s, c, u):
        m, p, e = s.member(c, u), s.prices(c), s.equity(c, u)
        return {"cash": money(m["cash"]), "reserved": money(s.reserved(c, u)), "positions": [{"symbol": k, "quantity": n, "average_cost": dec(cost / n / 100, 4), "price": money(p[k]), "value": money(n * p[k])} for k, (n, cost) in s.held(c, u).items()], "realised": dec(F(m["realised"]) / 100, 2), "equity": money(e), "return_percent": s.growth(c, e)}
    def pupil(s, c, email):
        u = s.q1("SELECT u.* FROM users u JOIN members m ON m.user=u.id WHERE m.class=? AND u.email=?", c["id"], str(email).lower())
        if not u: raise Err(404, "unknown student")
        return u
    @route("GET", "/api/classes/<id>/portfolio", T, S)
    def portfolio(s, r, id): c = s.cls(r, id); return s.folio(c, r.user["id"] if r.user["role"] == S else s.pupil(c, r.query.get("student"))["id"])
    def freezing(s, r, id, email, v):
        c = s.cls(r, id); u = s.pupil(c, email); s.run("UPDATE members SET frozen=? WHERE class=? AND user=?", v, id, u["id"]); s.audit(r.user, "freeze" if v else "unfreeze", f"class {id} {u['email']}")
        if v: s.stop("class=? AND user=?", "frozen", id, u["id"])
        return {"student": u["email"], "frozen": bool(v)}
    @route("POST", "/api/classes/<id>/students/<email>/freeze", T)
    def freeze(s, r, id, email): return s.freezing(r, id, email, 1)
    @route("POST", "/api/classes/<id>/students/<email>/unfreeze", T)
    def unfreeze(s, r, id, email): return s.freezing(r, id, email, 0)
    def table_of(s, c, t):
        rows = [(s.equity(c, m["user"]), m["name"], m["email"], s.q1("SELECT COUNT(*) FROM orders WHERE class=? AND user=? AND status='filled'", c["id"], m["user"])[0]) for m in s.q("SELECT m.user,u.name,u.email FROM members m JOIN users u ON u.id=m.user WHERE class=?", c["id"])]
        rows.sort(key=lambda x: (not x[3], -x[0] if x[3] else 0, x[1])); better = lambda x: 1 + sum(y[3] > 0 and y[0] > x[0] for y in rows)
        return [{"rank": better(x) if x[3] else None, "name": x[1], "equity": money(x[0]), "return_percent": s.growth(c, x[0]), "trades": x[3], **({"student": x[2]} if t else {})} for x in rows]
    @route("GET", "/api/classes/<id>/ranking", T, S)
    def ranking(s, r, id): return {"items": s.table_of(s.cls(r, id), r.user["role"] == T)}
    @route("GET", "/api/classes/<id>/results.csv", T)
    def results(s, r, id):
        f = io.StringIO(); w = csv.writer(f); w.writerow(("rank", "name", "email", "equity", "return_percent", "trades")); safe = lambda v: "'" + v if v[:1] in ("=", "+", "-", "@") else v
        for x in s.table_of(s.cls(r, id), True): w.writerow((x["rank"], safe(x["name"]), safe(x["student"]), x["equity"], x["return_percent"], x["trades"]))
        return Raw(f.getvalue(), "text/csv; charset=utf-8", **{"Content-Disposition": "attachment; filename=results.csv"})

    # ---- screens ----
    def nav(s, u): return [("Classes", "/classes")] if u["role"] in (T, S) else [("Prices", "/prices")]
    @route("GET", "/prices")
    def prices_page(s, r): return s.page(r, "Prices", table(("Symbol", "Price"), [(p["symbol"], p["price"]) for p in s.plist()]))
    @route("GET", "/audit", "admin")
    def audit_page(s, r): return s.page(r, "Audit log", table(("Time", "Who", "What", "Target"), [(e["time"], e["user"], e["action"], e["target"]) for e in s.q("SELECT * FROM audit ORDER BY seq DESC LIMIT 500")]))
    @route("GET", "/classes", T, S)
    def classes_page(s, r):
        b = table(("Class", "Status"), [(link(f"/classes/{c['id']}", c["name"]), s.status(c)) for c in s.mine(r)])
        if r.user["role"] == S: return s.page(r, "Classes", b + form("/api/join", "Join class", field("Class code", "code"), next="/classes/{id}"))
        return s.page(r, "Classes", b + form("/api/classes", "Create class", field("Name", "name"), field("Starting cash", "starting_cash"), field("Fee", "fee"), field("Position limit", "max_position_percent", kind="number"), field("Minimum buy", "min_buy", kind="number"), field("Start", "start"), field("End", "end"), next="/classes/{id}"))
    @route("GET", "/classes/<id>", T, S)
    def class_page(s, r, id):
        c = s.cls(r, id); t = r.user["role"] == T; u = f"/api/classes/{id}"; live = table(("Symbol", "Price"), [(k, money(p)) for k, p in sorted(s.prices(c).items())]) + table(("Rank", "Name", "Equity", "Return %"), [(x["rank"], x["name"], x["equity"], x["return_percent"]) for x in s.table_of(c, t)]); b = f"<p>Pretend money only. This class is {s.status(c)}.</p>"
        if t:
            b += f"<p>Code: {esc(c['code'])}</p>"
            for m in s.q("SELECT m.frozen,u.email,u.name FROM members m JOIN users u ON u.id=m.user WHERE class=?", id): b += f"<p>{esc(m['name'])}</p>" + form(f"{u}/students/{m['email']}/{'unfreeze' if m['frozen'] else 'freeze'}", "Unfreeze" if m["frozen"] else "Freeze")
        else:
            f = s.folio(c, r.user["id"]); live += f"<p>Cash {f['cash']}, reserved {f['reserved']}</p>" + table(("Symbol", "Quantity", "Value"), [(x["symbol"], x["quantity"], x["value"]) for x in f["positions"]])
            for o in s.orders(r, id)["items"]: live += f"<p>{esc(o['side'])} {o['quantity']} {esc(o['symbol'])}: {esc(o['status'])} {esc(o['reason'])}</p>" + (form(f"{u}/orders/{o['id']}", "Cancel order", method="DELETE") if o["status"] == "open" else "")
            b += form(u + "/orders", "Place order", f'<input type="hidden" name="client_id" value="{secrets.token_hex(8)}">', field("Symbol", "symbol"), field("Side", "side", options=("buy", "sell")), field("Type", "type", options=("market", "limit")), field("Quantity", "quantity", kind="number"), field("Limit price", "limit_price", kind="optional"))
        return s.page(r, c["name"], b + f"<div data-live>{live}</div>")


if __name__ == "__main__": Desk().main()
