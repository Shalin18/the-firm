"""Reference solution for pumps. Never shown to a contender."""
import csv, json, math, os, sys

G = 9.80665
MOTORS = (.55, .75, 1.1, 1.5, 2.2, 3, 4, 5.5, 7.5, 11, 15, 18.5, 22, 30, 37, 45, 55, 75, 90)
MATERIALS = {"plastic": (.0015, .03), "steel": (.045, .5), "cast_iron": (.25, 3.)}


class Wrong(Exception):
    pass


def number(d, k, where):
    v = d.get(k) if isinstance(d, dict) else None
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not abs(v) < 1e12:
        raise Wrong(f"{where}{k} must be a number")
    return float(v)


def need(ok, text):
    if not ok:
        raise Wrong(text)


def line(points, x, k):
    for a, b in zip(points, points[1:]):
        if a[0] <= x <= b[0]:
            return a[k] + (b[k] - a[k]) * (x - a[0]) / (b[0] - a[0])
    raise Wrong(f"{x} is outside the table")


def water_table():
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "water.csv"), encoding="utf-8-sig") as f:
        return [tuple(float(x[k]) for k in ("temperature_c", "density_kg_m3", "viscosity_mpa_s", "vapour_pressure_kpa")) for x in csv.DictReader(f)]


def factor(re, rel):
    laminar = 64 / re
    if re < 2300:
        return laminar
    x = -2 * math.log10(rel / 3.7 + 5.74 / re ** .9)  # start, then 1/sqrt(f) by repetition
    for _ in range(15):
        x = -2 * math.log10(rel / 3.7 + 2.51 * x / re)
    rough = 1 / x ** 2
    return max(laminar, rough) if re <= 4000 else rough


def loss(pipe, rough, flow, rho, mu):
    if flow <= 0:
        return 0.
    d = pipe["d"]; v = flow / 3600 / (math.pi * d * d / 4)
    return (factor(rho * v * d / mu, rough / d) * pipe["l"] / d + pipe["k"]) * v * v / (2 * G)


def air(h):
    return 101325 * (1 - .0065 * h / 288.15) ** (G * .0289644 / (8.314462618 * .0065))


def pipe(d, name, warnings):
    p = d.get(name); need(isinstance(p, dict), f"{name} is missing"); dia, l, k = (number(p, x, name + ".") for x in ("diameter_mm", "length_m", "fittings_k"))
    need(dia > 0 and l > 0 and k >= 0, f"{name}: size, length or fittings are not possible")
    if "roughness_mm" in p:
        r = [number(p, "roughness_mm", name + ".")]
    else:
        need(isinstance(p.get("material"), str) and p["material"] in MATERIALS, f"{name}: roughness_mm or a known material is needed"); r = list(MATERIALS[p["material"]]); warnings.append(f"roughness assumed: {name}")
    need(min(r) >= 0 and max(r) <= .05 * dia, f"{name}: this roughness is not possible")
    return {"d": dia / 1000, "l": l, "k": k, "r": [x / 1000 for x in r]}


def duty(curve, needed):
    """The largest flow where the curve meets the system, or None."""
    gap = lambda q: line(curve, q, 1) - needed(q)
    n = 60; q = [curve[0][0] + (curve[-1][0] - curve[0][0]) * i / n for i in range(n + 1)]; q = sorted(set(q) | {p[0] for p in curve}); g = [gap(x) for x in q]
    if g[-1] == 0:
        return q[-1]
    for i in range(len(q) - 2, -1, -1):
        if g[i] == 0:
            return q[i]
        if g[i] * g[i + 1] < 0:
            lo, hi, sign = q[i], q[i + 1], g[i]
            for _ in range(45):
                mid = (lo + hi) / 2
                lo, hi = (mid, hi) if gap(mid) * sign > 0 else (lo, mid)
            return (lo + hi) / 2
    return None


def solve(d):
    need(isinstance(d, dict), "the file must hold an object"); table, warnings = water_table(), []
    t0, t1, alt, over, level, static, wanted = (number(d, k, "") for k in ("t_min_c", "t_max_c", "altitude_m", "surface_pressure_kpa", "suction_level_m", "static_head_m", "flow_needed_m3h"))
    need(table[0][0] <= t0 <= t1 <= table[-1][0], "the temperatures are outside water.csv"); need(-400 <= alt <= 5000, "altitude_m is outside -400 to 5000"); need(wanted >= 0, "flow_needed_m3h is negative")
    need(air(alt) + over * 1000 >= 0, "the pressure is below zero absolute")
    s, p = pipe(d, "suction", warnings), pipe(d, "discharge", warnings); pumps = d.get("pumps"); need(isinstance(pumps, list) and pumps, "pumps are missing"); names, out = set(), []
    temps = sorted({t0, t1} | {float(t) for t in range(math.ceil(t0), math.floor(t1) + 1)}); water = [(line(table, t, 1), line(table, t, 2) / 1000, line(table, t, 3) * 1000) for t in temps]
    for x in pumps:
        need(isinstance(x, dict) and isinstance(x.get("name"), str) and x["name"] and x["name"] not in names, "each pump needs a name of its own"); names.add(x["name"]); c = x.get("curve"); need(isinstance(c, list) and len(c) >= 2, "a curve needs two points or more")
        for a in c:
            need(isinstance(a, list) and len(a) == 4 and all(not isinstance(v, bool) and isinstance(v, (int, float)) and abs(v) < 1e12 for v in a), "a point is [flow, head, efficiency, npsh_required]"); need(a[0] >= 0 and a[1] >= 0 and 0 < a[2] <= 1 and a[3] >= 0, "a point is not possible")
        need(all(a[0] < b[0] for a, b in zip(c, c[1:])), "the flows of a curve must rise")
        flows, margins, powers, starved, lost = [], [], [], False, False
        for rho, mu, vapour in water:
            for rs in s["r"]:
                for rp in p["r"]:
                    q = duty(c, lambda q: static + loss(s, rs, q, rho, mu) + loss(p, rp, q, rho, mu))
                    if q is None:
                        lost = True; continue
                    h, eff, req = (line(c, q, k) for k in (1, 2, 3)); m = (air(alt) + over * 1000 - vapour) / (rho * G) + level - loss(s, rs, q, rho, mu) - req
                    flows.append((q, h)); margins.append(m); powers.append(rho * G * q / 3600 * h / eff / 1000); starved |= m < .5 or m < .1 * req
        if lost:
            out.append({"name": x["name"], "fits": False, "reasons": ["no duty point"], "flow_m3h": None, "head_m": None, "npsh_margin_m": None, "shaft_kw": None, "motor_kw": None}); continue
        flow, head = min(flows); kw = max(powers); motor = next((m for m in MOTORS if m >= 1.15 * kw), None); reasons = ["suction"] * starved + ["flow"] * (flow < wanted) + ["motor"] * (motor is None)
        out.append({"name": x["name"], "fits": not reasons, "reasons": reasons, "flow_m3h": round(flow, 5), "head_m": round(head, 5), "npsh_margin_m": round(min(margins), 5), "shaft_kw": round(kw, 6), "motor_kw": motor})
    good = [x for x in out if x["fits"]]
    return {"pumps": out, "chosen": min(good, key=lambda x: x["shaft_kw"])["name"] if good else None, "warnings": warnings}


def main(argv):
    try:
        need(len(argv) == 1, "use: pumps.py site.json")
        with open(argv[0], encoding="utf-8-sig") as f:
            print(json.dumps(solve(json.load(f))))
    except (Wrong, OSError, ValueError, OverflowError, RecursionError) as e:
        print(json.dumps({"error": str(e) or type(e).__name__})); return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
