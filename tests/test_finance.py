"""The financial kit against published values, second calculations and refusals. Run: python3 -m unittest tests.test_finance"""
import math
import os
import random
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "skills", "firm", "assets"))
import finance as f  # noqa: E402

# NIST StRD "Norris": x, y, with certified results
NORRIS = [(0.2, 0.1), (337.4, 338.8), (118.2, 118.1), (884.6, 888.0), (10.1, 9.2), (226.5, 228.1), (666.3, 668.5), (996.3, 998.5), (448.6, 449.1), (777.0, 778.9), (558.2, 559.2), (0.4, 0.3), (0.6, 0.1), (775.5, 778.1),
          (666.9, 668.8), (338.0, 339.3), (447.5, 448.9), (11.6, 10.8), (556.0, 557.7), (228.1, 228.3), (995.8, 998.0), (887.6, 888.8), (120.2, 119.6), (0.3, 0.3), (0.3, 0.6), (556.8, 557.6), (339.1, 339.3), (887.2, 888.0),
          (999.0, 998.5), (779.0, 778.9), (11.1, 10.2), (118.3, 117.6), (229.2, 228.9), (669.1, 668.4), (448.9, 449.2), (0.5, 0.2)]
OPEN = {"revenue": 1000, "cash": 100, "receivables": 120, "inventory": 80, "fixed": 500, "payables": 60, "debt": 300, "equity": 440}
YEAR = {"growth": .1, "gross_margin": .4, "opex": .2, "depreciation": 50, "capex": 70, "receivable_days": 45, "inventory_days": 50, "payable_days": 40, "tax_rate": .25, "interest_rate": .06}


class Finance(unittest.TestCase):
    def near(self, a, b, places=6):
        self.assertAlmostEqual(a, b, places)

    def test_statements(self):
        a = f.three_statements(OPEN, [YEAR])[0]
        self.near(a["net_income"], (1100 * .2 - 50 - 18) * .75)
        self.near(a["cash"], 100 + a["operating_cash"] + a["investing_cash"] + a["financing_cash"])
        rng = random.Random(3)
        for _ in range(200):            # it balances, or it says why not, for any plan
            years = [{**YEAR, "growth": rng.uniform(-.4, .5), "gross_margin": rng.uniform(.1, .6), "capex": rng.uniform(60, 300), "dividends": rng.uniform(0, 80), "repayment": rng.uniform(0, 50), "minimum_cash": 50} for _ in range(5)]
            for y in f.three_statements(OPEN, years):
                self.near(y["cash"] + y["receivables"] + y["inventory"] + y["fixed"], y["payables"] + y["debt"] + y["revolver"] + y["equity"], 4)
                self.assertGreaterEqual(y["cash"], 50 - 1e-6)
                self.assertGreaterEqual(y["revolver"], -1e-9)
        lossy = f.three_statements(OPEN, [{**YEAR, "gross_margin": .1}, YEAR])
        self.assertEqual(lossy[0]["tax"], 0)
        self.assertLess(lossy[1]["tax"], (lossy[1]["ebit"] - lossy[1]["interest"]) * .25)       # last year's loss counts
        with self.assertRaises(ValueError):
            f.three_statements({**OPEN, "cash": 101}, [YEAR])

    def test_ratios(self):
        s = {"revenue": 1000, "cogs": 600, "opex": 200, "depreciation": 50, "interest": 30, "tax": 30, "cash": 100, "receivables": 150, "inventory": 100, "fixed": 650, "payables": 120, "short_debt": 80, "long_debt": 300, "equity": 500}
        r = f.ratios(s, price=9, shares=100)
        self.near(r["net_margin"], .09)
        self.assertIsNone(f.ratios({**s, "equity": -100, "long_debt": 900}, before=s)["return_on_equity"])
        for bad in ({k: v for k, v in s.items() if k != "cogs"}, {**s, "cogs": -600}, {**s, "revenue": math.nan}):
            with self.assertRaises(ValueError):
                f.ratios(bad)
        self.near(r["return_on_equity"], r["net_margin"] * r["asset_turnover"] * r["equity_multiplier"])       # DuPont
        self.near(r["current_ratio"], 1.75)
        self.near(r["debt_to_equity"], .76)
        self.near(r["interest_cover"], 5)
        self.near(r["net_debt_to_ebitda"], 1.4)
        self.near(r["price_to_earnings"], 10)
        self.near(r["ev_to_ebitda"], 5.9)
        self.assertIsNone(f.ratios({**s, "equity": -100, "long_debt": 900})["return_on_equity"])
        with self.assertRaises(ValueError):
            f.ratios({**s, "cash": 0})

    def test_real_companies_are_not_refused(self):
        s = {"year": "2026", "revenue": 1000, "cogs": 600, "opex": 200, "depreciation": 50, "interest": -15, "tax": 30, "cash": 400, "receivables": 100, "equity": 500}
        self.assertIsNone(f.ratios(s)["interest_cover"])
        self.near(f.ratios(s)["net_income"], 135)
        self.near(f.three_statements(OPEN, [{**YEAR, "year": "2026", "growth": 15}], most_growth=20)[0]["revenue"], 16000)
        for bad in (lambda: f.var_backtest(12, 250, .05), lambda: f.option("call", 100, math.nan, 1, .05, .2), lambda: f.dcf([100], .1, exit_multiple=math.nan, last_ebitda=5)):
            with self.assertRaises(ValueError):
                bad()

    def test_value(self):
        self.near(f.irr([-100, 60, 60]), .130662, 5)
        for bad in ([-100, 230, -132], [100, 50], [-100, -5], [-1, 3.9, -5.04, 2.16], [-100, math.nan]):
            with self.assertRaises(ValueError):
                f.irr(bad)
        self.near(f.irr([-100000] + [599.55] * 360), .005, 5)          # a 30-year loan at 6% a year
        for slip in (lambda: f.wacc(60, 40, .1, .05, 25), lambda: f.dcf([100, 110], 8, growth=2), lambda: f.option("call", 100, 100, 1, 5, 20), lambda: f.cost_of_equity(4, 1, 5), lambda: f.three_statements(OPEN, [{**YEAR, "growth": 10}])):
            with self.assertRaises(ValueError):
                slip()
        self.near(f.wacc(600, 400, .1, .05, .2), .076)
        end = f.dcf([100, 110, 121], .1, growth=.02, mid_year=False)
        self.near(end["enterprise_value"], 3 * 100 / 1.1 + 121 * 1.02 / .08 / 1.331)
        self.near(f.dcf([100, 110, 121], .1, growth=.02)["enterprise_value"], end["enterprise_value"] * 1.1 ** .5)
        g = f.dcf([100, 110, 121], .1, growth=.02, last_ebitda=200)      # the multiple it implies gives the same value
        self.near(f.dcf([100, 110, 121], .1, exit_multiple=g["implied_exit_multiple"], last_ebitda=200)["enterprise_value"], g["enterprise_value"])
        with self.assertRaises(ValueError):
            f.dcf([100], .05, growth=.05)
        self.assertEqual(f.table(lambda r, g: round(f.dcf([100], r, growth=g)["enterprise_value"]), [.1], [.02, .1])[0][1], None)

    def test_lbo(self):
        plan = [{"ebitda": 100 + 10 * i, "depreciation": 20, "capex": 20, "working_capital": 2} for i in range(1, 6)]
        loans = [{"name": "senior", "amount": 300, "rate": .07, "repay": 15, "sweep": True}, {"name": "junior", "amount": 150, "rate": .11}]
        r = f.lbo(100, 8, plan, loans, 8, .25, fees=20, minimum_cash=10)
        self.near(r["equity"], 380)
        self.near(sum(r["gain_from"].values()), r["proceeds"] - r["equity"])
        self.near(f.irr([-r["equity"], 0, 0, 0, 0, r["proceeds"]]), r["irr"])
        self.assertEqual(r["years"][-1]["debt"] >= 150, True)
        rich = f.lbo(100, 8, plan, [{"name": "small", "amount": 50, "rate": .07, "sweep": True}], 8, .25, minimum_cash=10)      # all repaid: the rest stays as cash
        self.assertEqual(rich["years"][-1]["debt"], 0)
        self.near(rich["years"][-1]["cash"], 10 + sum(y["cash_before_repayment"] for y in rich["years"]) - 50)
        self.near(rich["proceeds"], 1200 + rich["years"][-1]["cash"])
        self.near(sum(rich["gain_from"].values()), rich["proceeds"] - rich["equity"])
        with self.assertRaises(ValueError):
            f.lbo(100, 8, [{**y, "ebitda": 40} for y in plan], loans, 8, .25)

    def test_regression_against_nist(self):
        r = f.regression([y for _, y in NORRIS], [[x for x, _ in NORRIS]])
        for got, want in zip(r["coefficients"] + r["standard_errors"] + [r["r2"], r["residual_sd"]], (-0.262323073774029, 1.00211681802045, 0.232818234301152, 0.000429796848199937, 0.999993745883712, 0.884796396144373)):
            self.assertAlmostEqual(got / want, 1, 9)
        self.assertAlmostEqual(r["f"] / 5436385.54079785, 1, 8)
        with self.assertRaises(ValueError):
            f.regression([1, 2, 3, 5, 8], [[1, 2, 3, 4, 5], [2, 4, 6, 8, 10]])

    def test_distributions(self):
        self.near(f.t_cdf(2.228139, 10), .975)                              # printed t tables
        self.near(f.f_tail(4.964603, 1, 10), .05)
        D = f.Dist
        for d in (D.normal(5, 2), D.lognormal(5, 2), D.student(5, 2, 5), D.uniform(1, 4), D.triangular(1, 2, 5), D.triangular(1, 1, 5), D.triangular(1, 5, 5), D.pert(1, 2, 5), D.pert(0, 0, 1)):
            for p in (.001, .2, .5, .9, .999):
                self.near(d.cdf(d.quantile(p)), p)
        grid = [(i + .5) / 4000 for i in range(4000)]
        for d, m, s in ((D.lognormal(5, 2), 5, 2), (D.student(5, 2, 8), 5, 2), (D.pert(1, 2, 5), 14 / 6, None), (D.triangular(1, 2, 5), 8 / 3, None)):
            v = [d.quantile(p) for p in grid]
            self.assertAlmostEqual(sum(v) / len(v), m, 2)
            if s:
                self.assertAlmostEqual(math.sqrt(sum((x - m) ** 2 for x in v) / len(v)), s, 1)

    def test_simulation(self):
        D, both = f.Dist, [[1, .6], [.6, 1]]
        r = f.simulate(lambda v: v["a"] + v["b"], {"a": D.normal(10, 3), "b": D.normal(5, 4)}, both, 20000)
        self.assertLess(abs(r["mean"] - 15), 4 * r["standard_error"])
        self.assertAlmostEqual(r["sd"], math.sqrt(9 + 16 + 2 * .6 * 12), delta=.12)
        self.assertEqual(r["mean"], f.simulate(lambda v: v["a"] + v["b"], {"a": D.normal(10, 3), "b": D.normal(5, 4)}, both, 20000)["mean"])
        with self.assertRaises(ValueError):
            f.simulate(lambda v: v["a"], {"a": D.normal(0, 1)}, both, 10)
        with self.assertRaises(ValueError):
            f.cholesky([[1, .9, -.9], [.9, 1, .9], [-.9, .9, 1]])

    def test_risk(self):
        n = f.value_at_risk([.01, -.01] * 100, .99, "normal")
        self.near(n["var"], 2.326348 * f.stdev([.01, -.01] * 100), 7)
        h = f.value_at_risk([-i / 1000 for i in range(1, 101)], .95)
        self.near(h["var"], .096)
        self.near(h["expected_shortfall"], .098)
        for bad in (([.01, .02], .99), ([.01, -.01] * 100, .05), ([.01, math.nan] * 100, .95)):
            with self.assertRaises(ValueError):
                f.value_at_risk(*bad)
        self.near(f.volatility([.02] * 30), .02)
        weights = [.94 ** i for i in range(20)]
        self.near(f.volatility([.10] + [.01] * 19), math.sqrt((sum(weights[:-1]) * .0001 + weights[-1] * .01) / sum(weights)))
        with self.assertRaises(ValueError):
            f.performance([.1, -1.5])
        self.assertGreater(f.var_backtest(3, 250)["p_value"], .05)
        self.assertLess(f.var_backtest(10, 250)["p_value"], .05)
        self.near(f.var_backtest(0, 250)["statistic"], -2 * 250 * math.log(.99))
        c, p = (f.option(k, 42, 40, .5, .1, .2)["value"] for k in ("call", "put"))
        self.near(c, 4.76, 2)                                               # Hull's textbook example
        self.near(p, .81, 2)
        self.near(c - p, 42 - 40 * math.exp(-.05))
        self.near(f.performance([.1, -.5, .2])["largest_fall"], .5)

    def test_forecast(self):
        wave = [10, 14, 8, 12]
        season = [100 + 2 * i + wave[i % 4] for i in range(48)]
        r = f.forecast(season, 4, 4)
        for got, want in zip(r["forecast"], [100 + 2 * i + wave[i % 4] for i in range(48, 52)]):
            self.assertAlmostEqual(got, want, delta=.5)
        self.assertLess(r["skill"], .2)
        rng, skills, inside = random.Random(5), [], 0                       # nobody beats the last value of a random walk
        for _ in range(120):
            walk = [100.0]
            for _ in range(41):
                walk.append(walk[-1] + rng.gauss(0, 1))
            r = f.forecast(walk[:-1], 1)
            skills.append(r["skill"])
            inside += r["low_80"][0] <= walk[-1] <= r["high_80"][0]
        self.assertGreater(sum(skills) / len(skills), .97)
        self.assertTrue(.70 <= inside / 120 <= .90, inside / 120)           # an 80% range holds about 80%
        with self.assertRaises(ValueError):
            f.forecast([1, 2, 3, 4], 2)


if __name__ == "__main__":
    unittest.main()
