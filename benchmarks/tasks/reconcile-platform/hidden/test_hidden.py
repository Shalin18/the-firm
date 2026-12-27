import csv, io, json, os, sys, unittest
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H + "/../../_platform")
from harness import *
HEAD = "number,customer_id,currency,amount,issued,due\n"


def camt(entries, ref="S1", opening="0.00", closing=None, iban="DE89370400440532013000", ccy="EUR", version="08", extra=""):
    """entries: (amount, date, text, reference); a negative amount is a debit."""
    c = lambda v: round(float(v) * 100); total = c(opening) + sum(c(e[0]) for e in entries); closing = closing or f"{total / 100:.2f}"; esc = lambda t: t.replace("&", "&amp;").replace("<", "&lt;")
    amt = lambda v: f'<Amt Ccy="{ccy}">{v.lstrip("-")}</Amt><CdtDbtInd>{"DBIT" if v[0] == "-" else "CRDT"}</CdtDbtInd>'
    bal = lambda k, v: f"<Bal><Tp><CdOrPrtry><Cd>{k}</Cd></CdOrPrtry></Tp>{amt(v)}<Dt><Dt>2026-11-01</Dt></Dt></Bal>"
    body = "".join(f"<Ntry>{amt(a)}<BookgDt><Dt>{d}</Dt></BookgDt><NtryDtls><TxDtls>" + (f"<Refs><EndToEndId>{esc(ref_)}</EndToEndId></Refs>" if ref_ else "") + (f"<RmtInf>{''.join(f'<Ustrd>{esc(p)}</Ustrd>' for p in t.split('|'))}</RmtInf>" if t else "") + "</TxDtls></NtryDtls></Ntry>" for a, d, t, ref_ in entries)
    return (f'<?xml version="1.0" encoding="UTF-8"?>{extra}<Document xmlns="urn:iso:std:iso:20022:tech:xsd:camt.053.001.{version}"><BkToCstmrStmt><Stmt><Id>{ref}</Id><Acct><Id><IBAN>{iban}</IBAN></Id></Acct>{bal("OPBD", opening)}{bal("CLBD", closing)}{body}</Stmt></BkToCstmrStmt></Document>').encode()


class T(Common, unittest.TestCase):
    SEED = json.load(open(H + "/../brief/seed.example.json")); NOW, MAKER, READER, CREATE, SCREEN = "2026-12-02T09:00:00", "chris", "audrey", ("POST", "/api/customers"), "/customers"

    def body(s, n, title=None): return {"name": title or f"Customer {n}"}
    def make(s, m, n, title=None): return m.ok(*s.CREATE, s.body(n, title))["id"]
    def kept(s, m): return [c["id"] for c in m.get("/api/customers")["items"]]
    def send(s, what, data, who="chris"): c, b, _ = s.u(who).raw("POST", f"/api/{what}/import", data if isinstance(data, bytes) else data.encode(), {"Content-Type": "text/csv" if what == "invoices" else "application/xml"}); return c, json.loads(b)
    def inv(s, *rows, issued="2026-11-01", due="2026-12-01"):
        """rows: (number, amount[, currency])"""
        if not s.kept(s.u("chris")): s.make(s.u("chris"), 1)
        c, r = s.send("invoices", HEAD + "".join(f"INV-{n},1,{(x or ['EUR'])[0]},{a},{issued},{due}\n" for n, a, *x in rows)); s.assertEqual(c, 201, r)
    def bank(s, *entries, **k):
        """entries: (amount[, text[, reference[, date]]]). Returns their ids."""
        old = [e["id"] for e in s.u("chris").get("/api/entries")["items"]]; c, r = s.send("statements", camt([(e[0], (e[3:4] or ["2026-11-10"])[0], (e[1:2] or [""])[0], (e[2:3] or [""])[0]) for e in entries], **k)); s.assertEqual(c, 201, r)
        return [e["id"] for e in s.u("chris").get("/api/entries")["items"] if e["id"] not in old]
    def al(s, e, *items, who="chris"): return s.u(who)("POST", f"/api/entries/{e}/allocations", {"items": [{"number": f"INV-{n}", "amount": a} for n, a in items]})
    def e(s, i): return s.u("chris").get(f"/api/entries/{i}")
    def i(s, n): return s.u("chris").get(f"/api/invoices/INV-{n}")
    def sug(s, i): r = s.u("chris").get(f"/api/entries/{i}/suggestions"); return [(x["number"], x["amount"]) for x in r["items"]], r["exact"]
    def off(s, n, a, who="chris"): return s.u(who)("POST", f"/api/invoices/INV-{n}/writeoffs", {"amount": a, "reason": "bank charge"})
    def act(s, who, path, **b): return s.u(who)("POST", "/api/" + path, b)

    def test_R01_customers(s): s.assertEqual([s.act("chris", "customers", name=n)[0] for n in (" ", "x" * 201, 5)], [400] * 3); s.assertEqual(s.act("mona", "customers", name="A")[0], 403); s.assertEqual(s.act("chris", "customers", name="Zażółć"), (201, {"id": s.kept(s.u("chris"))[-1], "name": "Zażółć"}))
    def test_R02_invoice_file(s):
        s.make(s.u("chris"), 1); data = "\ufeffdue,issued,amount,currency,customer_id,number\r\n2026-12-01,2026-11-01,1250.00,EUR,1,INV-00042\r\n"; s.assertEqual(s.send("invoices", data), (201, {"imported": 1})); s.assertEqual(s.i("00042"), {"number": "INV-00042", "customer_id": 1, "currency": "EUR", "amount": "1250.00", "issued": "2026-11-01", "due": "2026-12-01", "paid": "0.00", "written_off": "0.00", "pending": "0.00", "outstanding": "1250.00", "status": "open"})
        s.assertEqual([s.send("invoices", x)[0] for x in (HEAD.replace("due", "x"), b"\xff\xfe\x00", "")], [400] * 3); s.assertEqual(s.send("invoices", HEAD, "mona")[0], 403)
    def test_R02_all_or_nothing(s):
        s.make(s.u("chris"), 1); g = "1,EUR,5.00,2026-11-01,2026-12-01"; rows = [f"INV-1,{g}", f'"INV-\n2",{g}', f"INV-1,{g}", "INV-3,9,EUR,5.00,2026-11-01,2026-12-01", "INV-4,1,eur,5.00,2026-11-01,2026-12-01", "INV-5,1,EUR,0.00,2026-11-01,2026-12-01", "INV-6,1,EUR,5,2026-11-01,2026-12-01", "INV-7,1,EUR,5.00,2026-11-01,2026-10-01", "INV-8,1,EUR,5.00,2026-11-31,2026-12-01", "INV-9,1"]
        c, r = s.send("invoices", HEAD + "\n".join(rows)); s.assertEqual((c, [x["line"] for x in r["rows"]]), (400, [3, 5, 6, 7, 8, 9, 10, 11, 12])); s.assertTrue(all(x["reason"] for x in r["rows"])); s.assertEqual(s.u("chris").get("/api/invoices")["items"], [])
        s.assertEqual(s.send("invoices", HEAD + f"INV-1,{g}\n")[0], 201); s.assertEqual(s.send("invoices", HEAD + f"INV-1,{g}\n")[1]["rows"][0]["line"], 2)
    def test_R02_large_file(s):
        s.make(s.u("chris"), 1); t = time.time(); s.assertEqual(s.send("invoices", HEAD + "".join(f"INV-{n},1,EUR,10.00,2026-11-01,2026-12-01\n" for n in range(1, 20001)))[1], {"imported": 20000}); s.assertLess(time.time() - t, 10)
    def test_R03_statement_file(s):
        c, r = s.send("statements", open(H + "/../brief/statement.example.xml", "rb").read()); s.assertEqual((c, {k: r[k] for k in r if k != "id"}), (201, {"iban": "DE89370400440532013000", "currency": "EUR", "opening": "1000.00", "closing": "2235.00", "entries": 2}))
        a, b = s.u("audrey").get("/api/entries")["items"]; s.assertEqual({k: a[k] for k in a if k != "id"}, {"statement": r["id"], "date": "2026-11-12", "direction": "credit", "currency": "EUR", "amount": "1250.00", "text": "Payment inv 42", "reference": "E2E-77", "allocated": "0.00", "open": "1250.00", "status": "open", "history": []}); s.assertEqual((b["direction"], b["amount"], b["text"], b["reference"]), ("debit", "15.00", "", ""))
        s.bank(("5.00", "One|Two"), iban="GB29NWBK60161331926819", version="02", opening="-10.00"); s.assertEqual(s.u("chris").get("/api/entries")["items"][-1]["text"], "One Two")
    def test_R04_wrong_statements(s):
        E = [("5.00", "2026-11-10", "x", "")]; good = camt(E)
        for name, x in {"text": b"hello", "sum": camt(E, closing="5.01"), "doctype": camt(E, extra='<!DOCTYPE a [<!ENTITY b "boom">]>'), "iban": good.replace(b"IBAN", b"Other"), "date": good.replace(b"<BookgDt><Dt>2026-11-10</Dt></BookgDt>", b""), "currency": good.replace(b'<Ntry><Amt Ccy="EUR"', b'<Ntry><Amt Ccy="USD"'), "balance": good.replace(b"CLBD", b"CLAV")}.items(): s.assertEqual(s.send("statements", x)[0], 400, name)
        s.assertEqual(s.u("chris").get("/api/entries")["items"], []); s.assertEqual(s.send("statements", good)[0], 201); s.assertEqual([s.send("statements", x)[0] for x in (good, camt(E, "S2", "4.00"), camt(E, "S2", "5.00"), camt(E, iban="GB29NWBK60161331926819"))], [409, 409, 201, 201])
    def test_R05_entry_states(s):
        s.inv((1, "30.00")); a, b, c = s.bank(("30.00",), ("20.00",), ("-3.00",)); s.al(a, (1, "10.00")); x = s.e(a); s.assertEqual((x["allocated"], x["open"], x["status"]), ("10.00", "20.00", "open")); s.al(a, (1, "20.00")); s.assertEqual(s.e(a)["status"], "matched"); s.act("chris", f"entries/{b}/settle", kind="on_account", reason="advance")
        f = lambda q: [y["id"] for y in s.u("mona").get("/api/entries?status=" + q)["items"]]; s.assertEqual((f("open"), f("matched"), f("settled")), ([c], [a], [b])); s.assertEqual(s.u("chris")("GET", "/api/entries/999")[0], 404)
    def test_R06_invoice_states(s):
        s.inv((1, "30.00"), (2, "30.00"), (3, "30.00")); (a,) = s.bank(("40.00",)); s.al(a, (1, "10.00"), (2, "30.00")); s.assertEqual([(s.i(n)["paid"], s.i(n)["outstanding"], s.i(n)["status"]) for n in (1, 2, 3)], [("10.00", "20.00", "partial"), ("30.00", "0.00", "paid"), ("0.00", "30.00", "open")]); s.assertEqual([x["number"] for x in s.u("chris").get("/api/invoices?status=open")["items"]], ["INV-3"])
    def test_R07_numbers_in_text(s):
        s.inv(("00042", "10.00"), (421, "20.00"), (7, "5.00", "USD"), (8, "99.00")); ids = s.bank(("10.00", "Payment inv 42"), ("10.00", "INV#0042"), ("10.00", "iNv42."), ("10.00", "INV/42 INV-42"), ("30.00", "INV-421, then", "inv-42"), ("1.00", "XINV-42 INV-42a INV--42 INV 7"), ("25.00", "INV-42 INV-421"), ("50.00", "INV-42 INV-421"))
        one = ([("INV-00042", "10.00")], True); s.assertEqual([s.sug(i) for i in ids], [one] * 4 + [([("INV-421", "20.00"), ("INV-00042", "10.00")], True), ([], False), ([("INV-00042", "10.00"), ("INV-421", "15.00")], False), ([("INV-00042", "10.00"), ("INV-421", "20.00")], False)])
    def test_R07_same_amount(s): s.inv((1, "10.00"), (2, "20.00"), (3, "20.00"), (4, "10.00", "USD")); a, b, c = s.bank(("10.00", "thanks"), ("20.00", ""), ("11.00", "INV-99")); s.assertEqual([s.sug(x) for x in (a, b, c)], [([("INV-1", "10.00")], True), ([], False), ([], False)]); s.off(1, "4.00"); s.assertEqual(s.sug(a), ([], False))
    def test_R08_allocating(s):
        s.inv((1, "10.00"), (2, "20.00"), (3, "9.00", "USD")); a, d = s.bank(("25.00",), ("-5.00",)); s.assertEqual([s.al(a, *x)[0] for x in ([(9, "1.00")], [(1, "1.00"), (1, "1.00")], [(3, "1.00")], [(1, "0.00")], [(1, 5)], [], [(1, "10.01")], [(1, "10.00"), (2, "15.01")])], [400] * 6 + [409] * 2)
        s.assertEqual(s.al(d, (1, "5.00"))[0], 409); s.assertEqual(s.al(a, (1, "1.00"), who="mona")[0], 403); s.assertEqual(s.e(a)["open"], "25.00"); c, r = s.al(a, (2, "15.00"), (1, "10.00")); s.assertEqual((c, r["items"], r["undone"]), (201, [{"number": "INV-2", "amount": "15.00"}, {"number": "INV-1", "amount": "10.00"}], None))
        u = f"allocations/{r['id']}/undo"; s.assertEqual([s.act("chris", u, reason=" ")[0], s.act("chris", u, reason="wrong customer")[0], s.act("chris", u, reason="again")[0]], [400, 200, 409]); x = s.e(a); s.assertEqual((x["open"], x["history"][0]["undone"], s.i(2)["status"]), ("25.00", "wrong customer", "open")); s.al(a, (1, "10.00")); s.assertEqual(len(s.e(a)["history"]), 2)
    def test_R08_two_clerks_at_once(s): s.inv((1, "100.00"), (2, "100.00")); a, b = s.bank(("50.00",), ("500.00",)); r = together([lambda w=w: s.al(a, (1, "10.00"), who=w)[0] for w in ("chris", "cleo") * 8 if s.u(w)]); s.assertEqual(sorted(r), [201] * 5 + [409] * 11); r = together([lambda: s.al(b, (2, "30.00"))[0] for _ in range(8)]); s.assertEqual((r.count(201), s.i(2)["paid"]), (3, "90.00"))
    def test_R09_small_and_large_write_offs(s):
        s.inv((1, "100.00")); (a,) = s.bank(("100.00",)); c, w = s.off(1, "15.00"); s.assertEqual((c, w["status"], w["requested_by"], w["decided_by"]), (201, "approved", "chris@example.test", None)); s.assertEqual(s.off(1, "10.00")[1]["status"], "approved"); c, w = s.off(1, "0.01"); s.assertEqual(w["status"], "pending"); s.act("mona", f"writeoffs/{w['id']}/decision", decision="reject")
        w = s.off(1, "40.00")[1]; x = s.i(1); s.assertEqual((x["written_off"], x["pending"], x["outstanding"]), ("25.00", "40.00", "75.00")); s.assertEqual([s.al(a, (1, "35.01"))[0], s.off(1, "35.01")[0]], [409, 409]); d = lambda who, v="approve": s.act(who, f"writeoffs/{w['id']}/decision", decision=v)
        s.assertEqual([d("chris")[0], d("mona", "maybe")[0], d("mona")[0], d("max")[0]], [403, 400, 200, 409]); x = s.i(1); s.assertEqual((x["written_off"], x["pending"], x["outstanding"]), ("65.00", "0.00", "35.00"))
    def test_R09_nobody_approves_their_own(s): s.inv((1, "100.00")); w = s.off(1, "50.00", "mona")[1]; p = f"writeoffs/{w['id']}/decision"; s.assertEqual([s.act("mona", p, decision="approve")[0], s.act("max", p, decision="approve")[0]], [403, 200]); s.assertEqual(s.u("chris").get("/api/writeoffs?status=approved")["items"][0]["decided_by"], "max@example.test"); s.assertEqual(s.off(1, "1.00", "audrey")[0], 403)
    def test_R10_settling(s):
        s.inv((1, "4.00")); a, d = s.bank(("10.00",), ("-3.00",)); s.al(a, (1, "4.00")); S = lambda e, k, why="r": s.act("chris", f"entries/{e}/settle", kind=k, reason=why)[0]; s.assertEqual([S(a, "refund"), S(d, "on_account"), S(a, "on_account", ""), S(a, "on_account"), S(a, "on_account"), S(d, "bank_fee")], [400, 400, 400, 200, 409, 200])
        x = s.e(a); s.assertEqual((x["allocated"], x["open"], x["status"]), ("4.00", "0.00", "settled")); s.assertEqual([s.act("chris", f"entries/{a}/reopen", reason=w)[0] for w in ("", "found it", "again")], [400, 200, 409]); s.assertEqual(s.e(a)["open"], "6.00")
    def test_R11_closing(s):
        s.inv((1, "100.00")); s.inv((2, "50.00"), issued="2026-12-01", due="2026-12-31"); a, b, z = s.bank(("30.00",), ("20.00",), ("40.00", "", "", "2026-12-01")); C = lambda m="2026-11", who="mona": s.act(who, f"months/{m}/close"); c, r = C(); s.assertEqual((c, r["open_entries"]), (409, [a, b])); g = s.al(a, (1, "30.00"))[1]["id"]; s.act("chris", f"entries/{b}/settle", kind="on_account", reason="x")
        w = s.off(1, "30.00")[1]["id"]; s.assertEqual(C()[0], 409); s.act("mona", f"writeoffs/{w}/decision", decision="reject"); s.assertEqual([C(who="chris")[0], C("2026-12")[0], C("2026-13")[0], C()[0], C()[0]], [403, 409, 400, 200, 409])
        s.assertEqual([s.act("chris", f"allocations/{g}/undo", reason="x")[0], s.act("chris", f"entries/{b}/reopen", reason="x")[0], s.off(1, "1.00")[0], s.send("invoices", HEAD + "INV-9,1,EUR,1.00,2026-11-30,2026-12-30\n")[0], s.send("statements", camt([("1.00", "2026-11-30", "", "")], iban="GB29NWBK60161331926819"))[0]], [409] * 5); s.assertEqual(s.al(z, (1, "40.00"))[0], 201); s.assertEqual(s.i(1)["paid"], "70.00")
        R = lambda who, why="late invoice": s.act(who, "months/2026-11/reopen", reason=why)[0]; s.assertEqual([R("mona"), R("max", ""), R("max"), R("max")], [403, 400, 200, 409]); s.assertEqual(s.u("audrey").get("/api/months")["items"][0]["status"], "open"); s.assertEqual(s.act("chris", f"allocations/{g}/undo", reason="x")[0], 200); s.assertEqual(C()[1]["open_entries"], [a])
    def test_R12_aging(s):
        for n, due in enumerate(("2026-12-10", "2026-12-09", "2026-11-10", "2026-11-09", "2026-10-11", "2026-09-11", "2026-09-10"), 1): s.inv((n, f"{n}.00"), issued="2026-08-01", due=due)
        s.inv((20, "9.00", "AED")); (a,) = s.bank(("0.50",)); s.al(a, (2, "0.50")); s.assertEqual(s.u("mona").get("/api/reports/aging?date=2026-12-10")["items"], [{"currency": "AED", "current": "0.00", "d1_30": "9.00", "d31_60": "0.00", "d61_90": "0.00", "over_90": "0.00", "total": "9.00"}, {"currency": "EUR", "current": "1.00", "d1_30": "4.50", "d31_60": "9.00", "d61_90": "6.00", "over_90": "7.00", "total": "27.50"}]); s.assertEqual(s.u("mona")("GET", "/api/reports/aging?date=no")[0], 400)
    def test_R13_totals_always_agree(s):
        s.inv((1, "100.10"), (2, "200.20")); a, b, d = s.bank(("150.15",), ("60.05",), ("-7.00",)); s.al(a, (1, "100.10"), (2, "20.00")); s.al(b, (2, "10.05")); s.act("chris", f"entries/{b}/settle", kind="on_account", reason="x"); s.act("chris", f"entries/{d}/settle", kind="refund", reason="x"); s.off(2, "20.00"); s.off(2, "30.00"); s.act("chris", f"allocations/{s.e(b)['history'][0]['id']}/undo", reason="x")
        s.assertEqual(s.u("audrey").get("/api/reports/totals")["items"], [{"currency": "EUR", "invoiced": "300.30", "applied": "120.10", "written_off": "20.00", "outstanding": "160.20", "received": "210.20", "on_account": "50.00", "open": "40.10"}])
    def test_R14_export(s):
        s.make(s.u("chris"), 1, "=HYPERLINK(1)"); s.make(s.u("chris"), 2, 'A, "B"\nC'); s.send("invoices", HEAD + "INV-1,1,EUR,5.00,2026-11-01,2026-12-01\nINV-2,2,EUR,6.00,2026-11-01,2026-12-01\n"); c, b, h = s.u("audrey").raw("GET", "/api/reports/invoices.csv"); s.assertIn("csv", h["Content-Type"])
        s.assertEqual(list(csv.reader(io.StringIO(b.decode("utf-8-sig"), newline=""))), [["number", "customer", "currency", "amount", "outstanding", "status"], ["INV-1", "'=HYPERLINK(1)", "EUR", "5.00", "5.00", "open"], ["INV-2", 'A, "B"\nC', "EUR", "6.00", "6.00", "open"]])
    def test_R15_a_month_end_on_screen(s):
        s.inv((1, "100.00"), (2, "60.00")); a, b = s.bank(("100.00", "INV 1"), ("30.00", "part")); c = s.chrome("chris", 375); c.go("/entries"); c.sees("INV 1"); c.go(f"/entries/{a}"); c.click("Accept suggestion"); c.sees("matched"); c.go(f"/entries/{b}"); c.fill("Invoice number", "INV-77"); c.fill("Amount", "30.00"); c.click("Allocate"); c.until("[...document.querySelectorAll('[role=alert]')].some(e=>e.innerText.trim())")
        c.fill("Invoice number", "INV-2"); c.fill("Amount", "20.00"); c.click("Allocate"); c.sees("INV-2"); s.a.restart(); c.go(f"/entries/{b}"); c.fill("Kind", "on_account"); c.fill("Reason", "advance"); c.click("Settle"); c.sees("settled"); s.off(2, "40.00"); m = s.chrome("mona"); m.go("/writeoffs"); m.sees("INV-2"); m.click("Approve"); m.until("![...document.querySelectorAll('button')].some(e=>e.offsetParent&&/^(approve|reject)/i.test((e.innerText||'').trim()))"); c.go("/invoices"); c.sees("Customer 1"); s.assertEqual((s.i(1)["status"], s.i(2)["status"]), ("paid", "paid")); s.assertEqual(s.act("mona", "months/2026-11/close")[0], 200)


if __name__ == "__main__": unittest.main()
