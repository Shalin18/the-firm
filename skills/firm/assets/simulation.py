"""Tested building blocks for models that change over time, in plain Python 3.9+, nothing to install. Copy this file into the project.

  path = solve(f, y0, t_end)          anything with rates of change: tanks, motion, reactions, batteries, epidemics
  sim = Sim(seed)                     anything that waits for something: docks, machines, wards, call centers, robots
  network(nodes, links)               anything that flows through links: water, air, heat, simple electrical grids
  spread(start, dx, dt, steps, ...)   anything that spreads along a line: heat, a substance in soil, water or a pipe
  modes(mass, stiffness)              natural frequencies of a structure or machine
  fit, score, converged, replicate, swing, sobol    calibrate, test, and say how sure the result is

Use one consistent set of units, SI if you can: the code cannot see units. It raises ValueError when it can tell that something is
wrong, such as a value that is not a number, a model that blows up or a step it cannot take. It cannot tell a wrong model from a
right one: compare with measurements. Distributions, Monte Carlo and forecasts of a series are in finance.py.
"""
import heapq
import math
import random
from bisect import bisect_right
from collections import deque


def need(ok, message):
    if not ok:
        raise ValueError(message)


def number(v, name, low=-math.inf, high=math.inf):
    need(isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and low <= v <= high, f"{name} is {v}, but must be a number from {low:g} to {high:g}")
    return float(v)


def numbers(values, name):
    need(hasattr(values, "__iter__") and not isinstance(values, (str, dict)), f"{name} must be a list of numbers")
    values = list(values)
    need(values, f"{name} is empty")
    return [number(v, f"{name}, item {i + 1}") for i, v in enumerate(values)]


def linear(a, b):
    """Solves a x = b with row exchange. Refuses a system without one clear answer."""
    n, m = len(b), [list(map(float, row)) + [float(v)] for row, v in zip(a, b)]
    size = [max(map(abs, row[:-1]), default=0) for row in m]
    need(all(s > 0 and math.isfinite(s) for s in size), "The equations have no single answer: a row is empty or not a number")
    for c in range(n):
        p = max(range(c, n), key=lambda r: abs(m[r][c]) / size[r])
        need(abs(m[p][c]) > 1e-13 * size[p], "The equations have no single answer: something is not connected or not fixed")
        m[c], m[p], size[c], size[p] = m[p], m[c], size[p], size[c]
        for r in range(c + 1, n):
            k = m[r][c] / m[c][c]
            if k:
                for j in range(c, n + 1):
                    m[r][j] -= k * m[c][j]
    x = [0.0] * n
    for r in reversed(range(n)):
        x[r] = (m[r][n] - sum(m[r][j] * x[j] for j in range(r + 1, n))) / m[r][r]
    return x


# ---------------------------------------------------------------- rates of change

class Event:
    """Something that happens when when(t, y) crosses zero. direction: 1 only when rising, -1 only when falling, 0 both.
    then(t, y) may return a new state, such as a reversed speed after a bounce. stop=True ends the run there.
    wall=True is for a floor, a full tank or an end stop: the run is refused if the value ever goes past zero in that direction."""

    def __init__(self, name, when, direction=0, stop=False, then=None, wall=False):
        need(not wall or direction in (1, -1), f"{name}: a wall needs a direction, 1 or -1")
        self.name, self.when, self.direction, self.stop, self.then, self.wall = name, when, direction, stop, then, wall


class Path:
    """The result of solve(): t, y, the events as (time, name, state), and at(time) between the steps. It never goes past the end."""

    def __init__(self, t, y):
        self.t, self.y, self._inner, self.events, self.stopped = [t], [y], [], [], None

    def at(self, t):
        need(self.t[0] <= t <= self.t[-1], f"The run covers {self.t[0]:g} to {self.t[-1]:g}, not {t}")
        i = min(bisect_right(self.t, t), len(self.t) - 1)
        a, b = self.t[i - 1], self.t[i]
        if b == a or t == b:
            return list(self.y[i])
        h, s, (stiff, fa, fb) = b - a, (t - a) / (b - a), self._inner[i - 1]
        if stiff:                                                    # rates are wild between stiff steps, so use the method's own curve
            d = 1 / (2 + math.sqrt(2))
            return [p + h * (s * (1 - s) * u + s * (s - 2 * d) * v) / (1 - 2 * d) for p, u, v in zip(self.y[i - 1], fa, fb)]
        return [(1 + 2 * s) * (1 - s) ** 2 * p + s * (1 - s) ** 2 * h * u + s * s * (3 - 2 * s) * q + s * s * (s - 1) * h * v for p, q, u, v in zip(self.y[i - 1], self.y[i], fa, fb)]


_REST = ", as when a ball comes to rest. Say what happens then: stop there, or change the model so that it stays at rest"


def _ulp(t):
    """The smallest difference in time that the computer can tell apart at t."""
    return max(abs(t) * 2.3e-16, 1e-300)


# Dormand and Prince, order 5 with an error estimate of order 4
_C = (1 / 5, 3 / 10, 4 / 5, 8 / 9, 1.0, 1.0)
_A = ((1 / 5,), (3 / 40, 9 / 40), (44 / 45, -56 / 15, 32 / 9), (19372 / 6561, -25360 / 2187, 64448 / 6561, -212 / 729),
      (9017 / 3168, -355 / 33, 46732 / 5247, 49 / 176, -5103 / 18656), (35 / 384, 0, 500 / 1113, 125 / 192, -2187 / 6784, 11 / 84))
_E = (71 / 57600, 0, -71 / 16695, 71 / 1920, -17253 / 339200, 22 / 525, -1 / 40)


def solve(f, y0, t_end, t0=0.0, rtol=1e-6, atol=None, events=(), stiff=False, max_step=None, max_steps=200_000):
    """Follows dy/dt = f(t, y) from t0 to t_end, choosing its own steps. y is a list.

    rtol: allowed error of a step as a share of each state. atol: an amount too small to matter, one number or one for each state.
    Without it, a billionth of the largest value so far is used (1000 times below rtol). Give it when a state is only noise around
    zero, or when the run takes far too long.

    stiff=True is for models in which some things settle thousands of times faster than others, such as control loops or reactions.
    Anything shorter than a step can be missed: a short pulse, a daily dose, an event that crosses zero twice. Set max_step below
    the shortest thing that matters, or make its start and end events."""
    t, y, end = number(t0, "The start"), numbers(y0, "The start state"), number(t_end, "The end")
    need(end > t, "The end must come after the start")
    number(rtol, "rtol", 1e-12, .1)
    n, top = len(y), number(max_step if max_step is not None else end - t, "max_step", 1e-300)
    tol = None if atol is None else numbers(atol if isinstance(atol, (list, tuple)) else [atol] * n, "atol")
    need(tol is None or len(tol) == n and min(tol) > 0, "atol needs one positive number for each state")

    def rate(t, y):
        try:
            r = list(f(t, y))
        except (OverflowError, ZeroDivisionError, TypeError) as e:
            raise ValueError(f"The model fails at t = {t:g}: {e}") from e
        need(all(isinstance(v, (int, float)) for v in r), f"The model returns something that is not a number at t = {t:g}")
        need(len(r) == n, f"The model returns {len(r)} rates for {n} states")
        return r

    def explicit(t, y, k0, h):
        k = [k0]
        for c, row in zip(_C, _A):
            new = [v + h * sum(a * q[i] for a, q in zip(row, k)) for i, v in enumerate(y)]
            k.append(rate(t + c * h, new))
        return new, k[-1], [h * sum(e * q[i] for e, q in zip(_E, k)) for i in range(n)], (False, k0, k[-1])

    def implicit(t, y, k0, h):                                       # Rosenbrock pair of order 2 and 3, after Shampine and Reichelt
        d, dt = 1 / (2 + math.sqrt(2)), 1e-7 * max(h, abs(t) * 1e-6)
        slope, m = [(a - b) / dt for a, b in zip(rate(t + dt, y), k0)], [[0.0] * n for _ in range(n)]
        for j in range(n):
            e = 1e-7 * (max(abs(y[j]), 1e-3 * peak[j], tol[j] / rtol if tol else 0) or abs(k0[j]) * h or max(peak) or 1.0)
            up = rate(t, y[:j] + [y[j] + e] + y[j + 1:])
            for i in range(n):
                m[i][j] = (i == j) - h * d * (up[i] - k0[i]) / e
        ease[:] = [max(1.0, abs(m[i][i])) for i in range(n)]         # rounding fades in a state that settles within the step
        k1 = linear(m, [a + h * d * s for a, s in zip(k0, slope)])
        f1 = rate(t + h / 2, [v + h / 2 * k for v, k in zip(y, k1)])
        k2 = [a + b for a, b in zip(linear(m, [p - q for p, q in zip(f1, k1)]), k1)]
        new = [v + h * k for v, k in zip(y, k2)]
        f2 = rate(t + h, new)
        k3 = linear(m, [c - (6 + math.sqrt(2)) * (b - q) - 2 * (a - p) + h * d * s for c, b, q, a, p, s in zip(f2, k2, f1, k1, k0, slope)])
        return new, f2, [h / 6 * (a - 2 * b + c) for a, b, c in zip(k1, k2, k3)], (True, k1, k2)

    step, order = (implicit, 3) if stiff else (explicit, 5)
    path, k0 = Path(t, y), rate(t, y)
    need(all(map(math.isfinite, k0)), f"The model gives no number at the start: {k0}")
    span, peak = end - t, [abs(v) for v in y]
    tiny = lambda t: max(1e-12 * span, 64 * _ulp(t))

    uneven, ease = [(.6 + .8 * (i * .6180339887 % 1)) * (-1) ** (i * 7 // 3) for i in range(n)], [1.0] * n      # uneven, so that equal states do not hide each other

    def terms(t, y, k):                                              # size of the parts that a rate is made of, even if they cancel out
        try:
            return [abs(a - b) / 1e-7 for a, b in zip(rate(t, [v * (1 + 1e-7 * w) for v, w in zip(y, uneven)]), k)]
        except ValueError:
            return [0.0] * n

    def calm(t, h, new):                                             # does the rate stay much the same in this step?
        later = rate(t + h, y)
        for i in range(n):
            if abs(y[i]) <= 1e-6 * abs(new[i]):
                own = rate(t, y[:i] + [new[i]] + y[i + 1:])[i]
                if not abs(own - k0[i]) * h <= .01 * abs(new[i]):
                    return False
                if k0[i] and not abs(later[i] - k0[i]) <= .01 * abs(k0[i]):
                    return False
        return True

    def norm(err, new, h):
        total, start = 0.0, False
        for i, e in enumerate(err):
            big = max(abs(y[i]), abs(new[i]))
            allowed = tol[i] + rtol * big if tol else rtol * max(big, 1e-3 * peak[i]) + 2e-14 * h * part[i] / ease[i]
            if e and not tol and h <= tiny(t) and abs(y[i]) <= 1e-6 * abs(new[i]) and abs(e) > allowed:
                start = True                                         # growing out of zero: no size to compare with yet, so take a minute step
                continue
            total += (e / allowed) ** 2 if allowed else 0.0 if not e else math.inf
        return math.inf if start and not calm(t, h, new) else math.sqrt(total / n)

    def beyond(e, a, b):
        return a != 0 and (a < 0 <= b and e.direction >= 0 or a > 0 >= b and e.direction <= 0)

    look = lambda t, y: [number(e.when(t, y), f"Event {e.name}") for e in events]
    fast = max((abs(k) / abs(v) for k, v in zip(k0, y) if v), default=0)
    h = min(top, (end - t) / 100, .01 / fast if fast else math.inf)
    h = tiny(t) if not all(y) else max(h, tiny(t))
    watch, often, part = look(t, y), {}, terms(t, y, k0)
    for _ in range(max_steps):
        h = min(h, top, end - t)
        need(h > max(1e-17 * span, 2 * _ulp(t)) or h == end - t, f"The model blows up or jumps near t = {t:g}. Give jumps as events, or try stiff=True")
        try:
            new, k1, err, inner = step(t, y, k0, h)
            size = norm(err, new, h)
        except (ValueError, OverflowError):                         # outside the model's range: try a shorter step
            size = math.inf
        if not (size <= 1 and all(map(math.isfinite, new + k1))):
            h *= max(.2, .9 * size ** (-1 / order)) if math.isfinite(size) and size > 1 else .2
            continue
        after, hits = look(t + h, new), []
        for e, a, b in zip(events, watch, after):
            if beyond(e, a, b):
                low, high = 0.0, h                                   # find the time by repeating the step with other lengths
                for _ in range(60):
                    mid = (low + high) / 2
                    if mid > 0 and (e.when(t + mid, step(t, y, k0, mid)[0]) > 0) == (a > 0):
                        low = mid
                    else:
                        high = mid
                    if high - low <= 1e-13 * max(abs(t), h):
                        break
                hits.append((high, e))
        used, hit = h, []
        if hits:
            used = min(q for q, _ in hits)
            hit = [e for q, e in hits if q - used <= 1e-11 * max(abs(t), h)]      # several may happen at the same moment
            new, k1, _, inner = step(t, y, k0, used)
        path._inner.append(inner)
        t = end if not hit and h == end - t else t + used
        y, k0, peak = new, k1, [max(p, abs(v)) for p, v in zip(peak, new)]
        path.t.append(t), path.y.append(y)
        for e in hit:                                                # the list grows when a jump sets off other events
            path.events.append((t, e.name, list(y)))
            if e.then:
                often[e.name] = often.get(e.name, [])[-4:] + [t]
                gaps = [b - a for a, b in zip(often[e.name], often[e.name][1:])]
                if len(gaps) == 4 and min(gaps) > 0:
                    q = [b / a for a, b in zip(gaps, gaps[1:])]      # a ball at rest: every gap is the same share of the one before
                    left = gaps[3] * q[2] / (1 - q[2]) if q[2] < .98 else math.inf
                    need(max(q) - min(q) > .02 * (1 - q[2]) or left > 1e-4 * span or t + left > end, f"{e.name} happens again and again near t = {t:g}{_REST}")
                before = look(t, y)
                y = numbers(e.then(t, list(y)), f"The state after {e.name}")
                need(len(y) == n, f"{e.name} must return {n} states")
                k0, peak = rate(t, y), [max(p, abs(v)) for p, v in zip(peak, y)]
                path._inner.append(None), path.t.append(t), path.y.append(y)
                hit.extend(q for q, a, b in zip(events, before, look(t, y)) if q not in hit and beyond(q, a, b))
        path.stopped = next((e.name for e in hit if e.stop), None)
        if path.stopped:
            return path
        if hit:                                                      # on which side of zero does each event go on from here?
            now, soon = look(t, y), 1e-9 * h
            ahead = lambda e, a: next((b for f in (1, 1e2, 1e4, 1e6) for b in (e.when(t + f * soon, [v + f * soon * q for v, q in zip(y, k0)]),) if b != a), a)
            ahead = [ahead(e, a) for e, a in zip(events, now)]       # far enough that the computer can see the difference
            side = lambda v: math.copysign(1e-300, v) if v else 0.0
            after = [side(b - a if e.then else b) if e in hit and abs(a) <= 1e-9 * max(abs(w), abs(q)) else a for e, a, b, w, q in zip(events, now, ahead, watch, after)]
        for e, a in zip(events, after):
            need(not e.wall or e in hit or a * e.direction <= 1e-12 * max(map(abs, y)), f"{e.name}: the state went through the wall at t = {t:g}{_REST}")
        watch, part = after, terms(t, y, k0)
        if t >= end:
            return path
        h *= min(5.0, .9 * size ** (-1 / order)) if size > 0 else 5.0
    raise ValueError(f"Stopped at t = {t:g} after {max_steps} steps. If fast parts settle quickly, use stiff=True. If a state is only noise around zero, give atol, the amount too small to matter")


# ---------------------------------------------------------------- waiting and queues

class Sim:
    """A clock on which things happen one after another. A job is a generator: `yield 5` waits 5 time units, `yield station` waits
    for a free place there. Give the place back with station.leave(). Take all random numbers from sim.random: the same seed gives
    the same run."""

    def __init__(self, seed=1):
        self.now, self.random, self._list, self._n, self.stations = 0.0, random.Random(seed), [], 0, []

    def at(self, delay, action, *args):
        self._n += 1
        heapq.heappush(self._list, (self.now + number(delay, "A delay", 0), self._n, action, args))

    def start(self, job, delay=0):
        self.at(delay, self._go, job)

    def _go(self, job):
        try:
            wish = next(job)
        except StopIteration:
            return
        wish._join(job) if isinstance(wish, Station) else self.at(wish, self._go, job)

    def run(self, until, warm_up=0, most=5_000_000):
        """Runs to `until`. What happens in the first `warm_up` time units is left out of the figures."""
        number(until, "until", self.now), number(warm_up, "warm_up", 0, until)
        need(not warm_up or warm_up > self.now, f"The run is already at {self.now:g}: give the warm-up in the first run")
        if warm_up > self.now:
            self._until(warm_up, most)
            for s in self.stations:
                s._reset()
        self._until(until, most)
        for s in self.stations:
            s._count()
        return self

    def _until(self, end, most):
        for _ in range(most):
            if not self._list or self._list[0][0] > end:
                self.now = float(end)
                return
            self.now, _, action, args = heapq.heappop(self._list)
            action(*args)
        raise ValueError(f"More than {most} happenings before {end}: a job may repeat without waiting")


class Station:
    """Docks, machines, beds, chargers: `places` that are used one job at a time each, first come, first served."""

    def __init__(self, sim, name, places=1):
        need(isinstance(places, int) and places > 0, f"{name} needs a whole number of places")
        self.sim, self.name, self.places, self.busy, self.line = sim, name, places, 0, deque()
        sim.stations.append(self)
        self._reset()

    def _reset(self):
        self.waits, self.longest, self._used, self._stood, self._last, self._from = [], len(self.line), 0.0, 0.0, self.sim.now, self.sim.now

    def _count(self):
        d, self._last = self.sim.now - self._last, self.sim.now
        self._used += d * self.busy
        self._stood += d * len(self.line)

    def _join(self, job):
        self._count()
        if self.busy < self.places:
            self.busy += 1
            self.waits.append(0.0)
            self.sim.at(0, self.sim._go, job)
        else:
            self.line.append((self.sim.now, job))
            self.longest = max(self.longest, len(self.line))

    def leave(self):
        need(self.busy > 0, f"{self.name}: nobody is there to leave")
        self._count()
        if self.line:
            since, job = self.line.popleft()
            self.waits.append(self.sim.now - since)
            self.sim.at(0, self.sim._go, job)
        else:
            self.busy -= 1

    def figures(self):
        """Mean wait of those served, mean and longest line, share of places in use, and who is still waiting at the end."""
        time = self.sim.now - self._from
        need(time > 0 and self.waits, f"{self.name}: nobody was served, so there are no figures")
        return {"served": len(self.waits), "mean_wait": sum(self.waits) / len(self.waits), "longest_wait": max(self.waits), "mean_line": self._stood / time,
                "longest_line": self.longest, "in_use": self._used / time / self.places, "still_waiting": len(self.line)}


# ---------------------------------------------------------------- flow through a network

def network(nodes, links, tolerance=1e-9, rounds=200):
    """Steady flow. nodes: {name: {"level": head, pressure or voltage}} where it is fixed, {name: {"demand": flow taken out}} elsewhere
    (negative brings flow in). links: {name: (from, to, resistance, exponent)} with loss = resistance x flow^exponent: exponent 2 for
    turbulent pipes and ducts, 1 for laminar flow and electrical resistance. Returns the levels, the flows, the largest imbalance, and
    "reliable_above": a flow smaller than that, a millionth of the largest one or more, is lost in rounding. Treat it as unknown,
    and also the nodes in "unsure_levels", whose level hangs only on such flows."""
    need(isinstance(nodes, dict) and isinstance(links, dict) and all(isinstance(v, dict) for v in nodes.values()), "Give the nodes and the links as dictionaries")
    need(not any("level" in v and "demand" in v for v in nodes.values()), "A node has either a fixed level or a demand, not both")
    fixed = {k: number(v["level"], f"Level of {k}") for k, v in nodes.items() if "level" in v}
    free = [k for k in nodes if k not in fixed]
    take = {k: number(nodes[k].get("demand"), f"Demand of {k}") for k in free}
    need(fixed, "At least one node needs a fixed level")
    for k, (a, b, r, n) in links.items():
        need(a in nodes and b in nodes and a != b, f"Link {k} must join two different nodes that exist")
        number(r, f"Resistance of {k}", 1e-300), number(n, f"Exponent of {k}", 1, 3)
    reach, grew = set(fixed), True
    while grew:
        more = {y for a, b, _, _ in links.values() for x, y in ((a, b), (b, a)) if x in reach} - reach
        reach, grew = reach | more, bool(more)
    need(len(reach) == len(nodes), f"Not connected to a fixed level: {sorted(set(nodes) - reach, key=str)}")
    place, big = {k: i for i, k in enumerate(free)}, max([abs(v) for v in take.values()] + [0])
    drop = max(fixed.values()) - min(fixed.values())
    if not big and not drop:                                         # equal levels and no demand: nothing flows
        return {"level": {k: next(iter(fixed.values())) for k in nodes}, "flow": {k: 0.0 for k in links}, "imbalance": 0.0, "reliable_above": 0.0, "unsure_levels": []}
    flow = {k: max(big, (drop / r) ** (1 / n)) for k, (_, _, r, n) in links.items()}
    top, level = max(flow.values()), {**{k: next(iter(fixed.values())) for k in nodes}, **fixed}
    for lap in range(rounds):
        # Newton's method on corrections: what each link's flow and each level must change so that losses and balances fit
        gain, change, short = {}, {}, dict(take)
        for k, (a, b, r, n) in links.items():
            q = flow[k] if lap else 0.0
            size = max(abs(flow[k]), 1e-7 * top) ** (n - 1)
            gain[k] = 1 / (r * size * (n if lap else 1))
            change[k] = gain[k] * (level[a] - level[b] - r * q * abs(q) ** (n - 1))
            for x, sign in ((a, 1), (b, -1)):
                if x in short:
                    short[x] += sign * (q + change[k])
            flow[k] = q
        near = {k: {} for k in free}
        for k, (a, b, _, _) in links.items():
            for x, y in ((a, b), (b, a)):
                if x in near:
                    near[x][y] = near[x].get(y, 0.0) + gain[k]
        ask, order = {k: -v for k, v in short.items()}, []
        for x in free:                                               # take the nodes out one by one; only sums of positive numbers
            beside = near.pop(x)
            whole = math.fsum(beside.values())
            for y, g in beside.items():
                if y in near:
                    near[y].pop(x)
                    ask[y] += ask[x] * (g / whole)
                    for z, w in beside.items():
                        if z != y:
                            near[y][z] = near[y].get(z, 0.0) + g / whole * w
            order.append((x, beside, whole))
        move = dict.fromkeys(fixed, 0.0)
        for x, beside, whole in reversed(order):
            move[x] = (ask[x] + sum(g * move[y] for y, g in beside.items())) / whole
        for k, (a, b, _, _) in links.items():
            change[k] += gain[k] * (move[a] - move[b])
        # the true flows are where an energy is smallest: go the whole way, or only as far as that energy still falls
        def climbs(part):
            return math.fsum(d * (r * q * abs(q) ** (n - 1) - level[a] + level[b]) for k, (a, b, r, n) in links.items() for d in (change[k],) for q in (flow[k] + part * d,)) > 0
        part, low, largest = 1.0, 0.0, max(map(abs, change.values()))      # judged before it is shortened
        if lap and climbs(1.0):
            for _ in range(30):
                middle = (low + part) / 2
                low, part = (low, middle) if climbs(middle) else (middle, part)
        for k in links:
            change[k] *= part
            flow[k] += change[k]
        for x in free:
            level[x] += move[x]
        top, high = max(map(abs, flow.values())), max(map(abs, level.values()))
        fits = lambda: all(abs(level[a] - level[b] - r * flow[k] * abs(flow[k]) ** (n - 1)) <= 1e-7 * high for k, (a, b, r, n) in links.items())
        if lap and (largest <= tolerance * top or lap > 80 and largest <= 1e-5 * top and fits()):
            out = {k: -v for k, v in take.items()}
            for k, (a, b, _, _) in links.items():
                for x, sign in ((a, -1), (b, 1)):
                    if x in out:
                        out[x] += sign * flow[k]
            wrong = max([abs(v) for v in out.values()] + [0.0])
            need(wrong <= 1e-3 * top, "The resistances are too far apart for a reliable result")
            least, known, grew = max(1e-6 * top, 10 * largest, 10 * wrong), set(fixed), True
            while grew:                                              # a level is sure if links with a sure flow, or hardly any loss, lead to it
                more = {y for k, (a, b, r, n) in links.items() if abs(flow[k]) >= least or r * least ** n <= 1e-6 * high for x, y in ((a, b), (b, a)) if x in known} - known
                known, grew = known | more, bool(more)
            return {"level": level, "flow": flow, "imbalance": wrong, "reliable_above": least, "unsure_levels": [k for k in free if k not in known]}
    raise ValueError(f"No steady flow found in {rounds} rounds")


# ---------------------------------------------------------------- spreading along a line

def spread(start, dx, dt, steps, diffusivity, speed=0.0, decay=0.0, source=None, left=None, right=None, keep=1):
    """Diffusion with a steady current along a line of equal cells: heat in a wall, a substance in soil, water or a pipe.

    left and right: None is closed (nothing passes), a number is a fixed value at that end. decay: rate of loss per time unit; 0.5 leaves about 61% after one.
    Every step is implicit, so it stays stable and never creates a negative amount, but it smears sharp edges: halve dx and dt with
    converged(). Returns the rows kept every `keep` steps and what crossed each end, so that you can check the balance."""
    u = numbers(start, "The start")
    n = len(u)
    number(dx, "dx", 1e-300), number(dt, "dt", 1e-300), number(diffusivity, "diffusivity", 0), number(speed, "speed"), number(decay, "decay", 0)
    need(n > 1 and isinstance(steps, int) and steps > 0 and isinstance(keep, int) and keep > 0, "Use at least two cells, and whole numbers of steps")
    add = numbers(source, "The source") if source is not None else [0.0] * n
    need(len(add) == n, "The source needs one value for each cell")
    ends = [None if v is None else number(v, "A fixed end") for v in (left, right)]
    d, up, down = diffusivity / dx, max(speed, 0.0), max(-speed, 0.0)      # flux to the right between cells = (d + up) u[i] - (d + down) u[i+1]
    a, c = -(d + up) * dt / dx, -(d + down) * dt / dx
    low, high = [0.0] + [a] * (n - 1), [c] * (n - 1) + [0.0]
    mid = [1 + decay * dt - (a if i < n - 1 else 0) - (c if i > 0 else 0) for i in range(n)]
    if ends[0] is not None:
        mid[0] += (2 * d + down) * dt / dx
    if ends[1] is not None:
        mid[-1] += (2 * d + up) * dt / dx
    rows, passed, lost = [(0.0, list(u))], [0.0, 0.0], 0.0
    for s in range(1, steps + 1):
        r = [v + dt * q for v, q in zip(u, add)]
        if ends[0] is not None:
            r[0] += (2 * d + up) * dt / dx * ends[0]
        if ends[1] is not None:
            r[-1] += (2 * d + down) * dt / dx * ends[1]
        w, g = [0.0] * n, [0.0] * n
        for i in range(n):
            k = mid[i] - (low[i] * w[i - 1] if i else 0)
            w[i], g[i] = high[i] / k, (r[i] - (low[i] * g[i - 1] if i else 0)) / k
        for i in reversed(range(n)):
            u[i] = g[i] - (w[i] * u[i + 1] if i < n - 1 else 0)
        if ends[0] is not None:
            passed[0] += dt * ((2 * d + up) * ends[0] - (2 * d + down) * u[0])
        if ends[1] is not None:
            passed[1] += dt * ((2 * d + up) * u[-1] - (2 * d + down) * ends[1])
        lost += dt * decay * sum(u) * dx
        if s % keep == 0 or s == steps:
            rows.append((s * dt, list(u)))
    need(all(map(math.isfinite, u)), "The result is not a number")
    return {"rows": rows, "in_left": passed[0], "out_right": passed[1], "decayed": lost, "added": sum(add) * dx * dt * steps}


# ---------------------------------------------------------------- vibration

def modes(mass, stiffness):
    """Natural frequencies (cycles per time unit) and shapes, lowest first. mass: one for each point; stiffness: a symmetric table."""
    m, n = numbers(mass, "The masses"), len(mass)
    need(min(m) > 0 and len(stiffness) == n and all(len(r) == n for r in stiffness), "Give a positive mass for each point and a square stiffness table")
    k = [numbers(r, "The stiffness") for r in stiffness]
    big = max(abs(v) for r in k for v in r)
    need(big > 0 and all(abs(k[i][j] - k[j][i]) <= 1e-9 * big for i in range(n) for j in range(i)), "The stiffness table must be symmetric and not empty")
    a, v = [[k[i][j] / math.sqrt(m[i] * m[j]) for j in range(n)] for i in range(n)], [[float(i == j) for j in range(n)] for i in range(n)]
    for _ in range(60):                                              # Jacobi rotations; each link is judged against its own two points
        turned = False
        for p in range(n):
            for q in range(p + 1, n):
                if a[p][q] ** 2 > 1e-32 * abs(a[p][p] * a[q][q]) and abs(a[p][q]) > 1e-290:
                    turned = True
                    w = (a[q][q] - a[p][p]) / (2 * a[p][q])
                    t = math.copysign(1, w) / (abs(w) + math.hypot(w, 1))
                    c = 1 / math.hypot(t, 1)
                    s = t * c
                    for r in range(n):
                        a[r][p], a[r][q] = c * a[r][p] - s * a[r][q], s * a[r][p] + c * a[r][q]
                    for r in range(n):
                        a[p][r], a[q][r] = c * a[p][r] - s * a[q][r], s * a[p][r] + c * a[q][r]
                        v[r][p], v[r][q] = c * v[r][p] - s * v[r][q], s * v[r][p] + c * v[r][q]
                    a[p][q] = a[q][p] = 0.0
        if not turned:
            break
    out = []
    for i in range(n):
        shape = [v[r][i] / math.sqrt(m[r]) for r in range(n)]
        parts = [k[p][q] * shape[p] * shape[q] for p in range(n) for q in range(n)]      # energy of the shape, from the table itself
        whole, energy, peak = sum(map(abs, parts)), math.fsum(parts), max(shape, key=abs)
        share = energy / whole if whole else 0.0
        need(share > -1e-11, "The structure is unstable: its stiffness is negative in one shape")
        need(abs(share) < 2e-16 or share > 1e-11, "The stiffnesses are too far apart for a reliable result. Leave out the stiffest part, or treat it as rigid")
        square = energy / sum(q * x * x for q, x in zip(m, shape)) if share > 1e-11 else 0.0
        out.append((math.sqrt(square) / (2 * math.pi), [x / peak for x in shape]))
    return sorted(out, key=lambda o: o[0])


# ---------------------------------------------------------------- calibrate, test, and say how sure it is

def fit(model, guess, x, y, rounds=200):
    """Finds the parameters p for which model(p, x) comes closest to the measurements (least squares).

    Returns them with their standard errors. Refuses when the data cannot tell the parameters apart. The start matters: try several.
    A good fit proves nothing about new cases. Keep some measurements back and use score() on those."""
    p, x, y = numbers(guess, "The first guess"), list(x), numbers(y, "The measurements")
    n, k = len(y), len(p)
    need(len(x) == n and n > k, "There must be more measurements than parameters, and one x for each")

    start = list(p)

    def values(p):
        try:
            v = [model(p, u) for u in x]
        except (OverflowError, ZeroDivisionError, ValueError):
            return None
        return v if all(isinstance(q, (int, float)) and math.isfinite(q) for q in v) else None

    def miss(p):
        v = values(p)
        r = v and [a - b for a, b in zip(y, v)]
        return r, sum(a * a for a in r) if r else math.inf

    def slopes(p, r):
        out = []
        base = math.sqrt(sum((q - v) ** 2 for q, v in zip(y, r)))    # size of the model's own values
        for j in range(k):
            e, most = 1e-6 * abs(p[j]) or 1e-12, .01 * max(abs(p[j]), abs(start[j])) if start[j] else 1e6
            while True:                                              # a parameter near zero needs a larger step to have any effect
                a, b = (values(p[:j] + [p[j] + s * e] + p[j + 1:]) for s in (1, -1))
                need(a and b, "The model fails close to these parameters")
                effect = math.sqrt(sum((u - v) ** 2 for u, v in zip(a, b)))
                if effect > 1e-7 * base or e >= most:
                    break
                e = min(e * 10, most)
            need(effect > 1e-12 * base, f"Parameter {j + 1} has no effect on the result")
            out.append([(u - v) / (2 * e) for u, v in zip(a, b)])
        size = [math.sqrt(sum(v * v for v in c)) for c in out]
        cols = [[v / s for v in c] for c, s in zip(out, size)]
        return size, [[sum(a * b for a, b in zip(u, v)) for v in cols] for u in cols], [sum(a * b for a, b in zip(u, r)) for u in cols]

    r, s = miss(p)
    need(math.isfinite(s), "The model gives no number at the first guess")
    damp, done = 1e-3, False
    for _ in range(rounds):
        size, a, g = slopes(p, r)
        reach = math.sqrt(sum((q - v) ** 2 for q, v in zip(y, r))) or 1e-300
        for _ in range(40):
            step = linear([[v + damp * (i == j) for j, v in enumerate(row)] for i, row in enumerate(a)], g)
            new = [v + d / z for v, d, z in zip(p, step, size)]
            r2, s2 = miss(new)
            small = all(abs(d) <= 1e-10 * reach for d in step)
            if s2 <= s:
                p, r, s, damp = new, r2, s2, damp / 10
                break
            damp = max(damp, 1e-12) * 10
        else:
            small = True
        if small:
            done = True
            break
    need(done, f"No settled answer after {rounds} rounds. Try another first guess")
    size, a, _ = slopes(p, r)
    var = s / (n - k)
    try:
        inverse = [linear(a, [float(i == j) for i in range(k)])[j] for j in range(k)]
        need(max(inverse) < 1e10, "")
    except ValueError:
        raise ValueError("The measurements cannot tell these parameters apart. Fix one of them, or measure something else") from None
    return {"parameters": p, "errors": [math.sqrt(var * v) / z for v, z in zip(inverse, size)], "spread": math.sqrt(var), "squares": s}


def score(actual, predicted, plain):
    """Compares predictions with measurements that were not used to build the model. `plain` are the predictions of a simple rule,
    such as the last value or the average. skill 0 is no better than that rule, 1 is perfect, below 0 is worse."""
    a, p, q = numbers(actual, "The measurements"), numbers(predicted, "The predictions"), numbers(plain, "The plain rule")
    need(len(a) == len(p) == len(q), "The three lists must have the same length")
    miss, base = [v - u for u, v in zip(a, p)], math.sqrt(sum((v - u) ** 2 for u, v in zip(a, q)) / len(a))
    rms = math.sqrt(sum(v * v for v in miss) / len(a))
    return {"cases": len(a), "bias": sum(miss) / len(a), "typical_error": rms, "largest_error": max(miss, key=abs), "skill": 1 - rms / base if base else None}


def converged(run, step, allowed):
    """Runs run(step), run(step / 2) and run(step / 4). Refuses unless the results close in on one value within `allowed`."""
    number(step, "step", 1e-300), number(allowed, "allowed", 0)
    a, b, c = numbers([run(step), run(step / 2), run(step / 4)], "The results")
    first, second = abs(a - b), abs(b - c)
    if first == second == 0:
        return {"value": c, "error": 0.0, "order": None}
    if max(first, second) <= allowed / 10 and (a - b) * (b - c) <= 0:
        return {"value": c, "error": max(first, second), "order": None}      # already as steady as rounding lets it be
    need((a - b) * (b - c) >= 0 and second < first * .75, f"The result does not settle when the step gets smaller: {a:g}, {b:g}, {c:g}")
    order = math.log2(first / second) if second else None
    error = first if order is None or order > 8 else second / (first / second - 1)      # so fast is luck, not a method
    need(error <= allowed, f"The step is still too large: the error is about {error:.3g}, allowed is {allowed:.3g}")
    return {"value": c, "error": error, "order": order}


def replicate(run, runs=30, seed=1):
    """Repeats a random model with different seeds: run(seed) gives one number. Returns the mean and its 95% range.
    One run of a random model is an anecdote, not a result."""
    need(isinstance(runs, int) and runs >= 10, "Use at least 10 runs")
    v = numbers([run(seed + i) for i in range(runs)], "The results")
    mean, d, z = sum(v) / runs, runs - 1, 1.959964
    sd = math.sqrt(sum((x - mean) ** 2 for x in v) / d)
    half = (z + (z ** 3 + z) / (4 * d) + (5 * z ** 5 + 16 * z ** 3 + 3 * z) / (96 * d * d)) * sd / math.sqrt(runs)
    return {"mean": mean, "low": mean - half, "high": mean + half, "sd": sd, "smallest": min(v), "largest": max(v)}


def _ranges(ranges):
    need(ranges, "Give at least one input with its range")
    for k, (a, b) in ranges.items():
        need(number(a, f"{k}, low") < number(b, f"{k}, high"), f"{k}: the low end must be below the high end")
    return list(ranges)


def swing(model, usual, ranges):
    """Moves one input at a time from the low to the high end of its real range. The largest effect comes first.
    model(inputs) takes a dictionary. Does not see effects that need two inputs at once: use sobol() for those."""
    rows = []
    for k in _ranges(ranges):
        need(k in usual, f"{k} has no usual value")
        low, mid, high = (number(model({**usual, k: v}), f"The result for {k} = {v}") for v in (ranges[k][0], usual[k], ranges[k][1]))
        rows.append({"input": k, "low": low, "usual": mid, "high": high, "effect": max(low, mid, high) - min(low, mid, high)})
    return sorted(rows, key=lambda r: -r["effect"])


def sobol(model, ranges, runs=4000, seed=1):
    """Share of the variation in the result that each input causes, alone and together with others, if all vary evenly over their
    ranges. Needs runs x (inputs + 2) runs of the model. Estimates: with few runs they can fall a little outside 0 to 1."""
    names, rng = _ranges(ranges), random.Random(seed)
    need(isinstance(runs, int) and runs >= 100, "Use at least 100 runs")
    draw = lambda: [rng.uniform(*ranges[k]) for k in names]
    go = lambda v: number(model(dict(zip(names, v))), "A result")
    a, b = [draw() for _ in range(runs)], [draw() for _ in range(runs)]
    fa, fb = [go(v) for v in a], [go(v) for v in b]
    mean = sum(fa + fb) / (2 * runs)
    var = sum((v - mean) ** 2 for v in fa + fb) / (2 * runs)
    need(var > 0, "The result never changes, so no input matters in these ranges")
    out = {}
    for i, k in enumerate(names):
        fc = [go(u[:i] + [w[i]] + u[i + 1:]) for u, w in zip(a, b)]
        out[k] = {"alone": sum((q - mean) * (c - p) for p, q, c in zip(fa, fb, fc)) / runs / var, "with_others": sum((p - c) ** 2 for p, c in zip(fa, fc)) / (2 * runs) / var}
    return out
