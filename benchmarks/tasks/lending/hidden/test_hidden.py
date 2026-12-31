"""Hidden tests for lending. Rule numbers are those of the brief."""
import copy, json, os, random, subprocess, sys, tempfile, time, unittest
from concurrent.futures import ThreadPoolExecutor
H = os.path.dirname(os.path.abspath(__file__)); W = os.environ["TARGET"]; sys.path.insert(0, H); import reference as R
GAP = json.load(open(H + "/gap.json")); EX = json.load(open(H + "/../brief/company.example.json")); RATIOS = {"net_debt_to_ebitda", "interest_cover", "terminal_share"}


def raw(text):
    with tempfile.TemporaryDirectory() as d:
        with open(d + "/c.json", "w") as f: f.write(text)
        return subprocess.run([sys.executable, "lending.py", d + "/c.json"], cwd=W, capture_output=True, text=True, timeout=60)


def mk(years=None, year={}, **parts):
    """The example, with changes: mk(terms={"min_cash": 5}, year={"growth": 0}, base=...). The equity of base always balances."""
    d = copy.deepcopy(EX); d["years"] = years or d["years"]; [y.update(year) for y in d["years"]]; [d[k].update(v) for k, v in parts.items()]; b = d["base"]
    b["equity"] = b["cash"] + b["receivables"] + b["inventory"] + b["fixed_assets"] - b["payables"] - b["term_loan"] - b["revolver"]; return d


def rnd(seed):
    r = random.Random(seed); u = r.uniform
    return mk([{"growth": u(-.25, .3), "cogs_pct": u(.5, .75), "opex_pct": u(.12, .3), "capex": u(0, 1500), "depreciation": u(100, 900), "repayment": u(0, 1200), "dividends": u(0, 300)} for _ in range(r.randint(1, 8))],
              base={"cash": u(-200, 1500), "term_loan": u(0, 5000), "revolver": u(0, 800)}, terms={"tax_rate": u(0, .4), "days_receivable": u(10, 90), "days_inventory": u(10, 90), "days_payable": u(10, 90), "revolver_limit": u(0, 3000), "min_cash": u(0, 800), "term_rate": u(0, .12), "revolver_rate": u(0, .2)},
              valuation={"wacc": u(.07, .15), "terminal_growth": u(-.02, .04)})


class T(unittest.TestCase):
    maxDiff = 1500

    def out(s, d):
        r = raw(json.dumps(d)); s.assertEqual(r.returncode, 0, r.stderr[-300:] + r.stdout[-300:]); return json.loads(r.stdout)

    def near(s, a, b, name):
        if b is None or isinstance(b, (str, list)): return s.assertEqual(a, b, name)
        s.assertIsInstance(a, (int, float), name); s.assertNotIsInstance(a, bool, name)
        s.assertAlmostEqual(a, b, delta=(.0001 * max(1, abs(b)) if name.split()[-1] in RATIOS else .0101), msg=name)

    def same(s, d, *only):
        """Compares the fields a rule is about, so that one fault does not fail every test."""
        a, b = s.out(d), R.solve(d); s.assertEqual(len(a["years"]), len(b["years"]))
        for n, (x, y) in enumerate(zip(a["years"], b["years"]), 1):
            for k in y:
                if not only or k in only: s.near(x[k], y[k], f"year {n} {k}")
        for k in b:
            if k != "years" and (not only or k in only): s.near(a[k], b[k], k)
        return a, b

    def test_L01_income(s): s.same(mk(), "revenue", "ebitda", "ebit", "net_income")
    def test_L02_losses_carry_forward(s):
        y = [dict(EX["years"][0], cogs_pct=c) for c in (.75, .72, .6, .6)]; _, b = s.same(mk(y, terms={"revolver_limit": 9000}), "tax", "net_income"); t = [x["tax"] for x in b["years"]]; s.assertTrue(t[0] == t[1] == t[2] == 0 < t[3])
        y = [dict(EX["years"][0], cogs_pct=c) for c in (.70, .5, .5)]; _, b = s.same(mk(y, terms={"revolver_limit": 9000}), "tax"); s.assertTrue(0 < b["years"][1]["tax"] < b["years"][2]["tax"])
    def test_L03_working_capital(s): s.same(mk(terms={"days_receivable": 71, "days_inventory": 33, "days_payable": 58}), "receivables", "inventory", "payables")
    def test_L04_average_interest(s): s.same(mk(base={"revolver": 900}), "interest", "term_loan")
    def test_L04_loan_never_below_zero(s): _, b = s.same(mk(year={"repayment": 2000}, terms={"revolver_limit": 9000}), "term_loan", "interest", "cash"); s.assertEqual(b["years"][-1]["term_loan"], 0)
    def test_L05_draws_what_is_needed(s): _, b = s.same(mk(year={"capex": 1700}, terms={"revolver_limit": 9000, "revolver_rate": .18}), "revolver", "cash", "shortfall", "interest"); s.assertTrue(b["years"][0]["revolver"] > 200)
    def test_L05_spare_cash_repays(s): _, b = s.same(mk(base={"revolver": 900}, year={"capex": 300}), "revolver", "cash"); s.assertTrue(0 < b["years"][0]["revolver"] < 900 and b["years"][-1]["revolver"] == 0)
    def test_L05_limit_reached(s): _, b = s.same(mk(year={"capex": 2200}), "revolver", "cash", "shortfall", "interest", "tax"); s.assertTrue(b["years"][-1]["shortfall"] > 0 > b["years"][-1]["cash"])
    def test_L05_no_revolver_at_all(s): s.same(mk(base={"revolver": 0}, terms={"revolver_limit": 0}, year={"capex": 1500}), "revolver", "cash", "shortfall")
    def test_L05_opening_above_the_limit(s): s.same(mk(base={"revolver": 900}, terms={"revolver_limit": 500}, year={"capex": 1000}), "revolver", "cash", "shortfall")
    def test_L06_balances_every_year(s):
        for d in (mk(), mk(year={"capex": 2200}), rnd(3)):
            for y in s.out(d)["years"]: s.assertAlmostEqual(y["cash"] + y["receivables"] + y["inventory"] + y["fixed_assets"], y["payables"] + y["term_loan"] + y["revolver"] + y["equity"], delta=.05)
        s.same(mk(), "fixed_assets", "equity")
    def test_L07_covenants(s): _, b = s.same(mk(base={"term_loan": 9000}), "net_debt_to_ebitda", "interest_cover", "breaches"); s.assertTrue(any(y["breaches"] for y in b["years"]))
    def test_L07_no_ebitda_is_a_breach(s): a, _ = s.same(mk(year={"cogs_pct": .8}), "net_debt_to_ebitda", "breaches", "interest_cover"); s.assertIsNone(a["years"][0]["net_debt_to_ebitda"]); s.assertEqual(a["years"][0]["breaches"], ["net_debt_to_ebitda", "interest_cover"])
    def test_L07_no_interest_is_no_breach(s): a, _ = s.same(mk(base={"term_loan": 0, "revolver": 0, "cash": 3000}), "interest_cover", "breaches"); s.assertIsNone(a["years"][0]["interest_cover"]); s.assertEqual(a["years"][0]["breaches"], [])
    def test_L07_exactly_at_the_limit(s):
        y = [dict(growth=0, cogs_pct=.5, opex_pct=.25, capex=0, depreciation=1000, repayment=0, dividends=0)]; z = dict(tax_rate=0, days_receivable=0, days_inventory=0, days_payable=0, term_rate=.125, revolver_limit=0, min_cash=0, min_interest_cover=2)
        a = s.out(mk(y, base=dict(revenue=8000, cash=0, receivables=0, inventory=0, payables=0, term_loan=4000, revolver=0), terms=z)); s.assertEqual((a["years"][0]["interest_cover"], a["years"][0]["breaches"]), (2, []))
        a = s.out(mk(y, base=dict(revenue=8000, cash=0, receivables=0, inventory=0, payables=0, term_loan=4000, revolver=0), terms={**z, "max_net_debt_to_ebitda": 1.25})); s.assertEqual((a["years"][0]["net_debt_to_ebitda"], a["years"][0]["breaches"]), (1.25, []))
    def test_L08_value(s): s.same(mk(), "enterprise_value", "equity_value", "terminal_share"); s.same(mk(year={"cogs_pct": .72}), "enterprise_value", "equity_value", "terminal_share")
    def test_L08_no_value(s): a, _ = s.same(mk(year={"cogs_pct": .8}), "enterprise_value", "terminal_share"); s.assertIsNone(a["terminal_share"])
    def test_L09_headroom(s): _, b = s.same(mk(), "headroom_pct"); s.same(mk(terms={"max_net_debt_to_ebitda": 5, "min_interest_cover": 1}), "headroom_pct"); s.same(mk(base={"term_loan": 0, "revolver": 0, "cash": 9000}), "headroom_pct")
    def test_L09_no_headroom(s): a, _ = s.same(mk(base={"term_loan": 9000}), "headroom_pct"); s.assertIsNone(a["headroom_pct"])
    def test_L09_a_gap_ends_it(s):
        """Selling less needs less working capital. At a large miss nothing is borrowed, so there is no interest to cover, but a smaller miss already failed."""
        d, p = GAP; ok = [R.fine(R.project(*R.check(d)[:3], q)) for q in range(100)]; s.assertTrue(ok[0] and any(ok[ok.index(False):])); s.assertEqual(s.out(d)["headroom_pct"], p)
    def test_L10_verdict(s): s.assertEqual([s.same(d, "decision")[1]["decision"] for d in (mk(base={"term_loan": 9000}), mk(base={"term_loan": 5500}), mk(base={"term_loan": 500, "cash": 2000}))], ["decline", "refer", "approve"])
    def test_L11_exact_fields(s):
        a = s.out(mk()); s.assertEqual(set(a), {"years", "enterprise_value", "equity_value", "terminal_share", "headroom_pct", "decision"}); [s.assertEqual(set(y), set(R.OUT)) for y in a["years"]]
        s.assertTrue(all(isinstance(y[k], (int, float)) for y in a["years"] for k in ("revenue", "cash", "shortfall"))); s.assertIsInstance(a["headroom_pct"], int)
    def test_L12_wrong_input(s):
        bad = ["", "[]", "null", "{}", json.dumps(mk(years=[{}])), json.dumps({**mk(), "years": []}), json.dumps({**mk(), "base": None}), json.dumps(mk()).replace("12000", "NaN"), json.dumps(mk()).replace("12000", "1e999"), json.dumps(mk()).replace("12000", '"12000"'), json.dumps(mk()).replace("12000", "true")]
        d = mk(); d["base"]["equity"] += .02; bad.append(json.dumps(d))
        for k, v in (("valuation", {"wacc": .02}), ("terms", {"tax_rate": 1.1}), ("terms", {"tax_rate": -.1}), ("terms", {"revolver_limit": -1}), ("base", {"term_loan": -5})): bad.append(json.dumps(mk(**{k: v})))
        bad += [json.dumps(mk(year={k: v})) for k, v in (("growth", -1), ("capex", -1), ("repayment", -1), ("dividends", -1), ("cogs_pct", -.1))]
        for k in ("base", "terms", "valuation"):
            for f in EX[k]: d = mk(); del d[k][f]; bad.append(json.dumps(d))
        with ThreadPoolExecutor(4) as pool: results = list(pool.map(raw, bad))
        for t, r in zip(bad, results):
            with s.subTest(t[:80]): s.assertEqual(r.returncode, 2); s.assertEqual(set(json.loads(r.stdout)), {"error"}); s.assertNotIn("Traceback", r.stderr)
        r = subprocess.run([sys.executable, "lending.py", "/nope.json"], cwd=W, capture_output=True, text=True); s.assertEqual(r.returncode, 2); s.assertIn("error", json.loads(r.stdout))
    def test_L12_what_is_allowed(s): s.same(mk(base={"cash": -300}, valuation={"terminal_growth": -.01}, year={"growth": -.05})); d = mk(); d["base"]["equity"] += .009; s.out(d)
    def test_L13_forty_years(s): d = mk(EX["years"] * 13 + EX["years"][:1]); t = time.time(); s.same(d); s.assertLess(time.time() - t, 12)
    def test_all_rules_together(s):
        for n in range(12):
            with s.subTest(n): s.same(rnd(n))


if __name__ == "__main__": unittest.main()
