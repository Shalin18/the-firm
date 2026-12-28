"""Makes the data in motion-example.html: five robots bring pallets to one or two docks. Invented numbers.
python3 motion-example.py write   puts the data into the page; without `write` it prints the figures."""
import json
import math
import os
import re
import sys

from simulation import Sim, Station, replicate

ROBOTS, SPEED, HOUR = 5, 1.4, 3600                                 # metres per second
DOCKS, BAYS, AISLES = [(22, 1.2), (17, 1.2)], [(14, 3.2), (11.5, 3.2), (9, 3.2), (6.5, 3.2), (4, 3.2)], [9.6, 13.6, 17.6]


def warehouse(docks, seed, until):
    sim = Sim(seed)
    dock, free_docks, free_bays, tracks, done = Station(sim, "docks", docks), DOCKS[:docks], list(BAYS), [[] for _ in range(ROBOTS)], []

    def robot(i):
        place, log = [6 + 4 * i, AISLES[i % 3]], tracks[i]

        def say(state):
            log.append([round(sim.now, 2), round(place[0], 2), round(place[1], 2), state])

        def drive(state, *stops):
            for stop in stops:
                far = math.dist(place, stop)
                if far:
                    say(state)
                    yield far / SPEED
                    place[:] = stop
        while True:
            say("loading")
            yield 25 + 20 * sim.random.random()
            bay = free_bays.pop(0)
            yield from drive("full", (2, place[1]), (2, 5), (bay[0], 5), bay)
            say("waiting")
            yield dock
            gate = free_docks.pop(0)
            free_bays.append(bay)
            free_bays.sort(reverse=True)
            yield from drive("full", (bay[0], 5), (gate[0], 5), gate)
            say("unloading")
            yield 35 + 30 * sim.random.random()
            done.append(sim.now)
            level = 1.2 if gate == DOCKS[0] else 3.2
            yield from drive("empty", (gate[0], level), (gate[0] + 3, level))
            free_docks.append(gate)
            free_docks.sort(reverse=True)
            dock.leave()
            aisle = sim.random.choice(AISLES)
            yield from drive("empty", (27, level), (27, aisle), (round(6 + 16 * sim.random.random(), 1), aisle))
    for i in range(ROBOTS):
        sim.start(robot(i), i * 4)
    sim.run(until, warm_up=min(600, until / 4))
    return tracks, dock.figures(), sum(t > until / 4 for t in done) / (until * .75) * HOUR


def crowding(tracks, until, cell=2, columns=15, rows=10):
    """Robot seconds spent in each square, from the same tracks that are drawn. None where nobody was."""
    out = [0.0] * (columns * rows)
    for log in tracks:
        for a, b in zip(log, log[1:] + [None]):
            end = b or [until, *a[1:]]
            for k in range(20):
                f = (k + .5) / 20
                x, y = a[1] + (end[1] - a[1]) * f, a[2] + (end[2] - a[2]) * f
                out[int(y // cell) * columns + int(x // cell)] += (end[0] - a[0]) / 20
    return [round(v, 1) if v else None for v in out]


def cut(log, end):
    """The track up to `end`, with the place where the robot is at that moment."""
    kept = [p for p in log if p[0] <= end]
    a, b = kept[-1], log[len(kept)] if len(kept) < len(log) else None
    f = (end - a[0]) / (b[0] - a[0]) if b else 0
    return kept + [[end, *(round(a[k] + ((b[k] if b else a[k]) - a[k]) * f, 2) for k in (1, 2)), a[3]]]


def data(shown=600):
    out = {}
    for docks in (1, 2):
        runs = {name: replicate(lambda seed: warehouse(docks, seed, 4 * HOUR)[pick] if pick == 2 else warehouse(docks, seed, 4 * HOUR)[1]["mean_wait"], 12) for name, pick in (("pallets", 2), ("wait", 1))}
        tracks = [cut(log, shown) for log in warehouse(docks, 3, shown + 300)[0]]
        out[docks] = {"tracks": tracks, "field": crowding(tracks, shown), **{k: [round(v[p], 1) for p in ("mean", "low", "high")] for k, v in runs.items()}}
    return out


if __name__ == "__main__":
    made = json.dumps(data(), separators=(",", ":"))
    if sys.argv[1:] == ["write"]:
        page = os.path.join(os.path.dirname(os.path.abspath(__file__)), "motion-example.html")
        with open(page, encoding="utf-8") as f:
            text = f.read()
        with open(page, "w", encoding="utf-8") as f:
            f.write(re.sub(r'(<script type="application/json" id="data">).*?(</script>)', lambda m: m[1] + made + m[2], text, flags=re.S))
    else:
        print({k: (v["pallets"], v["wait"]) for k, v in json.loads(made).items()})
