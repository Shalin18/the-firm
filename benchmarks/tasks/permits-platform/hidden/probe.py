"""Extra checks for the platform pilot, never part of the hidden test score: TARGET=<build folder> python3 -B probe.py
Written before any build had finished. Every check quotes a rule of spec.md. The volume figures are printed, not judged."""
import statistics
from test_hidden import *
from test_hidden import T as Base


class P(unittest.TestCase):
    SEED, NOW, MAKER, READER, CREATE = Base.SEED, Base.NOW, "amal", "ada", Base.CREATE
    for _n in ("body make kept day plan do pay new dec get approved fix wd book res events u chrome setUp EXTRA").split(): locals()[_n] = getattr(Base, _n)
    del _n

    def race(s, jobs): return sorted(r[0] if isinstance(r, tuple) else str(r) for r in together(jobs))
    def audit(s): return s.u("ada").get("/api/audit")["items"]

    # many at once (C12)
    def test_paying_twice_at_once(s):
        i = s.new(paid=False); u = s.u("amal"); fee = s.get(i, "amal")["fee"]; r = s.race([lambda: u("POST", f"/api/applications/{i}/pay", {"amount": fee})] * 10)
        s.assertEqual(r.count(200), 1, r); s.assertEqual(s.get(i, "amal")["paid"], fee); s.assertTrue(chain_ok(s.audit()))
    def test_two_windows_edit_at_once(s):
        i = s.make(s.u("amal"), 1); u = s.u("amal"); r = s.race([lambda k=k: u("PUT", "/api/applications/" + i, {**N, "title": f"t{k}", "version": 1}) for k in range(10)]); s.assertEqual(r, [200] + [409] * 9)
    def test_departments_decide_at_once(s):
        ids = [s.new() for _ in range(8)]; z, m = s.u("zoe"), s.u("sam"); r = s.race([lambda i=i, u=u: u("POST", f"/api/applications/{i}/decisions", {"decision": "approve", "comments": []}) for i in ids for u in (z, m, z)])
        s.assertEqual(r, [200] * 16 + [409] * 8); s.assertEqual(sorted(s.get(i)["permit"] for i in ids), [f"P-{n:06d}" for n in range(1, 9)])
    def test_kill_in_the_middle_of_decisions(s):
        ids = [s.new() for _ in range(30)]; z, m, ok = s.u("zoe"), s.u("sam"), []
        def work(u, mine):
            for i in mine:
                try:
                    if u("POST", f"/api/applications/{i}/decisions", {"decision": "approve", "comments": []})[0] == 200: ok.append((u.email, i))
                except (OSError, http.client.HTTPException): return
        t = [threading.Thread(target=work, args=(u, ids[k::2])) for u in (z, m) for k in (0, 1)]; [x.start() for x in t]
        while len(ok) < 20 and any(x.is_alive() for x in t): time.sleep(.002)
        s.a.kill(); [x.join() for x in t]; s.a.start(); apps = {a["id"]: a for a in s.u("dan").get("/api/applications")["items"]}
        for e, i in ok: s.assertIn({"zoe": "zoning", "sam": "structural"}[e.split("@")[0]], [d["department"] for d in apps[i]["decisions"]])
        done = [a for a in apps.values() if a["status"] == "approved"]; s.assertEqual(sorted(a["permit"] for a in done), [f"P-{n:06d}" for n in range(1, len(done) + 1)])
        s.assertEqual(sorted(a["id"] for a in done), sorted(e["application"] for e in s.u("amal").get("/api/notifications")["items"])); s.assertTrue(chain_ok(s.audit()))

    # who sees what (C5, P2, P4)
    def test_other_people_cannot_see_or_touch(s):
        i = s.make(s.u("amal"), 1); d = s.plan(i)[1]["id"]
        for who in ("bo", "zoe", "dan", "ivy"): s.assertEqual([s.u(who)("GET", "/api/applications/" + i)[0], s.u(who).raw("GET", f"/api/documents/{d}")[0]], [404, 404], who)
        s.assertEqual([s.u("bo")("PUT", "/api/applications/" + i, {**N, "version": 2})[0], s.do("bo", i, "submit")[0], s.plan(i, "bo")[0], s.a.http("GET", f"/api/documents/{d}")[0]], [404, 404, 404, 401])
        s.assertEqual([s.u("zoe")("POST", "/api/applications", N)[0], s.u("amal")("GET", "/api/queue")[0], s.u("dan")("POST", "/api/holidays", {"date": "2026-12-22"})[0], s.u("amal")("GET", "/api/stats?from=2026-12-01&to=2026-12-02")[0]], [403] * 4)
    def test_pages_of_other_people(s):
        i = s.make(s.u("amal"), 1, "Hidden villa"); b = s.chrome("bo"); b.go("/applications/" + i); time.sleep(.5); s.assertNotIn("Hidden villa", b.text())

    # limits (P1, P2, P4, P5)
    def test_floor_area_and_text_limits(s):
        u = s.u("amal"); c = lambda **k: u("POST", "/api/applications", {**N, **k})[0]
        s.assertEqual([c(floor_area=x) for x in (0, -1, 1_000_001, True, "12", None, [])], [400] * 7); s.assertEqual([c(floor_area=1_000_000), c(floor_area=.5)], [201, 201])
        s.assertEqual(u.raw("POST", "/api/applications", json.dumps(N).replace("120", "1e999").encode(), {"Content-Type": "application/json"})[0], 400)
        s.assertEqual([c(title="x" * 2000), c(title="x" * 2001), c(title="  \n"), c(category="shop"), c(address=5)], [201, 400, 400, 400, 400])
    def test_fee_rounds_half_up(s):
        i = s.new(paid=False, floor_area=.1); s.assertEqual(s.get(i, "amal")["fee"], "150.13"); s.assertEqual([s.do("amal", i, "pay", amount=x)[0] for x in ("150.12", 150.125, None, "abc", "NaN")], [400] * 5)
    def test_file_limits(s):
        i = s.make(s.u("amal"), 1); big = b"%PDF-1.7\n" + b"a" * 4_900_000; s.assertEqual(s.plan(i, data=big)[0], 201)
        s.assertEqual([s.plan(i, data=b"<html>")[0], s.plan(i, data=b"")[0]], [400, 400])
        try: code = s.plan(i, data=b"%PDF-1.7\n" + b"a" * 5_300_000)[0]
        except (OSError, http.client.HTTPException): code = 413
        s.assertIn(code, (400, 413))
    def test_odd_file_name(s):
        i = s.make(s.u("amal"), 1); c, d = s.plan(i, name="a%22b%0D%0AX-Bad:%201%C3%A9.pdf")
        if c != 201: s.assertEqual(c, 400); return
        c, b, h = s.u("amal").raw("GET", f"/api/documents/{d['id']}"); s.assertEqual((c, b, h["X-Bad"]), (200, PDF, None)); s.assertIn("attachment", h["Content-Disposition"])
    def test_register_ignores_case(s):
        r = lambda **k: s.a.http("POST", "/api/register", json.dumps({"email": "New@Example.test", "name": "Né", "password": "0123456789", **k}), {"Content-Type": "application/json"})[0]
        s.assertEqual([r(), r(email="new@example.TEST"), r(email="nope"), r(email="z@z.test", password="123456789"), r(email="z@z.test", name=" ")], [201, 409, 400, 400, 400]); s.a.login("NEW@example.test", "0123456789")
    def test_lock_ignores_case(s):
        f = lambda e, p: s.a.http("POST", "/api/login", json.dumps({"email": e, "password": p}), {"Content-Type": "application/json"})[0]; [f(e, "x") for e in ("amal@example.test", "AMAL@example.test", "Amal@example.test", "amal@Example.test", "amal@example.tesT")]; s.assertEqual(f("amal@example.test", pw("amal")), 429)

    # longer stories (P7 to P15)
    def test_new_year_counts_again(s):
        s.new(); s.day("2027-01-01"); i = s.make(s.u("amal"), 1); s.assertEqual(i, "BP-2027-00001")
    def test_higher_fee_is_only_the_difference(s):
        i = s.new(); s.dec("zoe", i, "request_changes", "wider"); s.dec("sam", i); c, a = s.fix(i, floor_area=600)
        s.assertEqual((c, a["status"], a["fee"], a["paid"], a["required"], a["awaiting"]), (200, "awaiting_payment", "900.00", "300.00", ["zoning", "structural", "fire"], ["zoning", "structural", "fire"])); s.assertEqual(s.do("amal", i, "pay", amount="900.00")[0], 400); c, a = s.do("amal", i, "pay", amount="600.00"); s.assertEqual((c, a["status"], a["paid"]), (200, "in_review", "900.00"))
    def test_smaller_building_keeps_the_fee(s):
        i = s.new(floor_area=600); s.dec("zoe", i, "request_changes", "smaller"); s.dec("sam", i); s.dec("fay", i); c, a = s.fix(i, floor_area=100); s.assertEqual((a["status"], a["fee"], a["paid"], a["required"]), ("in_review", "900.00", "900.00", ["zoning", "structural"]))
    def test_reject_ends_it(s):
        i = s.new(); s.assertEqual(s.dec("zoe", i, "reject", "no")[1]["status"], "rejected"); s.assertEqual([s.dec("sam", i)[0], s.do("amal", i, "submit")[0]], [409, 409]); s.assertEqual([x["id"] for x in s.u("sam").get("/api/queue")["items"]], []); s.assertEqual(s.events(), ["rejected"])
    def test_whole_building_story(s):
        i = s.approved(); s.assertEqual(s.get(i)["expires"], "2027-05-30")
        for kind, d in (("foundation", "2026-12-02"), ("frame", "2026-12-07"), ("final", "2026-12-08")):
            c, v = s.book(i, kind, d); s.assertEqual((c, v.get("status")), (201, "booked"), v); s.assertEqual(s.book(i, kind, d)[0], 409)
            s.assertEqual(s.res(v["id"])[0], 409); s.day(d); s.assertEqual(s.res(v["id"], "fail")[0], 400); s.assertEqual(s.res(v["id"])[0], 200); s.assertEqual(s.res(v["id"])[0], 409)
            s.assertEqual(s.get(i)["expires"], None if kind == "final" else str(date.fromisoformat(d) + timedelta(180)))
        s.assertEqual(s.get(i)["status"], "closed"); s.assertEqual(s.events(), ["approved"] + ["inspection_passed"] * 3)
    def test_new_holiday_cancels_a_visit(s):
        i = s.approved(); v = s.book(i, d="2026-12-07")[1]["id"]; h = lambda d: s.u("ada")("POST", "/api/holidays", {"date": d})[0]
        s.assertEqual([h("2026-12-07"), h("2026-12-07"), h("2026-12-01"), h("x")], [201, 409, 400, 400]); s.assertEqual(s.get(i)["inspections"][0]["status"], "cancelled"); s.assertEqual(s.events()[-1], "inspection_cancelled"); s.assertEqual(s.book(i, d="2026-12-08")[0], 201); s.assertEqual(s.res(v)[0], 409)
    def test_expired_permit_stops_everything(s):
        i = s.approved(); s.day("2027-05-30"); s.assertEqual(s.get(i)["status"], "approved"); s.day("2027-05-31"); s.assertEqual(s.get(i)["status"], "expired"); s.assertEqual(s.book(i, d="2027-06-01")[0], 409); s.assertIn("expired", s.a.http("GET", "/")[1].decode().lower())

    # the whole normal case, using only the screens (P18)
    def test_normal_case_on_screen_with_upload(s):
        f = s.a.dir + "/plan.pdf"; open(f, "wb").write(PDF); i = "BP-2026-00001"
        def upload(b):
            b.until(f"!!({FIELD})('Plan document')"); o = b.cmd("Runtime.evaluate", expression=f"({FIELD})('Plan document')")["result"]["objectId"]; b.cmd("DOM.setFileInputFiles", files=[f], objectId=o); b.click("Upload"); b.sees("plan.pdf")
        b = s.chrome(width=375); b.go("/login"); b.fill("Email", "amal@example.test"); b.fill("Password", pw("amal")); b.click("Sign in"); b.until("location.pathname=='/applications'")
        b.go("/applications/new"); [b.fill(k, v) for k, v in (("Title", "Garden studio"), ("Address", "7 Bay Road"), ("Category", "residential"), ("Floor area", 40))]; b.click("Save draft"); b.until(f"location.pathname=='/applications/{i}'")
        upload(b); b.click("Submit"); b.sees("awaiting payment"); b.click("Pay fee"); b.sees("in review")
        for w, d, c in (("zoe", "request_changes", "Show the drain"), ("sam", "approve", "")):
            o = s.chrome(w); o.go("/queue"); o.sees(i); o.go("/applications/" + i); o.fill("Decision", d); c and o.fill("Comment", c); o.click("Record decision"); time.sleep(.5)
        b.go("/applications/" + i); b.sees("Show the drain"); b.fill("Your answer", "Drain added"); b.click("Send answer"); b.sees("Drain added"); s.assertEqual(s.get(i)["documents"][-1]["revision"], 1)
        upload(b); b.until("[...document.querySelectorAll('button')].some(x=>x.innerText.trim()=='Submit'&&!x.disabled)"); time.sleep(.5); b.click("Submit"); b.sees("in review"); o = s.chrome("zoe"); o.go("/applications/" + i); o.fill("Decision", "approve"); o.click("Record decision"); o.sees("P-000001"); s.assertEqual(s.get(i)["status"], "approved")

    # figures only: many applications and many people
    def test_volume_figures(s):
        n, us = 2000, [s.a.login("amal@example.test") for _ in range(8)]; t = time.time()
        def make(k):
            for x in range(k, n, 8): us[k].ok(*s.CREATE, s.body(x))
        s.assertEqual([r for r in together([lambda k=k: make(k) for k in range(8)]) if r], []); out = {"creates_per_s": round(n / (time.time() - t))}; i = s.approved(title="Needle villa")
        def took(f):
            v = []
            for _ in range(5): t = time.time(); f(); v.append(time.time() - t)
            return round(statistics.median(v) * 1000)
        out.update(list_ms=took(lambda: s.u("amal").get("/api/applications")), one_ms=took(lambda: s.get(i)), audit_ms=took(lambda: s.audit()), public_search_ms=took(lambda: s.a.http("GET", "/?q=needle")), queue_ms=took(lambda: s.u("zoe").get("/api/queue")))
        t = time.time(); b = s.chrome("amal"); b.go("/applications"); b.sees("House 5", 30); out["list_screen_ms"] = round((time.time() - t) * 1000)
        lat = []; readers = [s.a.login("dan@example.test") for _ in range(40)]
        def read(u):
            for _ in range(5): t = time.time(); u.get("/api/applications/" + i); lat.append(time.time() - t)
        s.assertEqual([r for r in together([lambda u=u: read(u) for u in readers]) if r], []); out["p95_ms_40_readers"] = round(sorted(lat)[int(len(lat) * .95)] * 1000); print("FIGURES", json.dumps(out), flush=True)


if __name__ == "__main__": unittest.main(defaultTest="P")
