"""Reference solution for the reconciliation platform, used to prove the hidden tests."""
import csv, io, os, sys
import xml.etree.ElementTree as ET
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "_platform"))
from refbase import *

C, M = "clerk", "manager"
LOOK = re.compile(r"(?<![A-Za-z0-9])INV[ \-/#]?(\d+)(?![A-Za-z0-9])", re.I)


def reason(b): return text(b, "reason")


class Reconcile(App):
    AUDIT, HOME, BIG = ("auditor", M), {C: "/entries", M: "/writeoffs", "auditor": "/entries"}, {r"/api/(invoices|statements)/import": 5_000_000}
    TABLES = """CREATE TABLE IF NOT EXISTS customers(id INTEGER PRIMARY KEY,name TEXT);
        CREATE TABLE IF NOT EXISTS invoices(id INTEGER PRIMARY KEY,number TEXT,n INT UNIQUE,customer_id INT,currency TEXT,amount INT,issued TEXT,due TEXT);
        CREATE TABLE IF NOT EXISTS statements(id INTEGER PRIMARY KEY,ref TEXT,iban TEXT,currency TEXT,opening INT,closing INT,UNIQUE(iban,ref));
        CREATE TABLE IF NOT EXISTS entries(id INTEGER PRIMARY KEY,statement INT,date TEXT,direction TEXT,currency TEXT,amount INT,text TEXT,reference TEXT,settled INT DEFAULT 0,kind TEXT);
        CREATE TABLE IF NOT EXISTS allocations(id INTEGER PRIMARY KEY,entry INT,undone TEXT);CREATE TABLE IF NOT EXISTS parts(allocation INT,entry INT,invoice INT,amount INT,live INT DEFAULT 1);
        CREATE INDEX IF NOT EXISTS pe ON parts(entry);CREATE INDEX IF NOT EXISTS pi ON parts(invoice);
        CREATE TABLE IF NOT EXISTS writeoffs(id INTEGER PRIMARY KEY,invoice INT,amount INT,reason TEXT,status TEXT,requested_by TEXT,decided_by TEXT);CREATE INDEX IF NOT EXISTS wi ON writeoffs(invoice);
        CREATE TABLE IF NOT EXISTS months(month TEXT PRIMARY KEY,status TEXT,closed_by TEXT);"""

    def total(s, sql, *a): return s.q1(sql, *a)[0] or 0
    def closed(s, day):
        if s.q1("SELECT 1 FROM months WHERE month=? AND status='closed'", day[:7]): raise Err(409, f"{day[:7]} is closed")
    @route("POST", "/api/customers", C)
    def add_customer(s, r): n = text(r.body, "name", 200); i = s.run("INSERT INTO customers(name) VALUES(?)", n).lastrowid; s.audit(r.user, "customer", i); return 201, {"id": i, "name": n}
    @route("GET", "/api/customers")
    def customers(s, r): return {"items": [dict(c) for c in s.q("SELECT * FROM customers ORDER BY id")]}

    @route("POST", "/api/invoices/import", C)
    def import_invoices(s, r):
        cols = ["number", "customer_id", "currency", "amount", "issued", "due"]
        try: reader = csv.reader(io.StringIO(r.data.decode("utf-8-sig"), newline=""), strict=True); head = next(reader, None)
        except (ValueError, csv.Error): bad("the file is not a UTF-8 CSV file")
        if not head or sorted(head) != sorted(cols): bad("the columns must be " + ",".join(cols))
        good, wrong, seen, late = [], [], {x[0] for x in s.q("SELECT n FROM invoices")}, None; known = {x[0] for x in s.q("SELECT id FROM customers")}; line = reader.line_num + 1
        try:
            for row in reader:
                start, line = line, reader.line_num + 1
                if not row: continue
                try:
                    if len(row) != 6: bad("wrong number of columns")
                    b = dict(zip(head, row)); m = re.fullmatch(r"INV-(\d{1,15})", b["number"], re.A)
                    if not m or int(m[1]) in seen: bad("number is not valid or already used")
                    if not re.fullmatch(r"\d{1,9}", b["customer_id"], re.A) or int(b["customer_id"]) not in known: bad("unknown customer_id")
                    if not re.fullmatch("[A-Z]{3}", b["currency"]): bad("currency is not valid")
                    a, i, d = cents(b["amount"]), iso_day(b["issued"]), iso_day(b["due"])
                    if d < i: bad("due is before issued")
                    seen.add(int(m[1])); good.append((b["number"], int(m[1]), int(b["customer_id"]), b["currency"], a, str(i), str(d)))
                except Err as e: wrong.append({"line": start, "reason": e.body["error"]})
        except csv.Error as e: wrong.append({"line": line, "reason": str(e)})
        if wrong: raise Err(400, "nothing was imported", rows=wrong)
        [s.closed(m + "-01") for m in {g[5][:7] for g in good}]
        s.db.executemany("INSERT INTO invoices(number,n,customer_id,currency,amount,issued,due) VALUES(?,?,?,?,?,?,?)", good); s.audit(r.user, "import invoices", f"{len(good)} invoices"); return 201, {"imported": len(good)}

    @route("POST", "/api/statements/import", C)
    def import_statement(s, r):
        try: words = r.data.decode("utf-16" if r.data[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig")
        except ValueError: bad("the file is not UTF-8 text")
        if "<!DOCTYPE" in words.upper() or "<!ENTITY" in words.upper(): bad("DOCTYPE is not allowed")
        try: root = ET.fromstring(words.encode() if words[:5] == "<?xml" and "utf-16" not in words[:80].lower() else re.sub(r"^<\?xml.*?\?>", "", words))
        except (ET.ParseError, ValueError, LookupError): bad("the file is not XML")
        for e in root.iter(): e.tag = e.tag.split("}")[-1]
        def need(e, path): v = e.findtext(path); return v.strip() if v and v.strip() else bad(path + " is missing")
        st = list(root.iter("Stmt"))
        if len(st) != 1: bad("one Stmt is needed")
        st = st[0]; ref, iban, bal, cur, out = need(st, "Id"), need(st, "Acct/Id/IBAN"), {}, set(), []
        def signed(e):
            a = e.find("Amt"); d = need(e, "CdtDbtInd")
            if a is None or not a.get("Ccy") or d not in ("CRDT", "DBIT"): bad("an amount is not valid")
            cur.add(a.get("Ccy")); t = (a.text or "").strip(); t = t + ".00" if re.fullmatch(r"\d+", t) else t + "0" if re.fullmatch(r"\d+\.\d", t) else t; return cents(t, 0) * (1 if d == "CRDT" else -1)
        for b in st.findall("Bal"): bal[b.findtext("Tp/CdOrPrtry/Cd")] = signed(b) if b.findtext("Tp/CdOrPrtry/Cd") in ("OPBD", "CLBD") else 0
        if not {"OPBD", "CLBD"} <= set(bal): bad("a balance is missing")
        for e in st.findall("Ntry"): a = signed(e); out.append((str(iso_day(need(e, "BookgDt/Dt"))), "credit" if a > 0 else "debit", abs(a), " ".join((x.text or "").strip() for x in e.iter("Ustrd")), next((x.text or "" for x in e.iter("EndToEndId")), "")))
        if len(cur) != 1: bad("one currency is needed")
        if bal["OPBD"] + sum(o[2] if o[1] == "credit" else -o[2] for o in out) != bal["CLBD"]: bad("the entries do not add up to the closing balance")
        if s.q1("SELECT 1 FROM statements WHERE iban=? AND ref=?", iban, ref): raise Err(409, "this statement was already imported")
        last = s.q1("SELECT closing FROM statements WHERE iban=? ORDER BY id DESC LIMIT 1", iban)
        if last and last[0] != bal["OPBD"]: raise Err(409, "a statement before this one is missing")
        [s.closed(o[0]) for o in out]; cur = cur.pop(); i = s.run("INSERT INTO statements(ref,iban,currency,opening,closing) VALUES(?,?,?,?,?)", ref, iban, cur, bal["OPBD"], bal["CLBD"]).lastrowid
        s.db.executemany("INSERT INTO entries(statement,date,direction,amount,text,reference,currency) VALUES(?,?,?,?,?,?,?)", [(i, *o, cur) for o in out]); s.audit(r.user, "import statement", i)
        return 201, {"id": i, "iban": iban, "currency": cur, "opening": money(bal["OPBD"]), "closing": money(bal["CLBD"]), "entries": len(out)}

    # ---- entries and invoices ----
    def group(s, a): return {"id": a["id"], "items": [{"number": p["number"], "amount": money(p["amount"])} for p in s.q("SELECT i.number,p.amount FROM parts p JOIN invoices i ON i.id=p.invoice WHERE p.allocation=? ORDER BY p.rowid", a["id"])], "undone": a["undone"]}
    def left(s, e): return e["amount"] - e["settled"] - s.total("SELECT SUM(amount) FROM parts WHERE entry=? AND live", e["id"])
    def show(s, e):
        left = s.left(e); return {**{k: e[k] for k in ("id", "statement", "date", "direction", "currency", "text", "reference")}, "amount": money(e["amount"]), "allocated": money(e["amount"] - e["settled"] - left), "open": money(left),
                                  "status": "open" if left else "settled" if e["kind"] else "matched", "history": [s.group(a) for a in s.q("SELECT * FROM allocations WHERE entry=? ORDER BY id", e["id"])]}
    def entry(s, id): return s.q1("SELECT * FROM entries WHERE id=?", id) or bad404("entry")
    SUMS = """SELECT i.*,COALESCE((SELECT SUM(amount) FROM parts WHERE invoice=i.id AND live),0) paid,COALESCE((SELECT SUM(amount) FROM writeoffs WHERE invoice=i.id AND status='approved'),0) off,
        COALESCE((SELECT SUM(amount) FROM writeoffs WHERE invoice=i.id AND status='pending'),0) pending FROM invoices i """
    def inv(s, i):
        o = i["amount"] - i["paid"] - i["off"]; return {**{k: i[k] for k in ("number", "customer_id", "currency", "issued", "due")}, "amount": money(i["amount"]), "paid": money(i["paid"]), "written_off": money(i["off"]), "pending": money(i["pending"]), "outstanding": money(o),
                                                       "status": "paid" if not o else "partial" if o < i["amount"] else "open"}
    def free(s, i): return i["amount"] - i["paid"] - i["off"] - i["pending"]
    def invoice(s, number): m = re.fullmatch(r"INV-(\d{1,15})", str(number), re.A); return m and s.q1(s.SUMS + "WHERE i.n=?", int(m[1]))
    @route("GET", "/api/entries")
    def entries(s, r): return {"items": [e for e in map(s.show, s.q("SELECT * FROM entries ORDER BY id")) if r.query.get("status", e["status"]) == e["status"]]}
    @route("GET", "/api/entries/<id>")
    def one_entry(s, r, id): return s.show(s.entry(id))
    @route("GET", "/api/invoices")
    def invoices(s, r): return {"items": [i for i in map(s.inv, s.q(s.SUMS + "ORDER BY i.id")) if r.query.get("status", i["status"]) == i["status"]]}
    @route("GET", "/api/invoices/<number>")
    def one_invoice(s, r, number): return s.inv(s.invoice(number) or bad404("invoice"))
    def suggest(s, e):
        left, items, sum_, seen = s.left(e), [], 0, set()
        if e["direction"] != "credit" or not left: return {"items": [], "exact": False}
        for n in LOOK.findall(e["text"]) + LOOK.findall(e["reference"]):
            i = s.invoice("INV-" + n[-15:]) if len(n.lstrip("0")) <= 15 else None
            if not i or i["n"] in seen or i["currency"] != e["currency"] or s.free(i) <= 0: continue
            seen.add(i["n"]); give = min(s.free(i), left - sum(x[1] for x in items)); sum_ += s.free(i)
            if give > 0: items.append((i["number"], give))
        if not seen:
            same = [i for i in s.q(s.SUMS + "WHERE i.currency=?", e["currency"]) if s.free(i) == left]
            if len(same) == 1: items, sum_ = [(same[0]["number"], left)], left
        return {"items": [{"number": n, "amount": money(a)} for n, a in items], "exact": bool(items) and sum_ == left}
    @route("GET", "/api/entries/<id>/suggestions")
    def suggestions(s, r, id): return s.suggest(s.entry(id))
    @route("POST", "/api/entries/<id>/allocations", C)
    def allocate(s, r, id):
        e = s.entry(id); items = r.body.get("items"); todo = {}
        if not isinstance(items, list) or not items: bad("items is not valid")
        for x in items:
            i = s.invoice(x.get("number")) if isinstance(x, dict) else None
            if not i or i["id"] in todo or i["currency"] != e["currency"]: bad("an invoice number is unknown, repeated or in another currency")
            todo[i["id"]] = (i, cents(x.get("amount")))
        s.closed(e["date"])
        if e["direction"] != "credit" or sum(a for _, a in todo.values()) > s.left(e): raise Err(409, "more than this entry has open")
        if any(a > s.free(i) for i, a in todo.values()): raise Err(409, "more than an invoice has available")
        n = s.run("INSERT INTO allocations(entry) VALUES(?)", id).lastrowid; [s.run("INSERT INTO parts(allocation,entry,invoice,amount) VALUES(?,?,?,?)", n, id, i["id"], a) for i, a in todo.values()]
        s.audit(r.user, "allocate", f"entry {id} allocation {n}"); return 201, s.group(s.q1("SELECT * FROM allocations WHERE id=?", n))
    @route("POST", "/api/allocations/<id>/undo", C)
    def undo(s, r, id):
        a = s.q1("SELECT * FROM allocations WHERE id=?", id) or bad404("allocation"); why = reason(r.body); s.closed(s.entry(a["entry"])["date"])
        if a["undone"]: raise Err(409, "already undone")
        s.run("UPDATE allocations SET undone=? WHERE id=?", why, id); s.run("UPDATE parts SET live=0 WHERE allocation=?", id); s.audit(r.user, "undo", f"allocation {id}"); return s.group(s.q1("SELECT * FROM allocations WHERE id=?", id))
    def off(s, w): return {**{k: w[k] for k in ("id", "reason", "status", "requested_by", "decided_by")}, "number": s.q1("SELECT number FROM invoices WHERE id=?", w["invoice"])[0], "amount": money(w["amount"])}
    @route("POST", "/api/invoices/<number>/writeoffs", C, M)
    def write_off(s, r, number):
        i = s.invoice(number) or bad404("invoice"); b = r.body; a = cents(b.get("amount")); why = reason(b); s.closed(i["issued"])
        if a > s.free(i): raise Err(409, "more than the invoice has available")
        auto = s.total("SELECT SUM(amount) FROM writeoffs WHERE invoice=? AND status='approved' AND decided_by IS NULL", i["id"]) + a <= 2500
        n = s.run("INSERT INTO writeoffs(invoice,amount,reason,status,requested_by) VALUES(?,?,?,?,?)", i["id"], a, why, "approved" if auto else "pending", r.user["email"]).lastrowid; s.audit(r.user, "write off", f"{i['number']} write-off {n}"); return 201, s.off(s.q1("SELECT * FROM writeoffs WHERE id=?", n))
    @route("GET", "/api/writeoffs")
    def writeoffs(s, r): return {"items": [s.off(w) for w in s.q("SELECT * FROM writeoffs ORDER BY id") if r.query.get("status", w["status"]) == w["status"]]}
    @route("POST", "/api/writeoffs/<id>/decision", M)
    def decide(s, r, id):
        w = s.q1("SELECT * FROM writeoffs WHERE id=?", id) or bad404("write-off")
        if w["requested_by"] == r.user["email"]: raise Err(403, "someone else must decide on your request")
        d = one_of(r.body, "decision", ("approve", "reject"))
        if w["status"] != "pending": raise Err(409, "already decided")
        s.run("UPDATE writeoffs SET status=?,decided_by=? WHERE id=?", {"approve": "approved", "reject": "rejected"}[d], r.user["email"], id); s.audit(r.user, d, f"write-off {id}"); return s.off(s.q1("SELECT * FROM writeoffs WHERE id=?", id))
    @route("POST", "/api/entries/<id>/settle", C)
    def settle(s, r, id):
        e = s.entry(id); b = r.body; k = one_of(b, "kind", ("on_account",) if e["direction"] == "credit" else ("refund", "bank_fee")); reason(b); s.closed(e["date"]); left = s.left(e)
        if not left: raise Err(409, "nothing is open")
        s.run("UPDATE entries SET settled=?,kind=? WHERE id=?", left, k, id); s.audit(r.user, "settle " + k, f"entry {id}"); return s.show(s.entry(id))
    @route("POST", "/api/entries/<id>/reopen", C)
    def reopen(s, r, id):
        e = s.entry(id); reason(r.body); s.closed(e["date"])
        if not e["kind"]: raise Err(409, "this entry is not settled")
        s.run("UPDATE entries SET settled=0,kind=NULL WHERE id=?", id); s.audit(r.user, "reopen", f"entry {id}"); return s.show(s.entry(id))

    # ---- months and reports ----
    def month(s, m):
        if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", m, re.A): bad("month is not valid")
        return s.q1("SELECT * FROM months WHERE month=?", m)
    @route("POST", "/api/months/<m>/close", M)
    def close(s, r, m):
        old = s.month(m); left = [e["id"] for e in s.q("SELECT * FROM entries WHERE substr(date,1,7)=? ORDER BY id", m) if s.left(e)]
        if str(s.today())[:7] <= m or old and old["status"] == "closed" or left or s.q1("SELECT 1 FROM writeoffs w JOIN invoices i ON i.id=w.invoice WHERE w.status='pending' AND substr(i.issued,1,7)=?", m): raise Err(409, "this month cannot be closed yet", open_entries=left)
        s.run("INSERT OR REPLACE INTO months VALUES(?,'closed',?)", m, r.user["email"]); s.audit(r.user, "close", m); return dict(s.month(m))
    @route("POST", "/api/months/<m>/reopen", M)
    def reopen_month(s, r, m):
        old = s.month(m)
        if old and old["status"] == "closed" and old["closed_by"] == r.user["email"]: raise Err(403, "another manager must reopen it")
        reason(r.body)
        if not old or old["status"] != "closed": raise Err(409, "this month is not closed")
        s.run("UPDATE months SET status='open' WHERE month=?", m); s.audit(r.user, "reopen", m); return dict(s.month(m))
    @route("GET", "/api/months")
    def months(s, r): return {"items": [dict(m) for m in s.q("SELECT * FROM months ORDER BY month")]}
    @route("GET", "/api/reports/aging")
    def aging(s, r):
        d = iso_day(r.query.get("date")); out = {}
        for i in s.q(s.SUMS):
            n = (d - iso_day(i["due"])).days; k = "current" if n <= 0 else "d1_30" if n <= 30 else "d31_60" if n <= 60 else "d61_90" if n <= 90 else "over_90"; row = out.setdefault(i["currency"], dict.fromkeys(("current", "d1_30", "d31_60", "d61_90", "over_90", "total"), 0))
            o = i["amount"] - i["paid"] - i["off"]; row[k] += o; row["total"] += o
        return {"items": [{"currency": c, **{k: money(v) for k, v in out[c].items()}} for c in sorted(out)]}
    @route("GET", "/api/reports/totals")
    def totals(s, r):
        out = {}; keys = ("invoiced", "applied", "written_off", "outstanding", "received", "on_account", "open")
        def add(c, *v): row = out.setdefault(c, dict.fromkeys(keys, 0)); [row.__setitem__(k, row[k] + x) for k, x in v]
        for i in s.q(s.SUMS): add(i["currency"], ("invoiced", i["amount"]), ("applied", i["paid"]), ("written_off", i["off"]), ("outstanding", i["amount"] - i["paid"] - i["off"]))
        for e in s.q("SELECT * FROM entries"): add(e["currency"], *((("received", e["amount"]), ("on_account", e["settled"]), ("open", s.left(e))) if e["direction"] == "credit" else ()))
        return {"items": [{"currency": c, **{k: money(v) for k, v in out[c].items()}} for c in sorted(out)]}
    @route("GET", "/api/reports/invoices.csv")
    def export(s, r):
        f = io.StringIO(); w = csv.writer(f); w.writerow(("number", "customer", "currency", "amount", "outstanding", "status")); names = {c["id"]: c["name"] for c in s.q("SELECT * FROM customers")}
        for i in map(s.inv, s.q(s.SUMS + "ORDER BY i.id")): w.writerow([("'" + v if v[:1] in "=+-@" and v else v) for v in (i["number"], names[i["customer_id"]], i["currency"], i["amount"], i["outstanding"], i["status"])])
        return Raw(f.getvalue(), "text/csv; charset=utf-8", **{"Content-Disposition": "attachment; filename=invoices.csv"})

    # ---- screens ----
    def nav(s, u): return [("Entries", "/entries"), ("Invoices", "/invoices"), ("Customers", "/customers"), ("Write-offs", "/writeoffs")]
    @route("GET", "/customers")
    def customers_page(s, r): return s.page(r, "Customers", (form("/api/customers", "Add customer", field("Name", "name")) if r.user["role"] == C else "") + table(("Id", "Name"), [(c["id"], c["name"]) for c in s.q("SELECT * FROM customers")]))
    @route("GET", "/invoices")
    def invoices_page(s, r): names = {c["id"]: c["name"] for c in s.q("SELECT * FROM customers")}; return s.page(r, "Invoices", table(("Number", "Customer", "Outstanding", "Status"), [(i["number"], names[i["customer_id"]], i["outstanding"] + " " + i["currency"], i["status"]) for i in s.invoices(Req(r.user, {}, b"", {}, s))["items"]]))
    @route("GET", "/entries")
    def entries_page(s, r): return s.page(r, "Bank entries", table(("Entry", "Date", "Text", "Open", "Status"), [(link(f"/entries/{e['id']}", e["id"]), e["date"], e["text"], e["open"] + " " + e["currency"], e["status"]) for e in s.entries(Req(r.user, {}, b"", {}, s))["items"]]))
    @route("GET", "/entries/<id>")
    def entry_page(s, r, id):
        raw = s.entry(id); e = s.show(raw); g = s.suggest(raw); u = f"/api/entries/{id}"; b = table(("What", "Value"), [(k, e[k]) for k in ("date", "direction", "currency", "amount", "text", "reference", "allocated", "open", "status")])
        for a in e["history"]: b += f"<p>Allocation {a['id']}: {esc(', '.join(x['number'] + ' ' + x['amount'] for x in a['items']))} {esc('undone: ' + a['undone'] if a['undone'] else '')}</p>"
        if g["items"]: b += f"<p>Suggestion: {esc(', '.join(x['number'] + ' ' + x['amount'] for x in g['items']))}</p>"
        if r.user["role"] == C and e["status"] == "open":
            if g["items"]: b += f'<form data-api="{u}/accept"><button>Accept suggestion</button></form>'
            if e["direction"] == "credit": b += form(u + "/allocate-one", "Allocate", field("Invoice number", "number"), field("Amount", "amount"))
            b += form(u + "/settle", "Settle", field("Kind", "kind", options=("on_account",) if e["direction"] == "credit" else ("refund", "bank_fee")), field("Reason", "reason"))
        return s.page(r, f"Entry {id}", b)
    @route("POST", "/api/entries/<id>/accept", C)
    def accept(s, r, id): return s.allocate(Req(r.user, {}, json.dumps({"items": s.suggest(s.entry(id))["items"]}).encode(), {}, s), id)
    @route("POST", "/api/entries/<id>/allocate-one", C)
    def allocate_one(s, r, id): return s.allocate(Req(r.user, {}, json.dumps({"items": [r.body]}).encode(), {}, s), id)
    @route("GET", "/writeoffs")
    def writeoffs_page(s, r):
        b = ""
        for w in map(s.off, s.q("SELECT * FROM writeoffs WHERE status='pending'")):
            b += f"<p>{esc(w['number'])}: {esc(w['amount'])}, {esc(w['reason'])}, asked by {esc(w['requested_by'])}</p>"
            if r.user["role"] == M: b += "".join(form(f"/api/writeoffs/{w['id']}/decision", t, f'<input type="hidden" name="decision" value="{v}">') for t, v in (("Approve", "approve"), ("Reject", "reject")))
        return s.page(r, "Write-offs", b or "<p>Nothing is waiting.</p>")


def bad404(what): raise Err(404, "unknown " + what)


if __name__ == "__main__": Reconcile().main()
