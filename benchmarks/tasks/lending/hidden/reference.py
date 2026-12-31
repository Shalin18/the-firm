"""Reference solution for lending. Never shown to a contender."""
import json, math, sys

BASE = "revenue cash receivables inventory fixed_assets payables term_loan revolver equity".split()
YEAR = "growth cogs_pct opex_pct capex depreciation repayment dividends".split()
TERMS = "tax_rate days_receivable days_inventory days_payable term_rate revolver_rate revolver_limit min_cash max_net_debt_to_ebitda min_interest_cover".split()
SIGNED = {"growth", "terminal_growth", "cash", "equity"}
OUT = "revenue ebitda ebit interest tax net_income cash receivables inventory fixed_assets payables term_loan revolver equity shortfall net_debt_to_ebitda interest_cover breaches".split()


class Wrong(Exception):
    pass


def section(d, name, fields):
    if not isinstance(d, dict):
        raise Wrong(f"{name} must be an object")
    out = {}
    for f in fields:
        v = d.get(f)
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            raise Wrong(f"{name}.{f} must be a number")
        try:
            v = float(v)
        except OverflowError:
            raise Wrong(f"{name}.{f} is too large")
        if not math.isfinite(v) or v < 0 and not (f in SIGNED and (name != "base" or f in ("cash", "equity"))):
            raise Wrong(f"{name}.{f} is not allowed: {v}")
        out[f] = v
    return out


def check(d):
    if not isinstance(d, dict):
        raise Wrong("the file must hold an object")
    b, t, v = section(d.get("base"), "base", BASE), section(d.get("terms"), "terms", TERMS), section(d.get("valuation"), "valuation", ["wacc", "terminal_growth"])
    if not isinstance(d.get("years"), list) or not d["years"]:
        raise Wrong("years must be a list with at least one year")
    y = [section(x, f"years {n}", YEAR) for n, x in enumerate(d["years"], 1)]
    if any(x["growth"] <= -1 for x in y):
        raise Wrong("growth must be above -1")
    if t["tax_rate"] > 1:
        raise Wrong("tax_rate must be from 0 to 1")
    if v["wacc"] <= v["terminal_growth"]:
        raise Wrong("wacc must be above terminal_growth")
    if abs(b["cash"] + b["receivables"] + b["inventory"] + b["fixed_assets"] - b["payables"] - b["term_loan"] - b["revolver"] - b["equity"]) > .01 + 1e-9:
        raise Wrong("the base balance sheet does not balance")
    return b, y, t, v


def project(b, years, t, miss=0):
    s = dict(b); plan, losses, out = b["revenue"], 0., []
    for y in years:
        plan *= 1 + y["growth"]; revenue = plan * (1 - miss / 100); cogs = revenue * y["cogs_pct"]
        ebitda = revenue - cogs - revenue * y["opex_pct"]; ebit = ebitda - y["depreciation"]
        rec, inv, pay = revenue * t["days_receivable"] / 365, cogs * t["days_inventory"] / 365, cogs * t["days_payable"] / 365
        term = max(0., s["term_loan"] - y["repayment"]); more = rec + inv - pay - (s["receivables"] + s["inventory"] - s["payables"])

        def close(revolver):
            interest = t["term_rate"] * (s["term_loan"] + term) / 2 + t["revolver_rate"] * (s["revolver"] + revolver) / 2
            pretax = ebit - interest; tax = t["tax_rate"] * max(0., pretax - losses) if pretax > 0 else 0.; net = pretax - tax
            return interest, pretax, tax, net, s["cash"] + net + y["depreciation"] - more - y["capex"] - y["dividends"] + term - s["term_loan"] + revolver - s["revolver"]
        lo, hi = 0., t["revolver_limit"]
        if close(lo)[4] >= t["min_cash"]:
            revolver = lo
        elif close(hi)[4] <= t["min_cash"]:
            revolver = hi
        else:
            for _ in range(200):
                mid = (lo + hi) / 2
                lo, hi = (lo, mid) if close(mid)[4] >= t["min_cash"] else (mid, hi)
            revolver = hi
        interest, pretax, tax, net, cash = close(revolver); losses = max(0., losses - pretax)
        s = {"revenue": revenue, "cash": cash, "receivables": rec, "inventory": inv, "fixed_assets": s["fixed_assets"] + y["capex"] - y["depreciation"], "payables": pay, "term_loan": term, "revolver": revolver, "equity": s["equity"] + net - y["dividends"]}
        short = max(0., t["min_cash"] - cash); short = short if short > 1e-7 else 0.
        debt = (term + revolver - cash) / ebitda if ebitda > 0 else None; cover = ebit / interest if interest > 0 else None
        breaches = ["net_debt_to_ebitda"] * (debt is None or debt > t["max_net_debt_to_ebitda"] + 1e-9) + ["interest_cover"] * (cover is not None and cover < t["min_interest_cover"] - 1e-9)
        out.append({**s, "ebitda": ebitda, "ebit": ebit, "interest": interest, "tax": tax, "net_income": net, "shortfall": short, "net_debt_to_ebitda": debt, "interest_cover": cover, "breaches": breaches,
                    "fcf": ebitda - t["tax_rate"] * max(0., ebit) - y["capex"] - more})
    return out


def fine(rows):
    return not any(r["breaches"] or r["shortfall"] for r in rows)


def solve(d):
    b, years, t, v = check(d); rows = project(b, years, t); w, g = v["wacc"], v["terminal_growth"]
    value = sum(r["fcf"] / (1 + w) ** n for n, r in enumerate(rows, 1)); after = rows[-1]["fcf"] * (1 + g) / (w - g) / (1 + w) ** len(rows); ev = value + after
    head = None
    for p in range(100):
        if not fine(project(b, years, t, p)):
            break
        head = p
    return {"years": [{k: r[k] if k == "breaches" or r[k] is None else round(r[k], 6) for k in OUT} for r in rows], "enterprise_value": round(ev, 6), "equity_value": round(ev - (b["term_loan"] + b["revolver"] - b["cash"]), 6),
            "terminal_share": round(after / ev, 8) if ev > 0 else None, "headroom_pct": head, "decision": "decline" if head is None else "refer" if head < 10 else "approve"}


def main(argv):
    try:
        if len(argv) != 1:
            raise Wrong("use: lending.py company.json")
        with open(argv[0], encoding="utf-8-sig") as f:
            print(json.dumps(solve(json.load(f)), allow_nan=False))
    except (Wrong, OSError, ValueError, OverflowError, RecursionError) as e:
        print(json.dumps({"error": str(e) or type(e).__name__})); return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
