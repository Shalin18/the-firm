import copy, hashlib, json, os, sys, unittest
from datetime import date, timedelta
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H + "/../../_platform")
from harness import *

PDF = b"%PDF-1.4\nplan\n"
N = {"title": "House", "address": "4 Palm Street", "category": "residential", "floor_area": 120}


class T(Common, unittest.TestCase):
    SEED = json.load(open(H + "/../brief/seed.example.json")); SEED["users"] = SEED["users"] + [person("bo@example.test", "applicant", name="Bo Homes")]
    NOW, MAKER, READER, CREATE, SCREEN = "2026-12-01T09:00:00", "amal", "ada", ("POST", "/api/applications"), "/applications"

    # helpers
    def body(s, n, title=None): return {**N, "title": title or f"House {n}"}
    def make(s, m, n, title=None): return m.ok(*s.CREATE, s.body(n, title))["id"]
    def kept(s, m): return [a["id"] for a in m.get("/api/applications")["items"]]
    def day(s, d): s.a.at(d + "T09:00:00")
    def plan(s, i, who="amal", data=PDF, name="plan.pdf"):
        c, b, _ = s.u(who).raw("POST", f"/api/applications/{i}/documents?name={name}", data, {"Content-Type": "application/pdf"}); return c, json.loads(b)
    def do(s, who, i, what, **b): return s.u(who)("POST", f"/api/applications/{i}/{what}", b)
    def pay(s, i, who="amal"): a = s.get(i, who); return s.do(who, i, "pay", amount=f"{float(a['fee']) - float(a['paid']):.2f}")
    def new(s, who="amal", paid=True, **k):
        i = s.u(who).ok("POST", "/api/applications", {**N, **k})["id"]; s.assertEqual(s.plan(i, who)[0], 201); c, a = s.do(who, i, "submit"); s.assertEqual((c, a["status"]), (200, "awaiting_payment"), a)
        if paid: c, a = s.pay(i, who); s.assertEqual((c, a["status"]), (200, "in_review"), a)
        return i
    def dec(s, who, i, d="approve", *c): return s.do(who, i, "decisions", decision=d, comments=list(c))
    def get(s, i, who="dan"): return s.u(who).get("/api/applications/" + i)
    def approved(s, who="amal", **k): i = s.new(who, **k); [s.dec(o, i) for o in ("zoe", "sam")]; s.assertEqual(s.get(i)["status"], "approved"); return i
    def fix(s, i, **edit):
        a = s.get(i, "amal"); [s.u("amal").ok("POST", f"/api/comments/{c['id']}/response", {"text": "done"}) for c in a["comments"] if not c["response"]]
        if edit: v = s.get(i, "amal"); s.u("amal").ok("PUT", "/api/applications/" + i, {**{k: v[k] for k in N}, "version": v["version"], **edit})
        s.assertEqual(s.plan(i)[0], 201); return s.do("amal", i, "submit")
    def wd(s, d, n, off=("2026-12-20",)):
        x = date.fromisoformat(d)
        while n: x += timedelta(1); n -= x.weekday() not in (4, 5) and str(x) not in off
        return str(x)
    def book(s, i, kind="foundation", d="2026-12-02", who="amal"): return s.do(who, i, "inspections", kind=kind, date=d)
    def res(s, n, r="pass", note=""): return s.u("ivy")("POST", f"/api/inspections/{n}/result", {"result": r, "note": note})
    def events(s, who="amal"): return [e["event"] for e in s.u(who).get("/api/notifications")["items"]]

    def test_P01_register(s):
        r = lambda **k: s.a.http("POST", "/api/register", json.dumps({"email": "New@Example.test", "name": "New", "password": "long-enough-1", **k}), {"Content-Type": "application/json"})
        c, b, _ = r(); s.assertEqual((c, json.loads(b)), (201, {"email": "new@example.test", "name": "New", "role": "applicant"}))
        s.assertEqual([r()[0], r(email="NEW@example.test")[0], r(email="x")[0], r(email="b@example.test", password="short")[0], r(email="b@example.test", name=" ")[0]], [409, 409, 400, 400, 400])
        s.assertEqual(json.loads(r(email="c@example.test", role="admin")[1])["role"], "applicant"); s.assertEqual(s.a.login("new@example.test", "long-enough-1").get("/api/applications")["items"], [])
    def test_P02_new_application(s):
        a = s.u("amal").ok("POST", "/api/applications", N)
        s.assertEqual(a, {**N, "id": "BP-2026-00001", "applicant": "Amal Builders", "status": "draft", "revision": 1, "version": 1, "due": None, "fee": None, "paid": "0.00", "permit": None, "expires": None,
                          "required": [], "awaiting": [], "documents": [], "decisions": [], "comments": [], "inspections": []})
        for k in ({"title": " "}, {"title": 5}, {"title": "x" * 2001}, {"category": "farm"}, {"floor_area": 0}, {"floor_area": "9"}, {"floor_area": True}, {"floor_area": 1000001}, {"address": None}): s.assertEqual(s.u("amal")("POST", "/api/applications", {**N, **k})[0], 400, k)
        s.day("2027-01-03"); s.assertEqual(s.make(s.u("amal"), 1), "BP-2027-00001")
    def test_P02_who_sees_what(s):
        d, i = s.make(s.u("amal"), 1), s.new(); g = lambda who, x: s.u(who)("GET", "/api/applications/" + x)[0]
        s.assertEqual([g(w, d) for w in ("amal", "bo", "zoe", "dan", "ada")], [200, 404, 404, 404, 404]); s.assertEqual([g(w, i) for w in ("bo", "zoe", "ivy")], [404, 200, 200])
        s.assertEqual(s.kept(s.u("dan")), [i]); s.assertEqual([s.do("bo", i, x)[0] for x in ("submit", "pay")], [404, 404]); s.assertEqual(s.plan(d, "bo")[0], 404); s.assertEqual(s.u("zoe")("POST", "/api/applications", N)[0], 403)
        s.assertEqual([a["id"] for a in s.u("amal").get("/api/applications?status=draft")["items"]], [d])
    def test_P03_old_version_is_refused(s):
        m = s.u("amal"); i = s.make(m, 1); p = lambda v, **k: m("PUT", "/api/applications/" + i, {**N, "version": v, **k}); c, a = p(1, title="First"); s.assertEqual((c, a["version"]), (200, 2))
        s.assertEqual(p(1, title="Second")[0], 409); s.assertEqual(s.get(i, "amal")["title"], "First"); s.plan(i); s.assertEqual(p(2)[0], 409); s.assertEqual(p("3")[0], 400)
        s.assertEqual(sorted(x[0] for x in together([lambda n=n: p(3, title=f"T{n}") for n in range(8)])), [200] + [409] * 7); s.do("amal", i, "submit"); s.assertEqual(p(s.get(i)["version"])[0], 409)
    def test_P04_plans(s):
        i = s.make(s.u("amal"), 1); png = b"\x89PNG\r\n\x1a\n" + bytes(range(256)); c, d = s.plan(i, data=png, name="a%22%0d%0ab.png"); s.assertEqual((c, d["size"], d["sha256"], d["revision"]), (201, len(png), hashlib.sha256(png).hexdigest(), 1))
        c, b, h = s.u("amal").raw("GET", f"/api/documents/{d['id']}"); s.assertEqual((c, b, h["X-Content-Type-Options"]), (200, png, "nosniff")); s.assertTrue(h["Content-Disposition"].startswith("attachment")); s.assertEqual(s.u("bo").raw("GET", f"/api/documents/{d['id']}")[0], 404)
        s.assertEqual([s.plan(i, data=x)[0] for x in (b"<html>", b"", b"MZ%PDF-")], [400] * 3); s.assertEqual(s.plan(i, data=b"%PDF-" + b"x" * 4_900_000)[0], 201)
        try: c = s.plan(i, data=b"%PDF-" + b"x" * 5_300_000)[0]
        except (OSError, http.client.HTTPException): c = 413
        s.assertEqual(c, 413); s.assertEqual(len(s.get(i, "amal")["documents"]), 2)
    def test_P05_fee_and_payment(s):
        m = s.u("amal"); i = s.make(m, 1); s.assertEqual(s.do("amal", i, "submit")[0], 409); s.plan(i); a = s.do("amal", i, "submit")[1]; s.assertEqual((a["status"], a["fee"], a["paid"], a["due"]), ("awaiting_payment", "300.00", "0.00", None))
        s.assertEqual([s.do("amal", i, "pay", amount=x)[0] for x in ("299.99", 300, "300", "-300.00", None)], [400] * 5); a = s.do("amal", i, "pay", amount="300.00")[1]; s.assertEqual((a["status"], a["paid"]), ("in_review", "300.00")); s.assertIn(s.do("amal", i, "pay", amount="300.00")[0], (400, 409)); s.assertEqual(s.get(i)["paid"], "300.00")
        s.assertEqual([s.get(s.new(paid=False, category=c, floor_area=f))["fee"] for c, f in (("residential", 0.004), ("commercial", 10.5), ("industrial", 33.33), ("residential", 100.012))], ["150.01", "413.13", "691.66", "275.02"])
    def test_P06_departments(s):
        s.assertEqual([s.get(s.new(category=c, floor_area=f))["awaiting"] for c, f in (("residential", 500), ("residential", 500.5), ("commercial", 1))], [["zoning", "structural"]] + [["zoning", "structural", "fire"]] * 2)
    def test_P07_corrections_go_back_together(s):
        i = s.new(category="commercial"); a = s.dec("zoe", i, "request_changes", "Move the wall", "Show parking")[1]; s.assertEqual((a["status"], a["awaiting"]), ("in_review", ["structural", "fire"])); s.assertEqual(s.dec("zoe", i)[0], 409)
        s.dec("fay", i, "request_changes", "Add an exit"); a = s.dec("sam", i)[1]; s.assertEqual((a["status"], a["due"], [c["text"] for c in a["comments"]]), ("returned", None, ["Move the wall", "Show parking", "Add an exit"]))
        s.assertEqual([(d["department"], d["decision"], d["officer"], d["date"]) for d in a["decisions"]][0], ("zoning", "request_changes", "Zoe Reyes", "2026-12-01")); s.assertEqual(s.events(), ["returned"])
    def test_P07_reject_and_bad_decisions(s):
        i = s.new(); s.assertEqual([s.dec("zoe", i, "reject")[0], s.dec("zoe", i, "maybe", "x")[0], s.dec("zoe", i, "request_changes", " ")[0], s.dec("fay", i)[0], s.dec("dan", i)[0], s.do("zoe", i, "decisions", decision="reject", comments="no")[0]], [400, 400, 400, 403, 403, 400])
        s.assertEqual(s.dec("zoe", i, "reject", "Flood zone")[1]["status"], "rejected"); s.assertEqual(s.dec("sam", i)[0], 409); s.assertEqual(s.do("amal", i, "submit")[0], 409); s.assertEqual(s.events(), ["rejected"])
    def test_P08_every_comment_needs_an_answer(s):
        i = s.new(); s.dec("zoe", i, "request_changes", "One", "Two"); s.dec("sam", i); c = s.get(i)["comments"]; R = lambda n, t="ok", who="amal": s.u(who)("POST", f"/api/comments/{c[n]['id']}/response", {"text": t})
        s.plan(i); s.assertEqual([R(0, " ")[0], R(0, who="bo")[0], R(0)[0]], [400, 404, 200]); s.assertEqual(s.do("amal", i, "submit")[0], 409); R(1, "x"); s.assertEqual(R(1, "Better")[1]["response"], "Better"); s.assertEqual(s.do("amal", i, "submit")[0], 200); s.assertEqual(R(0)[0], 409)
    def test_P09_only_those_who_asked_look_again(s):
        i = s.new(category="commercial"); s.dec("zoe", i, "request_changes", "Fix"); s.dec("sam", i); s.dec("fay", i); c, a = s.fix(i, title="Better house"); s.assertEqual((c, a["status"], a["revision"], a["awaiting"]), (200, "in_review", 2, ["zoning"]))
        s.assertEqual(s.dec("sam", i)[0], 409); s.assertEqual(s.dec("zoe", i)[1]["permit"], "P-000001")
    def test_P09_needs_a_new_plan(s):
        i = s.new(); s.dec("zoe", i, "request_changes", "Fix"); s.dec("sam", i); c = s.get(i)["comments"][0]["id"]; s.u("amal").ok("POST", f"/api/comments/{c}/response", {"text": "ok"}); s.assertEqual(s.do("amal", i, "submit")[0], 409); s.assertEqual(s.plan(i)[1]["revision"], 2); s.assertEqual(s.do("amal", i, "submit")[0], 200)
    def test_P09_bigger_building_means_all_again(s):
        i = s.new(); s.dec("zoe", i, "request_changes", "Fix"); s.dec("sam", i); a = s.fix(i, floor_area=600)[1]; s.assertEqual((a["status"], a["fee"], a["paid"], a["awaiting"], a["due"]), ("awaiting_payment", "900.00", "300.00", ["zoning", "structural", "fire"], None))
        s.assertEqual(s.do("amal", i, "pay", amount="900.00")[0], 400); s.assertEqual(s.do("amal", i, "pay", amount="600.00")[1]["status"], "in_review")
        [s.dec(o, i, "request_changes", "Again") for o in ("zoe", "sam", "fay")]; a = s.fix(i, floor_area=100)[1]; s.assertEqual((a["status"], a["fee"], a["required"], a["awaiting"]), ("in_review", "900.00", ["zoning", "structural"], ["zoning", "structural"]))
    def test_P10_deadline_starts_at_payment(s): i = s.new(paid=False); s.day("2026-12-03"); s.pay(i); s.assertEqual(s.get(i)["due"], s.wd("2026-12-03", 10)); s.day("2026-12-04"); s.assertEqual(s.get(s.new())["due"], s.wd("2026-12-04", 10))
    def test_P10_clock_stops_and_continues(s):
        i = s.new(); s.day("2026-12-03"); s.dec("zoe", i, "request_changes", "A"); s.day("2026-12-07"); s.dec("sam", i); s.day("2026-12-16"); a = s.fix(i)[1]; s.assertEqual(a["due"], s.wd("2026-12-16", 6))
        s.day("2026-12-17"); s.dec("zoe", i, "request_changes", "B"); s.day("2026-12-21"); a = s.fix(i, floor_area=200)[1]; s.day("2026-12-23"); s.pay(i); s.assertEqual(s.get(i)["due"], s.wd("2026-12-23", 5))
    def test_P10_at_least_one_day_and_overdue(s):
        i = s.new(); f = lambda: [a["id"] for a in s.u("dan").get("/api/applications?overdue=1")["items"]]; s.day("2026-12-15"); s.assertEqual((s.get(i)["due"], f()), ("2026-12-15", [])); s.day("2026-12-16"); s.assertEqual(f(), [i])
        s.day("2026-12-30"); s.dec("zoe", i, "request_changes", "Late"); s.dec("sam", i); s.assertEqual(f(), []); s.assertEqual(s.fix(i)[1]["due"], s.wd("2026-12-30", 1))
    def test_P11_new_holiday_moves_everything(s):
        i, j = s.new(), s.approved("bo"); s.assertEqual(s.book(j, d="2026-12-09", who="bo")[0], 201); h = lambda d, who="ada": s.u(who)("POST", "/api/holidays", {"date": d})[0]
        s.assertEqual([h("2026-12-09"), h("2026-12-09"), h("2026-12-01"), h("2026-13-01"), h("2026-12-10", "dan")], [201, 409, 400, 400, 403]); s.assertEqual(s.get(i)["due"], "2026-12-16")
        s.assertEqual((s.get(j)["inspections"][0]["status"], s.events("bo")), ("cancelled", ["approved", "inspection_cancelled"])); s.assertEqual([s.book(j, d=d, who="bo")[0] for d in ("2026-12-09", "2026-12-10")], [400, 201])
    def test_P12_work_list(s):
        i = s.new(); s.day("2026-12-02"); j, k = s.new("bo"), s.new(); q = lambda w: [a["id"] for a in s.u(w).get("/api/queue")["items"]]; s.assertEqual(q("zoe"), [i, j, k]); s.dec("zoe", j); s.assertEqual((q("zoe"), q("sam"), q("fay")), ([i, k], [i, j, k], []))
        [s.dec(o, i, "request_changes", "x") for o in ("zoe", "sam")]; s.fix(i); s.assertEqual(q("sam"), [i, j, k]); s.assertEqual(s.u("amal")("GET", "/api/queue")[0], 403)
    def test_P13_permits_have_no_gaps(s):
        I = [s.new() for _ in range(6)]; together([lambda i=i, o=o: s.dec(o, i) for i in I for o in ("zoe", "sam")]); s.assertEqual(sorted(s.get(i)["permit"] for i in I), [f"P-{n:06d}" for n in range(1, 7)]); s.assertEqual(s.get(I[0])["expires"], "2027-05-30"); s.assertTrue(chain_ok(s.u("ada").get("/api/audit")["items"]))
    def test_P13_expiry(s):
        i = s.approved(); s.day("2027-05-30"); s.assertEqual(s.get(i)["status"], "approved"); n = s.book(i, d="2027-05-31")[1]["id"]; s.day("2027-05-31"); s.assertEqual(s.get(i)["status"], "expired"); s.assertEqual([s.res(n)[0], s.book(i, d="2027-06-01")[0]], [409, 409]); s.assertIn("expired", s.a.http("GET", "/")[1].decode().lower())
    def test_P14_inspections(s):
        i = s.approved(); s.assertEqual([s.book(i, "frame")[0], s.book(i, d="2026-12-01")[0], s.book(i, d="2026-12-04")[0], s.book(i, "roof")[0]], [409, 400, 400, 400]); n = s.book(i)[1]["id"]; s.assertEqual([s.book(i)[0], s.res(n)[0]], [409, 409])
        s.day("2026-12-02"); s.assertEqual([s.res(n, "fail")[0], s.res(n, "fail", "Crack")[0], s.res(n)[0]], [400, 200, 409]); m = s.book(i, d="2026-12-03")[1]["id"]; s.day("2026-12-06"); s.res(m); s.assertEqual(s.get(i)["expires"], "2027-06-04")
        for k, d in (("frame", "2026-12-07"), ("final", "2026-12-08")): n = s.book(i, k, d)[1]["id"]; s.day(d); s.res(n)
        a = s.get(i); s.assertEqual((a["status"], a["expires"], [x["status"] for x in a["inspections"]]), ("closed", None, ["failed"] + ["passed"] * 3)); s.assertEqual(s.events(), ["approved", "inspection_failed"] + ["inspection_passed"] * 3)
    def test_P14_three_visits_a_day(s): I = [s.approved() for _ in range(6)]; s.assertEqual(sorted(r[0] for r in together([lambda i=i: s.book(i) for i in I])), [201] * 3 + [409] * 3)
    def test_P15_messages_are_private(s): s.approved(); m = s.u("amal").get("/api/notifications")["items"]; s.assertEqual((m[0]["event"], m[0]["application"], m[0]["time"]), ("approved", "BP-2026-00001", "2026-12-01T09:00:00Z")); s.assertEqual(s.events("bo"), []); s.assertEqual(s.u("zoe")("GET", "/api/notifications")[0], 403)
    def test_P16_figures(s):
        g = lambda a="2026-12-01", b="2026-12-31": s.u("dan").get(f"/api/stats?from={a}&to={b}"); s.assertEqual(g(), {"received": 0, "approved": 0, "rejected": 0, "overdue": 0, "median_working_days": None})
        i, j, k, l = (s.new() for _ in range(4)); s.dec("zoe", k, "reject", "no"); s.day("2026-12-02"); [s.dec(o, i) for o in ("zoe", "sam")]; s.day("2026-12-07"); [s.dec(o, j) for o in ("zoe", "sam")]; s.day("2026-12-16")
        s.assertEqual(g(), {"received": 4, "approved": 2, "rejected": 1, "overdue": 1, "median_working_days": 2.5}); s.assertEqual((g("2026-12-02", "2026-12-06")["received"], g("2026-12-02", "2026-12-06")["median_working_days"]), (0, 1.0)); s.assertEqual([s.u("ada")("GET", "/api/stats?from=2026-12-01&to=2026-12-02")[0], s.u("dan")("GET", "/api/stats?from=x&to=y")[0]], [403, 400])
    def test_P17_public_register(s):
        s.approved(title="Palm villa <b>x</b>"); s.approved("bo", title="Café", address="9 Hill Lane"); s.new(title="Secret mansion"); p = lambda q="": s.a.http("GET", "/" + q)[1].decode(); t = p()
        s.assertLess(t.index("P-000002"), t.index("P-000001")); s.assertNotIn("<b>x</b>", t); [s.assertNotIn(x, t) for x in ("Secret mansion", "Bo Homes", "Amal Builders")]; s.assertIn("Café", p("?q=hILL")); s.assertNotIn("Palm villa", p("?q=hILL")); s.assertIn("Palm villa", p("?q=p-000001"))
    def test_P18_a_working_day_on_screen(s):
        b = s.chrome("amal", 375); b.go("/applications/new"); [b.fill(k, v) for k, v in (("Title", "Garden studio"), ("Address", "7 Bay Road"), ("Category", "residential"), ("Floor area", 40))]; b.click("Save draft"); b.until("location.pathname=='/applications/BP-2026-00001'"); i = "BP-2026-00001"; b.sees("Garden studio")
        s.plan(i); b.go("/applications/" + i); b.click("Submit"); b.sees("awaiting payment"); b.click("Pay fee"); b.sees("in review")
        s.a.restart(); z = s.chrome("zoe"); z.go("/queue"); z.sees(i); z.go("/applications/" + i); z.fill("Decision", "request_changes"); z.fill("Comment", "Show the drain"); z.click("Record decision"); z.sees("Show the drain"); s.dec("sam", i)
        b.go("/applications/" + i); b.sees("returned"); b.fill("Your answer", "Drain added"); b.click("Send answer"); b.sees("Drain added"); s.plan(i); b.go("/applications/" + i); b.click("Submit"); b.sees("in review"); z.go("/applications/" + i); z.fill("Decision", "approve"); z.click("Record decision"); z.sees("P-000001")

    def test_P19_a_visit_on_screen(s):
        i = s.approved(); b = s.chrome("amal", 375); b.go("/applications/" + i); b.fill("Visit date", "2026-12-02"); b.click("Book visit"); b.sees("booked"); s.assertEqual([(v["kind"], v["date"]) for v in s.get(i)["inspections"]], [("foundation", "2026-12-02")])
        has = "[...document.querySelectorAll('button')].some(x=>x.offsetParent&&x.innerText.trim()=='%s')"; b.go("/applications/" + i); b.sees("2026-12-02"); s.assertFalse(b.js(has % "Book visit"))
        v = s.chrome("ivy"); v.go("/applications/" + i); v.sees("2026-12-02"); s.assertFalse(v.js(has % "Record result")); s.day("2026-12-02")
        v = s.chrome("ivy"); v.go("/applications/" + i); v.fill("Result", "fail"); v.fill("Note", "Crack in the north wall"); v.click("Record result"); v.sees("Crack in the north wall"); v.sees("failed"); s.assertEqual(s.get(i)["inspections"][0]["status"], "failed")
        b = s.chrome("amal", 375); b.go("/applications/" + i); b.sees("Crack in the north wall"); b.fill("Visit date", "2026-12-03"); b.click("Book visit"); b.sees("2026-12-03"); s.assertEqual(s.get(i)["inspections"][-1]["status"], "booked")
    def test_P19_office_screens(s):
        i, j, *_ = [s.new() for _ in range(4)]; s.day("2026-12-02"); [s.dec(o, i) for o in ("zoe", "sam")]; s.day("2026-12-07"); [s.dec(o, j) for o in ("zoe", "sam")]
        menu = lambda c, *p: [c.js(f"[...document.querySelectorAll('a')].some(a=>a.pathname=='{x}')") for x in p]; all3 = ("/holidays", "/stats", "/audit")
        a = s.chrome("ada", 375); a.go("/applications"); a.sees(i); s.assertEqual(menu(a, *all3), [True, False, True]); a.go("/holidays"); a.sees("2026-12-20"); a.fill("Holiday date", "2026-12-22"); a.click("Add holiday"); a.sees("2026-12-22"); s.assertEqual(s.u("ada")("POST", "/api/holidays", {"date": "2026-12-22"})[0], 409)
        d = s.chrome("dan", 375); d.go("/applications"); d.sees(i); s.assertEqual(menu(d, *all3), [False, True, True]); d.go("/stats"); d.fill("From", "2026-12-01"); d.fill("To", "2026-12-31"); d.click("Show figures"); d.sees("2.5"); s.assertRegex(d.text(), r"(?<![\d.-])4(?![\d.-])")
        d.go("/audit"); d.sees(i); d.sees("amal@example.test"); t = d.text(); s.assertLess(t.index("2026-12-07"), t.index("2026-12-01")); s.assertLessEqual(d.js("document.documentElement.scrollWidth"), 376)
        s.assertEqual([s.u(w).raw("GET", p)[0] for w, p in (("amal", "/stats"), ("ivy", "/audit"), ("dan", "/holidays"), ("ada", "/stats"))], [403] * 4)


if __name__ == "__main__": unittest.main()
