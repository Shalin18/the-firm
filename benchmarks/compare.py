#!/usr/bin/env python3
"""Compare finished builds: python3 benchmarks/compare.py [NAME=]FOLDER [NAME=]FOLDER ... [--json]

Reads the result files that run.py writes. The first folder is the one the others are measured against. Prints one
row for each project and setup, the hidden tests that failed, who worked on it, and a verdict for each pair.

A verdict needs at least 3 builds on each side of every project that both have built. It shuffles the builds between
the two sides, project by project, and counts how often chance alone gives a difference as large as the real one.
"Clear" means less than 5% of the time and, for cost and time, also a difference of at least 15%. Three builds each of
a single project can never be clear, because so few shuffles exist: use two or more projects, or at least 4 builds.
When folders hold several levels, each level is compared with the same level of the first folder.
"""
import argparse, glob, json, math, os, random, sys
from collections import Counter, defaultdict

LEAST, CHANCE, MATTERS, SHUFFLES = 3, .05, .15, 20000
ROLES = "analyst builder data domain film finance frontend marketing planner release researcher reviewer security strategist ux".split()
MEASURES = {"tests failed": lambda b: b["total"] - b["passed"], "cost": lambda b: b["cost_usd"], "time": lambda b: b["final_s"]}


def load(arg):
    name, path = arg.split("=", 1) if "=" in arg and not os.path.exists(arg) else (os.path.basename(os.path.abspath(arg)), arg)
    if not os.path.exists(path):
        sys.exit(f"not found: {path}")
    files = [path] if os.path.isfile(path) else sorted(glob.glob(path + "/**/*.json", recursive=True))
    builds = []
    for f in files:
        # A finished build keeps its own files beside its result: skip everything inside a build's folder.
        if "/work/" in f or "/home/" in f:
            continue
        try:
            with open(f, encoding="utf-8") as h:
                d = json.load(h)
        except (ValueError, OSError):
            continue
        if isinstance(d, dict) and {"task", "contender", "passed", "total"} <= set(d):
            builds.append({**d, "file": f, "source": name})
    if not builds:
        sys.exit(f"no results in {path}")
    kinds = Counter((b["contender"], b.get("plugin"), b.get("model")) for b in builds)
    out = defaultdict(list)
    for b in builds:  # never average different setups together
        k = (b["contender"], b.get("plugin"), b.get("model"))
        same = [x for x in kinds if x[0] == k[0]]
        out[name if len(kinds) == 1 else f"{name} {k[0]}" + (f" ({k[1] or 'no plugin'}, {k[2] or 'model not recorded'})" if len(same) > 1 else "")].append(b)
    return out


def usable(builds):
    """Builds that count. One that saw the hidden tests, or could not be graded, does not."""
    return [b for b in builds if not b.get("saw_hidden_tests") and b["passed"] is not None]


def mean(v): return sum(v) / len(v)


def spread(v, form):
    v = [x for x in v if x is not None]
    return "not known" if not v else form(mean(v)) + (f" ({form(min(v))} to {form(max(v))})" if len(v) > 1 else "")


def by_task(builds):
    out = defaultdict(list)
    for b in builds:
        out[b["task"]].append(b)
    return out


def difference(pairs, share):
    """How much more the second side has: a ratio averaged over projects, or for failed tests the average number per build."""
    if not share:
        return mean([mean(b) - mean(a) for a, b in pairs])
    return math.exp(mean([math.log(mean(b) / mean(a)) for a, b in pairs])) - 1


def verdict(old, new):
    old, new = by_task(usable(old)), by_task(usable(new)); tasks = sorted(set(old) & set(new)); out = {"projects": tasks}
    if not tasks:
        return {**out, "enough": False, "why": "no project was built by both"}
    fewest = min(len(x[t]) for x in (old, new) for t in tasks)
    out["enough"] = fewest >= LEAST
    if not out["enough"]:
        out["why"] = f"only {fewest} build{'s' * (fewest != 1)} of some project, and {LEAST} are needed"
    for name, get in MEASURES.items():
        pairs = [([get(b) for b in old[t]], [get(b) for b in new[t]]) for t in tasks]; share = name != "tests failed"
        if any(v is None or share and v <= 0 for p in pairs for side in p for v in side):
            out[name] = {"result": "not known"}; continue
        real, r, hits = difference(pairs, share), random.Random(1), 0
        for _ in range(SHUFFLES if out["enough"] else 0):
            mixed = []
            for a, b in pairs:
                both = a + b; r.shuffle(both); mixed.append((both[:len(a)], both[len(a):]))
            hits += abs(difference(mixed, share)) >= abs(real) - 1e-12
        chance = (hits + 1) / (SHUFFLES + 1) if out["enough"] else None
        clear = out["enough"] and chance < CHANCE and (not share or abs(real) >= MATTERS)
        out[name] = {"difference": round(real, 4), "chance": chance and round(chance, 4), "result": ("less" if real < 0 else "more") if clear else "no clear difference" if out["enough"] else "too few builds"}
    return out


def partner(name, groups):
    """What a setup is measured against: the same contender in the first folder, or else the first setup."""
    first = groups[next(iter(groups))][0]["source"]; mine = groups[name][0]
    if mine["source"] == first:
        return None if name == next(iter(groups)) or sum(g[0]["source"] != first for g in groups.values()) else next(iter(groups))
    same = [n for n, g in groups.items() if g[0]["source"] == first and g[0]["contender"] == mine["contender"]]
    return next((n for n in same if groups[n][0].get("model") == mine.get("model")), (same or list(groups))[0])


def report(groups):
    lines = ["| Project | Setup | Builds | Hidden tests | Time | Cost |", "|---|---|---|---|---|---|"]
    for t in sorted({b["task"] for g in groups.values() for b in g}):
        for n, g in groups.items():
            v = by_task(usable(g)).get(t)
            if v:
                lines.append(f"| {t} | {n} | {len(v)} | {sum(b['passed'] for b in v)} of {sum(b['total'] for b in v)} | {spread([b['final_s'] for b in v], lambda x: f'{x:,.0f} s')} | {spread([b['cost_usd'] for b in v], lambda x: f'${x:.2f}')} |")
    for n, g in groups.items():
        ok = by_task(usable(g)).values(); cost = [mean(c) for c in ([b["cost_usd"] for b in v if b["cost_usd"] is not None] for v in ok) if c]
        lines.append(f"| **All {len(ok)}** | {n} | {sum(map(len, ok))} | {sum(b['passed'] for v in ok for b in v)} of {sum(b['total'] for v in ok for b in v)} | {sum(mean([b['final_s'] for b in v]) for v in ok):,.0f} s | {f'${sum(cost):.2f}' if len(cost) == len(ok) else 'not known'} |")
    lines.append("\nTotals add up the average of each project.\n")
    for n, g in groups.items():
        failed = Counter(f"{b['task']} {t}" for b in usable(g) for t in b["failed"])
        lines.append(f"- **{n}**, failed tests: " + (", ".join(f"{t} ({c}x)" for t, c in failed.most_common()) or "none"))
        used = Counter(h.split(":")[-1].replace("firm-", "") for b in usable(g) for h in set(b.get("helpers") or ()) if h)
        if used:
            lines.append(f"  - worked on it: {', '.join(f'{r} in {c}' for r, c in used.most_common())}. Never used, so not measured: {', '.join(r for r in ROLES if r not in used) or 'nobody'}")
        for b in g:
            if b.get("saw_hidden_tests"):
                lines.append(f"  - NOT COUNTED, it saw the hidden tests: {os.path.basename(b['file'])}")
            elif b["passed"] is None:
                lines.append(f"  - NOT COUNTED, it could not be graded: {os.path.basename(b['file'])}")
            elif b.get("status", "success") != "success":
                lines.append(f"  - ended early ({b['status']}), counted: {os.path.basename(b['file'])}")
    for n in groups:
        base = partner(n, groups)
        if not base:
            continue
        v = verdict(groups[base], groups[n]); lines.append(f"\n**{n} against {base}**, on {', '.join(v['projects']) or 'nothing'}:")
        if not v["enough"]:
            lines.append(f"- No winner can be named: {v['why']}.")
        for m in MEASURES:
            if "difference" in v.get(m, {}):
                d = v[m]["difference"]; size = f"{d:+.2f} per build" if m == "tests failed" else f"{d:+.0%}"
                lines.append(f"- {m}: {size}, {v[m]['result']}" + (f" (chance alone: {v[m]['chance']:.1%})" if v[m]["chance"] else ""))
            elif m in v:
                lines.append(f"- {m}: not known")
    return "\n".join(lines)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("results", nargs="+"); p.add_argument("--json", action="store_true"); a = p.parse_args(); groups = {}
    for x in a.results:
        for n, g in load(x).items():
            if n in groups:
                sys.exit(f"two setups are called {n!r}: name them, as in old=FOLDER new=FOLDER")
            groups[n] = g
    print(json.dumps({n: {"against": partner(n, groups), **verdict(groups[partner(n, groups)], g)} for n, g in groups.items() if partner(n, groups)}, indent=1) if a.json else report(groups))
