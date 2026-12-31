"""Reference solution for demand. Never shown to a contender."""
import csv, io, json, math, re, sys
from collections import defaultdict
from datetime import date, timedelta
from statistics import median


class Wrong(Exception):
    pass


def day(text):
    if not re.fullmatch(r"\d{4}-\d\d-\d\d", text or "", re.A):
        return None
    try:
        return date.fromisoformat(text)
    except ValueError:
        return None


def read(path, columns):
    try:
        with open(path, encoding="utf-8-sig", newline="") as f:
            rows = csv.DictReader(io.StringIO(f.read()))
            names = rows.fieldnames or []
            if not set(columns) <= set(names):
                raise Wrong(f"{path}: missing column {', '.join(c for c in columns if c not in names)}")
            return [(rows.line_num, {c: (x[c] or "").strip() for c in columns}) for x in rows]
    except (OSError, UnicodeDecodeError, csv.Error) as e:
        raise Wrong(f"{path}: {e}")


def clean(rows):
    issues, kept = [], {}
    for line, x in rows:
        d = day(x["date"])
        why = "not a real date" if not d else "no item" if not x["item"] else "units is not a whole number from 0 up" if not re.fullmatch(r"\d{1,15}", x["units"], re.A) else "a flag is not 0 or 1" if any(x[f] not in ("0", "1") for f in ("in_stock", "promo", "holiday")) else None
        if why:
            issues.append((line, why)); continue
        k = x["item"], d
        if k in kept:
            issues.append((kept[k][0], "repeated: a later row counts"))
        kept[k] = line, int(x["units"]), x["in_stock"] == "1", x["promo"] == "1", x["holiday"] == "1"
    items = defaultdict(list)
    for (item, d), v in sorted(kept.items()):
        items[item].append((d, *v[1:]))
    return items, [{"line": a, "reason": b} for a, b in sorted(issues)]


class Model:
    """Sales as level x trend x weekday x promotion x holiday, fitted on logarithms so that one odd day counts little."""
    def __init__(s, rows):
        s.rule = plain(rows); use = [x for x in rows if x[2]] or rows; mid = median(x[1] for x in use)
        if len(use) >= 5:  # a count 100 times too high
            use = [x for x in use if x[1] <= 12 * max(mid, 1)] or use
        s.last = use[-1][0]; use = [x for x in use if (s.last - x[0]).days < 400]
        y = [math.log(x[1] + 1) for x in use]; t = [(x[0] - s.last).days for x in use]; w = [.5 ** (-a / 120) for a in t]
        s.level, s.trend, s.week, s.promo, s.holiday = median(y), 0., [0.] * 7, math.log(1.4), 0.
        for _ in range(12):
            rest = lambda skip: [a - s.at(x[0], x[3], x[4], skip) for a, x in zip(y, use)]

            def average(e, keep, pull):
                v = [(a, b) for a, b, k in zip(e, w, keep) if k]
                return sum(max(-.8, min(.8, a)) * b for a, b in v) / (sum(b for _, b in v) + pull)
            s.level += average(rest(None), [True] * len(use), 0)
            for d in range(7):
                s.week[d] += average(rest(None), [x[0].weekday() == d for x in use], 1.)
            s.week = [a - sum(s.week) / 7 for a in s.week]
            if any(x[3] for x in use): s.promo += average(rest(None), [x[3] for x in use], .3)
            if any(x[4] for x in use): s.holiday += average(rest(None), [x[4] for x in use], .3)
            if len(use) >= 60:
                e = rest(None); mt = sum(a * b for a, b in zip(t, w)) / sum(w); s.trend += sum(b * (a - mt) * c for a, b, c in zip(t, w, e)) / (sum(b * (a - mt) ** 2 for a, b in zip(t, w)) + 1e5)
        e = sorted(rest(None)); n = len(e)
        s.low, s.high = (e[int(.09 * n)], e[min(n - 1, int(.91 * n))]) if n >= 30 else (-.35, .35)

    def at(s, d, promo, holiday, _=None):
        return s.level + s.trend * (d - s.last).days + s.week[d.weekday()] + s.promo * promo + s.holiday * holiday

    def forecast(s, d, promo, holiday):
        v = s.at(d, promo, holiday); f = lambda a: round(max(0., math.exp(min(a, 50)) - 1), 3)
        return f(v + min(0, s.low)), f(v), f(v + max(0, s.high))


def plain(rows):
    return {x[0].weekday(): x[1] for x in rows if x[2]}


def backtest(items, unknown):
    end = max((r[-1][0] for r in items.values()), default=None); mine, theirs = [], []
    for rows in items.values():
        start = end - timedelta(27); before = [x for x in rows if x[0] < start]; after = [x for x in rows if x[0] >= start and x[2]]
        if before and after:
            m, p = Model(before), plain(before)
            for x in after:
                if x[0].weekday() in p:
                    mine.append(abs(m.forecast(x[0], x[3], x[4])[1] - x[1])); theirs.append(abs(p[x[0].weekday()] - x[1]))
    n = len(mine)
    return {"model_error": round(sum(mine) / n, 4) if n else None, "plain_error": round(sum(theirs) / n, 4) if n else None, "days": n, "unknown_items": unknown}


def solve(history, plan):
    items, issues = clean(read(history, ("date", "item", "units", "in_stock", "promo", "holiday"))); ask = {}
    for line, x in read(plan, ("date", "item", "promo", "holiday")):
        d = day(x["date"])
        if not d or not x["item"] or x["promo"] not in ("0", "1") or x["holiday"] not in ("0", "1") or (x["item"], d) in ask:
            raise Wrong(f"{plan}: line {line} is wrong or repeated")
        ask[x["item"], d] = x["promo"] == "1", x["holiday"] == "1"
    models = {i: Model(items[i]) for i in sorted({i for i, _ in ask}) if i in items}
    out = [{"date": str(d), "item": i, **dict(zip(("low", "expected", "high"), models[i].forecast(d, *f)))} for (i, d), f in sorted(ask.items()) if i in models]
    return {"forecasts": out, "backtest": backtest(items, sorted({i for i, _ in ask if i not in items})), "issues": issues}


def main(argv):
    try:
        if len(argv) != 2:
            raise Wrong("use: demand.py history.csv plan.csv")
        print(json.dumps(solve(*argv), ensure_ascii=False))
    except Wrong as e:
        print(json.dumps({"error": str(e)})); return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
