"""Makes shops with known demand for the hidden tests. Never shown to a contender."""
import math, random
from datetime import date, timedelta

HEAD, PLAN = "date,item,units,in_stock,promo,holiday\n", "date,item,promo,holiday\n"


def shop(seed, items=8, days=400, ahead=28, dirty=True, slips=True):
    """Returns (history rows, plan rows, {(date, item): units wanted on every day}). A row is [date, item, units, in_stock, promo, holiday]."""
    r = random.Random(seed); first = date(2024, 1, 1) + timedelta(r.randint(0, 600)); history, plan, truth = [], [], {}
    holidays = {n for n in range(days + ahead) if r.random() < .03}
    for i in range(items):
        name = f"{r.choice(['Bread', 'Milk', 'Salad', 'Soup', 'Fish', 'Cake'])} {seed}-{i}"
        level, trend, lift, fest = r.uniform(15, 150), r.uniform(-.0012, .0015), r.uniform(1.3, 2.2), r.choice([.4, .6, 1.4, 1.8]); week = [r.uniform(.6, 1.5) for _ in range(7)]
        noise = r.uniform(.1, .2)
        for n in range(days + ahead):
            d = first + timedelta(n); promo, holiday = int(r.random() < .1), int(n in holidays)
            want = max(0, round(level * math.exp(trend * n) * week[d.weekday()] * (lift if promo else 1) * (fest if holiday else 1) * math.exp(r.gauss(0, noise))))
            truth[str(d), name] = want
            if n >= days:
                plan.append([str(d), name, promo, holiday]); continue
            if dirty and r.random() < .02: continue
            stock = int(not (dirty and r.random() < .08)); units = want if stock else int(want * r.uniform(.2, .7))
            if dirty and slips and stock and r.random() < .006: units *= 100
            history.append([str(d), name, units, stock, promo, holiday])
    return history, plan, truth


def text(head, rows): return head + "".join(",".join(map(str, x)) + "\n" for x in rows)
