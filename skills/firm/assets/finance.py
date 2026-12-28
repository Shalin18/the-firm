"""Tested financial calculations in plain Python 3.9+, nothing to install. Copy this file into the project and import it.

Money goes in as positive numbers; rates as decimals (0.08 is 8%). Every list runs from the first year to the last.
A function raises ValueError when it can tell that the input is wrong, such as 8 instead of 0.08, a missing cost line or a value
that is not a number. It cannot tell a wrong assumption from a right one: that check is yours.
"""
import math
import random
from statistics import NormalDist, fmean, stdev

Z = NormalDist()


def need(ok, message):
    if not ok:
        raise ValueError(message)


LINES = ("revenue", "cogs", "opex", "depreciation", "interest", "tax", "cash", "receivables", "inventory", "other_current", "fixed", "other_assets", "payables", "short_debt", "other_short", "long_debt", "other_long", "equity")


def finite(values, name="The data"):
    need(len(values) > 0 and all(isinstance(v, (int, float)) and math.isfinite(v) for v in values), f"{name} must be numbers without gaps")


def share(value, name, low=0.0, high=1.0):
    """Catches a percentage typed as 8 instead of 0.08."""
    need(isinstance(value, (int, float)) and low <= value <= high, f"{name} is {value}, but must lie between {low:g} and {high:g}. Write 8% as 0.08")


def per(a, b):
    """a / b, or None where the ratio has no meaning."""
    return a / b if b else None


# ---------------------------------------------------------------- statements and ratios

def ratios(s, before=None, price=None, shares=None):
    """Ratios of one year. `s` needs revenue, cogs, opex, depreciation, interest, tax, cash, receivables, inventory, other_current,
    fixed, other_assets, payables, short_debt, other_short, long_debt, other_long, equity. The first six must be there; other missing ones
    count as 0. Costs are positive numbers. With last year's figures in `before`, returns and turnover use averages.
    A ratio is None where it has no meaning. interest_cover uses EBIT; net interest income is a negative interest."""
    missing = [k for k in ("revenue", "cogs", "opex", "depreciation", "interest", "tax") if k not in s]
    need(not missing, f"Missing: {', '.join(missing)}. Give 0 only if it really is 0")
    for y in (s, before or {}):
        finite([y[k] for k in LINES if k in y] or [0], "The figures")
        wrong = [k for k in LINES if y.get(k, 0) < 0 and k not in ("equity", "tax", "interest")]
        need(not wrong, f"Negative: {', '.join(wrong)}. Give costs and debts as positive numbers")
    g = lambda k, y=s: y.get(k, 0)
    current = lambda y: g("cash", y) + g("receivables", y) + g("inventory", y) + g("other_current", y)
    assets = lambda y: current(y) + g("fixed", y) + g("other_assets", y)
    debt = lambda y: g("short_debt", y) + g("long_debt", y)
    mean = lambda f: (f(s) + f(before)) / 2 if before else f(s)
    owed = lambda y: g("payables", y) + g("other_short", y) + debt(y) + g("other_long", y)
    for y in (s, before) if before else (s,):
        need(abs(assets(y) - owed(y) - g("equity", y)) < 1e-6 * max(1, assets(y)), "The balance sheet does not balance")
    short = g("payables") + g("short_debt") + g("other_short")
    gross = g("revenue") - g("cogs")
    ebitda = gross - g("opex")
    ebit = ebitda - g("depreciation")
    net = ebit - g("interest") - g("tax")
    before_tax = ebit - g("interest")
    rate = g("tax") / before_tax if before_tax > 0 else 0
    def base(f):
        """The average, or 0 if it was not positive in both years: a return on that means nothing."""
        return mean(f) if f(s) > 0 and (not before or f(before) > 0) else 0
    equity, capital = base(lambda y: g("equity", y)), base(lambda y: g("equity", y) + debt(y) - g("cash", y))
    out = {
        "gross_margin": per(gross, g("revenue")), "ebitda_margin": per(ebitda, g("revenue")), "ebit_margin": per(ebit, g("revenue")), "net_margin": per(net, g("revenue")),
        "return_on_assets": per(net, mean(assets)), "return_on_equity": per(net, equity) if equity > 0 else None, "return_on_invested_capital": per(ebit * (1 - rate), capital) if capital > 0 else None,
        "asset_turnover": per(g("revenue"), mean(assets)), "equity_multiplier": per(mean(assets), equity) if equity > 0 else None,
        "current_ratio": per(current(s), short), "quick_ratio": per(g("cash") + g("receivables"), short), "cash_ratio": per(g("cash"), short),
        "debt_to_equity": per(debt(s), g("equity")) if g("equity") > 0 else None, "debt_to_assets": per(debt(s), assets(s)), "equity_ratio": per(g("equity"), assets(s)),
        "net_debt": debt(s) - g("cash"), "net_debt_to_ebitda": per(debt(s) - g("cash"), ebitda) if ebitda > 0 else None, "interest_cover": per(ebit, g("interest")) if g("interest") > 0 else None,
        "receivable_days": per(mean(lambda y: g("receivables", y)) * 365, g("revenue")), "inventory_days": per(mean(lambda y: g("inventory", y)) * 365, g("cogs")), "payable_days": per(mean(lambda y: g("payables", y)) * 365, g("cogs")),
        "ebitda": ebitda, "ebit": ebit, "net_income": net}
    if price is not None and shares:
        value = price * shares
        out.update(earnings_per_share=net / shares, price_to_earnings=per(value, net) if net > 0 else None, price_to_book=per(value, g("equity")) if g("equity") > 0 else None,
                   enterprise_value=value + out["net_debt"], ev_to_ebitda=per(value + out["net_debt"], ebitda) if ebitda > 0 else None)
    return out


def three_statements(opening, years, most_growth=5.0):
    """Income statement, balance sheet and cash flow, linked, one dict per year.

    opening: revenue, cash, receivables, inventory, fixed, payables, debt, revolver, equity, tax_losses (missing ones are 0).
    years: growth, gross_margin, opex (share of revenue), depreciation, capex, receivable_days, inventory_days, payable_days, tax_rate,
           interest_rate; optional repayment, new_debt, dividends, new_equity, minimum_cash, revolver_rate.
    Interest is charged on opening debt, so nothing is circular. The revolver fills a shortage of cash and is repaid first.
    Growth above 500% a year is refused as a likely slip; raise most_growth for a young company that really grows faster.
    free_cash_flow is before financing and taxes EBIT in full: the benefit of interest and of old tax losses is not in it."""
    finite([v for k, v in opening.items() if k not in ("year", "name")], "The opening figures")
    p = {k: opening.get(k, 0) for k in ("revenue", "cash", "receivables", "inventory", "fixed", "payables", "debt", "revolver", "equity", "tax_losses")}
    need(abs(p["cash"] + p["receivables"] + p["inventory"] + p["fixed"] - p["payables"] - p["debt"] - p["revolver"] - p["equity"]) < 1e-6 * max(1, p["revenue"]), "The opening balance sheet does not balance")
    out = []
    for n, y in enumerate(years, 1):
        g = lambda k: y.get(k, 0)
        finite([v for k, v in y.items() if k not in ("year", "name")], f"Year {n}")
        need(y["growth"] <= most_growth, f"Year {n}: growth is {y['growth']:.0%}. Write 8% as 0.08, or raise most_growth if it is real")
        for key, low, high in (("growth", -1, math.inf), ("gross_margin", -5, 1), ("opex", 0, 5), ("tax_rate", 0, 1), ("interest_rate", 0, 1), ("revolver_rate", 0, 1)):
            if key in y:
                share(y[key], f"Year {n}: {key}", low, high)
        need(all(g(k) >= 0 for k in ("depreciation", "capex", "repayment", "new_debt", "dividends", "new_equity", "minimum_cash")), f"Year {n}: give amounts as positive numbers")
        revenue = p["revenue"] * (1 + y["growth"])
        cogs, opex = revenue * (1 - y["gross_margin"]), revenue * y["opex"]
        ebitda = revenue - cogs - opex
        need(y["depreciation"] <= p["fixed"] + y["capex"] + 1e-9, f"Year {n}: depreciation is more than the fixed assets")
        need(g("repayment") <= p["debt"] + g("new_debt") + 1e-9, f"Year {n}: more debt is repaid than there is")
        ebit = ebitda - y["depreciation"]
        interest = p["debt"] * y["interest_rate"] + p["revolver"] * y.get("revolver_rate", y["interest_rate"])
        profit = ebit - interest
        used = min(max(profit, 0), p["tax_losses"])
        tax, losses = (max(profit, 0) - used) * y["tax_rate"], p["tax_losses"] - used + max(-profit, 0)
        net = profit - tax
        now = {"receivables": revenue * y["receivable_days"] / 365, "inventory": cogs * y["inventory_days"] / 365, "payables": cogs * y["payable_days"] / 365}
        change = (now["receivables"] - p["receivables"]) + (now["inventory"] - p["inventory"]) - (now["payables"] - p["payables"])
        operating, investing = net + y["depreciation"] - change, -y["capex"]
        financing = g("new_debt") - g("repayment") + g("new_equity") - g("dividends")
        cash = p["cash"] + operating + investing + financing
        draw = max(g("minimum_cash") - cash, -p["revolver"])
        cash, financing = cash + draw, financing + draw
        new = {**now, "revenue": revenue, "cash": cash, "fixed": p["fixed"] + y["capex"] - y["depreciation"], "debt": p["debt"] + g("new_debt") - g("repayment"),
               "revolver": p["revolver"] + draw, "equity": p["equity"] + net + g("new_equity") - g("dividends"), "tax_losses": losses}
        gap = new["cash"] + new["receivables"] + new["inventory"] + new["fixed"] - new["payables"] - new["debt"] - new["revolver"] - new["equity"]
        need(abs(gap) < 1e-6 * max(1, revenue), f"Year {n}: the balance sheet is off by {gap}")
        out.append({**new, "cogs": cogs, "opex": opex, "ebitda": ebitda, "depreciation": y["depreciation"], "ebit": ebit, "interest": interest, "tax": tax, "net_income": net,
                    "working_capital_change": change, "operating_cash": operating, "investing_cash": investing, "financing_cash": financing, "revolver_draw": draw,
                    "free_cash_flow": ebit - max(ebit, 0) * y["tax_rate"] + y["depreciation"] - y["capex"] - change})
        p = new
    return out


# ---------------------------------------------------------------- value

def npv(rate, flows):
    """The first flow is today."""
    need(rate > -1, "The rate must be above -100%")
    return sum(f / (1 + rate) ** t for t, f in enumerate(flows))


def irr(flows):
    """Internal rate of return per period. Refuses flows with no answer or with several."""
    finite(flows, "The flows")
    n = max(1, len(flows) - 1)
    low, high = max(-.99, 10 ** (-250 / n) - 1), min(10.0, 10 ** (250 / n) - 1)     # what a long series can hold
    need(min(flows) < 0 < max(flows), "The flows need at least one payment and one receipt")
    grid = [low + (high - low) * (i / 2000) ** 2 for i in range(2001)]
    values = [npv(r, flows) for r in grid]
    spans = [(a, b) for a, b, u, w in zip(grid, grid[1:], values, values[1:]) if u == 0 or u * w < 0]
    touch = 0
    for i in range(1, len(grid) - 1):                                   # the value may touch zero without crossing it, or cross twice between two points
        u, v, w = values[i - 1:i + 2]
        if u * v > 0 and v * w > 0 and abs(v) <= min(abs(u), abs(w)):
            a, b, sign = grid[i - 1], grid[i + 1], math.copysign(1, v)
            for _ in range(80):
                c, d = a + (b - a) / 3, b - (b - a) / 3
                a, b = (a, d) if sign * npv(c, flows) < sign * npv(d, flows) else (c, b)
            touch += sign * npv((a + b) / 2, flows) < 1e-9 * sum(map(abs, flows))
    need(spans or touch, "No rate between -99% and 1000% fits these flows")
    need(len(spans) == 1 and not touch, "Several rates fit these flows, because they change sign more than once. One may lie far below zero. Use net present value instead")
    a, b = spans[0]
    if npv(a, flows) == 0:
        return a
    rising = npv(a, flows) < 0
    for _ in range(100):
        m = (a + b) / 2
        if (npv(m, flows) < 0) == rising:
            a = m
        else:
            b = m
    return (a + b) / 2


def cost_of_equity(risk_free, beta, premium, extra=0.0):
    share(risk_free, "The risk-free rate", -.1, .5), share(premium, "The market premium", 0, .5), share(extra, "The extra premium", -.5, .5)
    return risk_free + beta * premium + extra


def wacc(equity, debt, cost_equity, cost_debt, tax_rate):
    """Use market values, not book values."""
    need(equity > 0 and debt >= 0, "Equity must be positive and debt not negative")
    share(cost_equity, "The cost of equity"), share(cost_debt, "The cost of debt"), share(tax_rate, "The tax rate")
    return (equity * cost_equity + debt * cost_debt * (1 - tax_rate)) / (equity + debt)


def dcf(flows, rate, growth=None, exit_multiple=None, last_ebitda=None, net_debt=0.0, shares=None, mid_year=True):
    """Value of a business from its free cash flows to the firm. Give either a growth rate for ever or an exit multiple."""
    need((growth is None) != (exit_multiple is None), "Give a growth rate or an exit multiple, not both")
    finite(flows, "The flows")
    share(rate, "The discount rate", .0001)
    shift = 0.5 if mid_year else 0.0
    present = sum(f / (1 + rate) ** (t - shift) for t, f in enumerate(flows, 1))
    n = len(flows)
    if growth is not None:
        share(growth, "Growth for ever", -.5, .5)
        need(growth < rate, "Growth for ever must be below the discount rate")
        need(flows[-1] > 0, "The last cash flow must be positive to grow for ever")
        end = flows[-1] * (1 + growth) / (rate - growth)
        tail = end / (1 + rate) ** (n - shift)
    else:
        finite([exit_multiple, last_ebitda or 0], "The multiple and EBITDA")
        need(exit_multiple > 0 and last_ebitda and last_ebitda > 0, "Give a positive exit multiple and a positive last EBITDA")
        end = last_ebitda * exit_multiple
        tail = end / (1 + rate) ** n
    firm = present + tail
    return {"enterprise_value": firm, "equity_value": firm - net_debt, "per_share": (firm - net_debt) / shares if shares else None, "present_value_of_flows": present, "terminal_value": end,
            "terminal_share": tail / firm, "implied_exit_multiple": end * ((1 + rate) ** shift if growth is not None else 1) / last_ebitda if last_ebitda else None}


def table(make, rows, columns):
    """Sensitivity table: make(row, column) for each pair, None where it is refused."""
    def cell(r, c):
        try:
            return make(r, c)
        except ValueError:
            return None
    return [[cell(r, c) for c in columns] for r in rows]


def lbo(entry_ebitda, entry_multiple, years, tranches, exit_multiple, tax_rate, fees=0.0, minimum_cash=0.0):
    """Leveraged buyout. years: [{ebitda, depreciation, capex, working_capital}] where working_capital is the increase.
    tranches, senior first: [{name, amount, rate, repay (amount a year), sweep (True to repay from spare cash)}].
    Interest is charged on opening debt. ebitda_cover is EBITDA over interest. Raises if the plan cannot pay what is due."""
    share(tax_rate, "The tax rate")
    need(entry_ebitda > 0 and min(entry_multiple, exit_multiple) > 0 and years, "Give a positive EBITDA, positive multiples and at least one year")
    for t in tranches:
        share(t["rate"], f"The rate of {t.get('name', 'the loan')}")
        need(t["amount"] >= 0, "A loan cannot be negative")
    for y in years:
        finite(list(y.values()), "The plan")
    price = entry_ebitda * entry_multiple
    debt = [t["amount"] for t in tranches]
    equity = price + fees + minimum_cash - sum(debt)
    need(equity > 0, "The debt is more than the price: no equity is left")
    cash, path, start_debt = minimum_cash, [], sum(debt)
    for n, y in enumerate(years, 1):
        interest = sum(d * t["rate"] for d, t in zip(debt, tranches))
        tax = max(0.0, y["ebitda"] - y["depreciation"] - interest) * tax_rate
        free = y["ebitda"] - tax - y["capex"] - y["working_capital"] - interest
        due = [min(d, t.get("repay", 0)) for d, t in zip(debt, tranches)]
        spare = cash + free - sum(due) - minimum_cash
        need(spare > -1e-9, f"Year {n}: {-spare:,.1f} is missing to pay interest and repayments")
        debt = [d - x for d, x in zip(debt, due)]
        for i, t in enumerate(tranches):
            pay = min(debt[i], spare) if t.get("sweep") else 0
            debt[i], spare = debt[i] - pay, spare - pay
        cash = minimum_cash + spare
        path.append({"year": n, "interest": interest, "tax": tax, "cash_before_repayment": free, "debt": sum(debt), "cash": cash, "leverage": per(sum(debt), y["ebitda"]), "ebitda_cover": per(y["ebitda"], interest)})
    last = years[-1]["ebitda"]
    proceeds = last * exit_multiple - sum(debt) + cash
    need(proceeds > 0, "Nothing is left for the owners at the exit")
    net0, net1 = start_debt - minimum_cash, sum(debt) - cash
    return {"price": price, "equity": equity, "proceeds": proceeds, "multiple_of_money": proceeds / equity, "irr": (proceeds / equity) ** (1 / len(years)) - 1, "years": path,
            "gain_from": {"ebitda": (last - entry_ebitda) * entry_multiple, "multiple": (exit_multiple - entry_multiple) * last, "debt": net0 - net1, "fees": -fees}}


# ---------------------------------------------------------------- distributions and regression

def _beta_part(a, b, x):
    """Regularised incomplete beta function, by continued fraction."""
    if x <= 0 or x >= 1:
        return float(x >= 1)
    if x > (a + 1) / (a + b + 2):
        return 1 - _beta_part(b, a, 1 - x)
    front = math.exp(math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log1p(-x)) / a
    tiny, c, d = 1e-300, 1.0, 1 / ((1 - (a + b) * x / (a + 1)) or 1e-300)
    f = d
    for m in range(1, 400):
        for k in (m * (b - m) * x / ((a + 2 * m - 1) * (a + 2 * m)), -(a + m) * (a + b + m) * x / ((a + 2 * m) * (a + 2 * m + 1))):
            d = 1 / ((1 + k * d) or tiny)
            c = (1 + k / c) or tiny
            f *= c * d
        if abs(c * d - 1) < 1e-15:
            break
    return front * f


def t_cdf(x, freedom):
    p = _beta_part(freedom / 2, .5, freedom / (freedom + x * x)) / 2
    return 1 - p if x > 0 else p


def f_tail(x, a, b):
    return 1.0 if x <= 0 else _beta_part(b / 2, a / 2, b / (b + a * x))


def invert(cdf, p, low, high):
    """The point where a cumulative distribution reaches p."""
    need(0 < p < 1, "The probability must lie between 0 and 1")
    for _ in range(200):
        m = (low + high) / 2
        low, high = (m, high) if cdf(m) < p else (low, m)
    return (low + high) / 2


class Dist:
    """A probability distribution: draw from it with quantile(p), read it with cdf(x)."""

    def __init__(self, name, cdf, quantile):
        self.name, self.cdf, self.quantile = name, cdf, quantile

    @staticmethod
    def normal(mean, sd):
        need(sd > 0, "The standard deviation must be positive")
        d = NormalDist(mean, sd)
        return Dist("normal", d.cdf, d.inv_cdf)

    @staticmethod
    def lognormal(mean, sd):
        """With this mean and standard deviation of the value itself, not of its logarithm."""
        need(mean > 0 and sd > 0, "Mean and standard deviation must be positive")
        s2 = math.log1p((sd / mean) ** 2)
        d = NormalDist(math.log(mean) - s2 / 2, math.sqrt(s2))
        return Dist("lognormal", lambda x: d.cdf(math.log(x)) if x > 0 else 0.0, lambda p: math.exp(d.inv_cdf(p)))

    @staticmethod
    def student(mean, sd, freedom):
        """Fat tails, scaled so that `sd` is its real standard deviation."""
        need(freedom > 2 and sd > 0, "Student's t needs more than 2 degrees of freedom and a positive standard deviation")
        k = sd / math.sqrt(freedom / (freedom - 2))
        return Dist("student", lambda x: t_cdf((x - mean) / k, freedom), lambda p: mean + k * invert(lambda x: t_cdf(x, freedom), p, -1e4, 1e4))

    @staticmethod
    def uniform(low, high):
        need(low < high, "Low must be below high")
        return Dist("uniform", lambda x: min(1.0, max(0.0, (x - low) / (high - low))), lambda p: low + p * (high - low))

    @staticmethod
    def triangular(low, likely, high):
        need(low <= likely <= high and low < high, "Give low, most likely and high in that order")
        w, cut = high - low, (likely - low) / (high - low)
        cdf = lambda x: 0.0 if x <= low else 1.0 if x >= high else (x - low) ** 2 / (w * (likely - low)) if x < likely else 1 - (high - x) ** 2 / (w * (high - likely)) if high > likely else 1.0
        return Dist("triangular", cdf, lambda p: low + math.sqrt(p * w * (likely - low)) if p < cut else high - math.sqrt((1 - p) * w * (high - likely)))

    @staticmethod
    def pert(low, likely, high):
        """An expert's low, most likely and high estimate, with less weight on the ends than a triangle."""
        need(low <= likely <= high and low < high, "Give low, most likely and high in that order")
        a, b = 1 + 4 * (likely - low) / (high - low), 1 + 4 * (high - likely) / (high - low)
        cdf = lambda x: _beta_part(a, b, (x - low) / (high - low))
        return Dist("pert", cdf, lambda p: invert(cdf, p, low, high))


def shape(data):
    """Mean, spread and tails. Excess kurtosis above 0 means fatter tails than the normal distribution."""
    finite(data)
    n, m = len(data), fmean(data)
    need(n > 3 and max(data) > min(data), "Give at least four values that differ")
    s = math.sqrt(sum((x - m) ** 2 for x in data) / n)
    skew, kurt = (sum(((x - m) / s) ** k for x in data) / n for k in (3, 4))
    test = n / 6 * (skew ** 2 + (kurt - 3) ** 2 / 4)
    return {"n": n, "mean": m, "sd": stdev(data), "skew": skew, "excess_kurtosis": kurt - 3, "jarque_bera": test, "normal_p_value": math.exp(-test / 2)}


def fit_distance(data, dist):
    """Largest gap between the data and a distribution (Kolmogorov-Smirnov). Smaller fits better; compare several."""
    n = len(data)
    return max(max((i + 1) / n - dist.cdf(x), dist.cdf(x) - i / n) for i, x in enumerate(sorted(data)))


def regression(y, columns, names=None):
    """Least squares with an intercept. columns: one list per explaining variable. Solved by QR, which stays accurate."""
    n, k = len(y), len(columns) + 1
    for values in [y, *columns]:
        finite(values)
    need(all(len(c) == n for c in columns), "All columns must be as long as y")
    need(n > k + 1, f"{n} observations are too few for {k} coefficients")
    q, r = [], [[0.0] * k for _ in range(k)]
    for j, col in enumerate([[1.0] * n] + [list(map(float, c)) for c in columns]):
        size, v = math.sqrt(sum(x * x for x in col)), col
        for _ in range(2):                                              # twice, against rounding
            for i, u in enumerate(q):
                part = math.fsum(a * b for a, b in zip(u, v))
                r[i][j] += part
                v = [a - part * b for a, b in zip(v, u)]
        r[j][j] = math.sqrt(math.fsum(x * x for x in v))
        need(r[j][j] > 1e-10 * max(size, 1e-300), "Two explaining variables say the same thing. Remove one")
        q.append([x / r[j][j] for x in v])
    solve = lambda right: _back(r, right)
    b = solve([math.fsum(a * c for a, c in zip(u, y)) for u in q])
    fitted = [b[0] + math.fsum(c * col[i] for c, col in zip(b[1:], columns)) for i in range(n)]
    left = [a - f for a, f in zip(y, fitted)]
    sse, mean = math.fsum(e * e for e in left), fmean(y)
    sst = math.fsum((v - mean) ** 2 for v in y)
    need(sst > 0, "y never changes")
    s2, inverse = sse / (n - k), [solve([float(i == j) for i in range(k)]) for j in range(k)]
    errors = [math.sqrt(s2 * sum(inverse[j][i] ** 2 for j in range(k))) for i in range(k)]
    ts = [c / e if e else math.inf for c, e in zip(b, errors)]
    r2, wide = 1 - sse / sst, invert(lambda x: t_cdf(x, n - k), .975, 0, 1e4)
    f = (sst - sse) / (k - 1) / s2 if s2 and k > 1 else math.inf
    return {"names": ["intercept"] + list(names or [f"x{i}" for i in range(1, k)]), "coefficients": b, "standard_errors": errors, "t": ts, "p_values": [2 * t_cdf(-abs(t), n - k) for t in ts],
            "intervals_95": [(c - wide * e, c + wide * e) for c, e in zip(b, errors)], "r2": r2, "adjusted_r2": 1 - (1 - r2) * (n - 1) / (n - k), "f": f, "f_p_value": f_tail(f, k - 1, n - k) if math.isfinite(f) else 0.0,
            "residual_sd": math.sqrt(s2), "durbin_watson": sum((a - c) ** 2 for a, c in zip(left[1:], left)) / sse if sse else None, "residuals": left, "fitted": fitted}


def _back(r, right):
    k, x = len(right), [0.0] * len(right)
    for i in reversed(range(k)):
        x[i] = (right[i] - math.fsum(r[i][j] * x[j] for j in range(i + 1, k))) / r[i][i]
    return x


# ---------------------------------------------------------------- simulation and risk

def cholesky(m):
    n, low = len(m), [[0.0] * len(m) for _ in m]
    for i in range(n):
        need(abs(m[i][i] - 1) < 1e-9 and all(abs(m[i][j] - m[j][i]) < 1e-9 for j in range(n)), "A correlation matrix has ones on its diagonal and is symmetric")
        for j in range(i + 1):
            v = m[i][j] - sum(low[i][k] * low[j][k] for k in range(j))
            if i == j:
                need(v > 1e-12, "These correlations contradict each other")
                low[i][i] = math.sqrt(v)
            else:
                low[i][j] = v / low[j][j]
    return low


def simulate(model, inputs, correlation=None, runs=10_000, seed=1):
    """Monte Carlo. inputs: {name: Dist}; model gets one dict of drawn values and returns a number.
    `correlation` follows the order of inputs and applies to the underlying normal draws. The same seed gives the same result."""
    names, draw = list(inputs), random.Random(seed)
    need(not correlation or (len(correlation) == len(names) and all(len(r) == len(names) for r in correlation)), "The correlation matrix needs one row and column for each input")
    low = cholesky(correlation) if correlation else None
    out, drawn = [], {n: [] for n in names}
    for _ in range(runs):
        z = [draw.gauss(0, 1) for _ in names]
        if low:
            z = [sum(low[i][j] * z[j] for j in range(i + 1)) for i in range(len(z))]
        values = {n: inputs[n].quantile(min(max(Z.cdf(v), 1e-12), 1 - 1e-12)) for n, v in zip(names, z)}
        for n in names:
            drawn[n].append(values[n])
        out.append(model(values))
    finite(out, "The results of the model")
    return {**summary(out), "drivers": sorted(((n, rank_correlation(drawn[n], out)) for n in names), key=lambda x: -abs(x[1])), "values": out}


def percentile(values, p):
    s = sorted(values)
    at = p * (len(s) - 1)
    i = int(at)
    return s[i] + (s[min(i + 1, len(s) - 1)] - s[i]) * (at - i)


def summary(values):
    sd = stdev(values)
    return {"runs": len(values), "mean": fmean(values), "sd": sd, "standard_error": sd / math.sqrt(len(values)), "below_zero": sum(v < 0 for v in values) / len(values),
            **{f"p{int(p * 100):02}": percentile(values, p) for p in (.05, .25, .5, .75, .95)}}


def correlation(a, b):
    ma, mb = fmean(a), fmean(b)
    va, vb = sum((x - ma) ** 2 for x in a), sum((x - mb) ** 2 for x in b)
    return sum((x - ma) * (y - mb) for x, y in zip(a, b)) / math.sqrt(va * vb) if va and vb else 0.0


def rank_correlation(a, b):
    def ranks(v):
        order, out, i = sorted(range(len(v)), key=v.__getitem__), [0.0] * len(v), 0
        while i < len(v):
            j = i
            while j + 1 < len(v) and v[order[j + 1]] == v[order[i]]:
                j += 1
            for k in range(i, j + 1):
                out[order[k]] = (i + j) / 2
            i = j + 1
        return out
    return correlation(ranks(a), ranks(b))


def value_at_risk(returns, level=.99, method="historical"):
    """Loss that is passed with probability 1 - level, and the average loss beyond it, both as positive shares of the position."""
    finite(returns, "The returns")
    share(level, "The level", .5, .9999)
    n = len(returns)
    need(n * (1 - level) >= 1 - 1e-9, f"{n} returns are too few for {level:.1%}")
    if method == "normal":
        m, s, z = fmean(returns), stdev(returns), Z.inv_cdf(level)
        return {"var": z * s - m, "expected_shortfall": s * Z.pdf(z) / (1 - level) - m}
    need(method == "historical", "Use historical or normal")
    worst = sorted(-r for r in returns)[::-1]
    k = max(1, math.floor(n * (1 - level) + 1e-9))
    return {"var": worst[k - 1], "expected_shortfall": fmean(worst[:k])}


def var_backtest(breaches, days, level=.99):
    """Kupiec test: does the number of days beyond the limit fit the promised level? A p-value below 0.05 says no."""
    share(level, "The level", .5, .9999)
    p, x = 1 - level, breaches
    need(0 <= x <= days and days > 0, "Breaches must lie between 0 and the number of days")
    log = lambda q: (x * math.log(q) if x else 0) + ((days - x) * math.log(1 - q) if days > x else 0)
    ratio = max(0.0, -2 * (log(p) - log(x / days)))
    return {"expected": days * p, "breaches": x, "statistic": ratio, "p_value": math.erfc(math.sqrt(ratio / 2))}


def volatility(returns, decay=.94):
    """Volatility per period for the next period, recent returns weighing more (exponentially weighted)."""
    finite(returns, "The returns")
    need(0 < decay < 1, "The decay must lie between 0 and 1")
    weights = [decay ** i for i in range(len(returns))]
    return math.sqrt(math.fsum(w * r * r for w, r in zip(weights, reversed(returns))) / math.fsum(weights))


def performance(returns, risk_free=0.0, periods=252):
    """Yearly return, volatility, Sharpe ratio and largest fall from a peak. risk_free is per period."""
    finite(returns, "The returns")
    need(min(returns) >= -1, "A return below -100% is not possible. Write -5% as -0.05")
    worth, peak, fall = 1.0, 1.0, 0.0
    for r in returns:
        worth *= 1 + r
        peak = max(peak, worth)
        fall = max(fall, 1 - worth / peak)
    sd = stdev(returns)
    return {"annual_return": worth ** (periods / len(returns)) - 1, "annual_volatility": sd * math.sqrt(periods), "sharpe": (fmean(returns) - risk_free) / sd * math.sqrt(periods) if sd else None, "largest_fall": fall}


def expected_credit_loss(loans):
    """loans: [(exposure, probability of default, share lost at default)]."""
    for _, p, l in loans:
        share(p, "The probability of default"), share(l, "The share lost")
    return sum(e * p * l for e, p, l in loans)


def altman_z(working_capital, retained_earnings, ebit, market_equity, sales, assets, liabilities):
    """For listed manufacturers. Above 2.99 is called safe, below 1.81 distressed."""
    return 1.2 * working_capital / assets + 1.4 * retained_earnings / assets + 3.3 * ebit / assets + .6 * market_equity / liabilities + sales / assets


def option(kind, spot, strike, years, rate, vol, dividend=0.0):
    """European option by Black, Scholes and Merton: value, delta, gamma, vega (per 1.00 of volatility)."""
    need(kind in ("call", "put") and min(spot, strike, years, vol) > 0, "Give call or put, and positive spot, strike, time and volatility")
    finite([spot, strike, years], "Spot, strike and time")
    share(vol, "The volatility", 0, 3), share(rate, "The interest rate", -.5), share(dividend, "The dividend yield", 0)
    root = vol * math.sqrt(years)
    d1 = (math.log(spot / strike) + (rate - dividend + vol * vol / 2) * years) / root
    s, k, sign = spot * math.exp(-dividend * years), strike * math.exp(-rate * years), 1 if kind == "call" else -1
    return {"value": sign * (s * Z.cdf(sign * d1) - k * Z.cdf(sign * (d1 - root))), "delta": sign * math.exp(-dividend * years) * Z.cdf(sign * d1), "gamma": s * Z.pdf(d1) / (spot * spot * root), "vega": s * Z.pdf(d1) * math.sqrt(years)}


# ---------------------------------------------------------------- forecasting

def _smooth(season, trend):
    def run(y, ahead, a, b, c):
        """Exponential smoothing; returns the forecast and the one-step errors."""
        m = season or 1
        if season:
            level, slope = fmean(y[:m]), (fmean(y[m:2 * m]) - fmean(y[:m])) / m if trend else 0.0
            wave = [v - level for v in y[:m]]
            level += slope * (m - 1) / 2
        else:
            level, slope, wave = y[0], (y[1] - y[0]) if trend else 0.0, [0.0]
        wrong = []
        for t in range(m, len(y)):
            s = wave[t % m] if season else 0.0
            wrong.append(y[t] - level - slope - s)
            old = level
            level = a * (y[t] - s) + (1 - a) * (level + slope)
            slope = b * (level - old) + (1 - b) * slope if trend else 0.0
            if season:
                wave[t % m] = c * (y[t] - level) + (1 - c) * s
        return [level + slope * h + (wave[(len(y) + h - 1) % m] if season else 0.0) for h in range(1, ahead + 1)], wrong

    def forecast(y, ahead):
        steps = (.05, .2, .4, .6, .8)
        best = min(((a, b, c) for a in steps for b in (steps[:4] if trend else (0,)) for c in (steps[:4] if season else (0,))), key=lambda p: sum(e * e for e in run(y, 1, *p)[1]))
        return run(y, ahead, *best)[0]
    return forecast


def forecasters(season=0):
    """Simple rules first: a clever method has to beat them."""
    out = {"last value": lambda y, h: [y[-1]] * h, "drift": lambda y, h: [y[-1] + (y[-1] - y[0]) / (len(y) - 1) * i for i in range(1, h + 1)],
           "smoothing": _smooth(0, False), "smoothing with trend": _smooth(0, True)}
    if season > 1:
        out.update({"last season": lambda y, h: [y[len(y) - season + (i % season)] for i in range(h)], "smoothing with season": _smooth(season, False), "smoothing with trend and season": _smooth(season, True)})
    return out


def forecast(y, ahead, season=0, tests=8):
    """Forecast with an 80% range (it held 75 to 84% in tests on fresh series). Each method walks forward through the past and sees only what was known at the time.
    The best one is chosen on the earlier tests and judged on the later ones, which had no part in the choice.
    `skill` is its error there against the plain rule (last value, or last season). At 1 or more the plain rule is used."""
    finite(y)
    need(ahead >= 1 and tests >= 4, "Forecast at least 1 ahead, with at least 4 tests")
    first = len(y) - ahead - 2 * tests + 1
    need(first >= max(6, 2 * season + 2), f"{len(y)} values are too few to forecast {ahead} ahead and test it {tests} times. Give more, or fewer tests")
    methods = forecasters(season)
    walk = lambda name, start: [[y[cut + h] - v for h, v in enumerate(methods[name](y[:cut], ahead))] for cut in range(start, start + tests)]
    size = lambda rows: fmean(abs(e) for row in rows for e in row)
    earlier = {n: size(walk(n, first)) for n in methods}
    plain, best = "last season" if season > 1 else "last value", min(earlier, key=earlier.get)
    judged = {n: walk(n, first + tests) for n in {best, plain}}
    skill = size(judged[best]) / size(judged[plain]) if size(judged[plain]) else 1.0
    used = best if skill < 1 else plain
    wide = invert(lambda x: t_cdf(x, tests), .9, 0, 100)                 # few tests make a wider range
    middle, spread = methods[used](y, ahead), [math.sqrt(fmean(row[h] ** 2 for row in judged[used])) for h in range(ahead)]
    spread = [max(spread[:h + 1]) for h in range(ahead)]                # uncertainty does not shrink with distance
    return {"method": used, "forecast": middle, "low_80": [m - wide * s for m, s in zip(middle, spread)], "high_80": [m + wide * s for m, s in zip(middle, spread)],
            "best_in_earlier_tests": best, "skill": skill, "mean_absolute_error": size(judged[used]), "tests": tests}
