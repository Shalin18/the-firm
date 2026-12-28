/* What a working plant view needs on top of models.js: more equipment, detectors, scaffolds, clouds with a color scale,
 * results at points, and the rules that keep invented detail away from real things. Use it for any site with sensors and results.
 *
 *   import { kindOf, freeSpot, reach, scale, worstAt, clearestView, plantParts, cloud } from "./plant.js";
 *
 * Boxes are { x0, y0, z0, x1, y1, z1 } in site metres: x east, y north, z up. Nothing here calculates a result.
 */
const range = (n) => Array.from({ length: n }, (_, i) => i), clamp = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v));

// ------------------------------------------------------------------ rules, without any drawing

const KINDS = [[/pipe ?rack/i, "rack"], [/exchanger|cooler/i, "exchanger"], [/compressor/i, "compressor"], [/pump/i, "pump"], [/column|tower|stripper|absorber/i, "column"], [/separator|vessel|drum/i, "vessel"]];
const PLAIN = /building|house|shelter|room|cabin|panel|platform|foundation|pit\b|wall/i;
/** The shape that an item's stated type or name allows, or null for a clean box. "Pump house" is no pump, and odd sizes stay boxes. */
export function kindOf(item) {
  const name = String(item.type ?? item.name ?? ""), a = item.x1 - item.x0, b = item.y1 - item.y0, long = Math.max(a, b), wide = Math.min(a, b), high = item.z1 - item.z0;
  if (!name || PLAIN.test(name) || !(Math.min(long, wide, high) >= .4)) return null;
  const kind = KINDS.find(([test]) => test.test(name))?.[1] ?? null;
  if (kind === "column" || (kind === "vessel" && high > 1.5 * long)) return high >= 1.5 * wide && wide >= .8 ? "column" : null;
  if (kind === "rack") return long > 2 * wide && high >= 1.5 ? kind : null;
  return kind && high <= 2 * long ? kind : null;
}

/** Distance from a point to the line between a and b. */
export function reach(p, a, b) {
  const d = b.map((v, i) => v - a[i]), w = p.map((v, i) => v - a[i]), l = d.reduce((s, v) => s + v * v, 0), t = l ? clamp(d.reduce((s, v, i) => s + v * w[i], 0) / l) : 0;
  return Math.hypot(...w.map((v, i) => v - t * d[i]));
}

/** The free ground nearest to the middle for something illustrative of w by d metres, or null. `keep` are points, such as sensors
 *  and leak points, that stay clear by `gap`. Give null no replacement: a full site gets no invented structure. */
export function freeSpot(extent, items, keep, w, d, gap = .8) {
  const step = Math.max(.5, (extent.x1 - extent.x0) / 80, (extent.y1 - extent.y0) / 80), mx = (extent.x0 + extent.x1 - w) / 2, my = (extent.y0 + extent.y1 - d) / 2;
  const taken = [...items, ...keep.map(([x, y]) => ({ x0: x, y0: y, x1: x, y1: y }))]; let best = null, far = Infinity;
  for (let x = extent.x0; x + w <= extent.x1 + 1e-9; x += step) for (let y = extent.y0; y + d <= extent.y1 + 1e-9; y += step) {
    const away = Math.hypot(x - mx, y - my);
    if (away < far && !taken.some((t) => t.x0 - gap < x + w && t.x1 + gap > x && t.y0 - gap < y + d && t.y1 + gap > y)) { best = { x0: x, y0: y, x1: x + w, y1: y + d }; far = away; }
  }
  return best;
}

/** One color from light to dark in clear steps, for gas, heat or load. A value that is not a number gets no color. */
export function scale({ min = 0, max = 100, steps = 10, unit = "%", limit = null, title = "" } = {}) {
  const stops = [[191, 217, 242], [91, 155, 216], [30, 76, 122]];
  const color = (i) => { const f = i / (steps - 1) * 2, k = Math.min(1, Math.floor(f)); return stops[k].map((c, j) => Math.round(c + (stops[k + 1][j] - c) * (f - k))); };
  const band = (v) => Number.isFinite(v) ? clamp(Math.floor((v - min) / (max - min) * steps), 0, steps - 1) : null;
  const at = (v) => clamp((v - min) / (max - min)) * 100;
  /** The legend, with the limit marked, as an element. */
  function legend() {
    const el = (tag, css, ...kids) => { const e = document.createElement(tag); e.style.cssText = css; e.append(...kids); return e; };
    const bar = el("div", "position:relative;display:flex;height:14px", ...range(steps).map((i) => el("i", `flex:1;background:rgb(${color(i)})`)));
    if (limit !== null) bar.append(el("b", `position:absolute;top:-3px;bottom:-3px;width:2px;background:#16181d;left:${at(limit)}%`));
    return el("div", "min-width:190px", el("strong", "display:block;margin-bottom:6px", title ? `${title}, ${unit}` : unit), bar, el("div", "display:flex;justify-content:space-between;gap:16px", el("span", "", `${min}`), el("span", "", `${max} or more`)), ...(limit === null ? [] : [el("span", "", `Line: limit ${limit} ${unit}`)]));
  }
  return { band, color, css: (v) => { const b = band(v); return b === null ? null : `rgb(${color(b)})`; }, legend, steps, limit };
}

/** One mark for each place, with the worst result of all cases that share it. `order` goes from worst to best. Unknown results are an error, never "fine". */
export function worstAt(cases, order) {
  const places = new Map();
  for (const c of cases) {
    const rank = order.indexOf(c.result); if (rank < 0) throw new Error(`Unknown result: ${c.result}`);
    const key = [c.x, c.y, c.z].map((v) => { if (!Number.isFinite(v)) throw new Error(`${c.id ?? "A case"} has no position`); return v.toFixed(2); }).join(), p = places.get(key);
    if (!p) places.set(key, { ...c, rank, cases: [c] }); else { p.cases.push(c); if (rank < p.rank) places.set(key, { ...c, rank, cases: p.cases }); }
  }
  const marks = [...places.values()].sort((a, b) => a.rank - b.rank);
  return { marks, counts: Object.fromEntries(order.map((r) => [r, marks.filter((m) => m.result === r).length])) };
}

/** The direction from which the fewest of these points stand behind an item: { from, above } in degrees for view.fit(). */
export function clearestView(points, items, { from = 200, above = 35 } = {}) {
  const behind = (p, d, b) => { let lo = 1e-6, hi = Infinity; for (const [i, k] of ["x", "y", "z"].entries()) { const a = b[k + 0], c = b[k + 1]; if (Math.abs(d[i]) < 1e-9) { if (p[i] < a || p[i] > c) return false; } else { const t = [(a - p[i]) / d[i], (c - p[i]) / d[i]].sort((x, y) => x - y); lo = Math.max(lo, t[0]); hi = Math.min(hi, t[1]); } } return lo < hi; };
  let best = null, least = Infinity;
  for (const high of [above, above + 18]) for (const turn of [0, -40, 40, -80, 80, 130, -130, 180]) {
    const a = (from + turn) * Math.PI / 180, e = high * Math.PI / 180, d = [Math.sin(a) * Math.cos(e), Math.cos(a) * Math.cos(e), Math.sin(e)];
    const cost = points.filter((p) => items.some((b) => behind(p, d, b))).length + (Math.abs(turn) / 180 + (high - above) / 36) * .4;
    if (cost < least) { least = cost; best = { from: (from + turn + 360) % 360, above: high }; }
  }
  return best;
}

// ------------------------------------------------------------------ parts. `p` is parts(THREE) from models.js

export function plantParts(THREE, p) {
  const { pipe, beam, block, ball } = p;

  /** Shrinks and moves a finished part so that nothing leaves the item's own box. Never enlarges. */
  function fitInside(part, b) {
    const list = Object.values(part).flat().map((g) => g.geometry ?? g); if (!list.length) return part;
    const all = new THREE.Box3(), one = new THREE.Box3();
    for (const g of list) { g.computeBoundingBox(); all.union(one.copy(g.boundingBox)); }
    const lo = [b.x0, b.z0, -b.y1], hi = [b.x1, b.z1, -b.y0], s = [], t = [];
    ["x", "y", "z"].forEach((k, i) => { s[i] = Math.min(1, (hi[i] - lo[i]) / (all.max[k] - all.min[k])); const a = all.min[k] * s[i]; t[i] = clamp(a, lo[i], hi[i] - (all.max[k] - all.min[k]) * s[i]) - a; });
    const m = new THREE.Matrix4().makeScale(...s).setPosition(...t); for (const g of list) g.applyMatrix4(m);
    return part;
  }

  /** Builds along x at the origin, then turns and moves the part to the middle of the item's box. */
  function stand(part, b) {
    const north = b.y1 - b.y0 > b.x1 - b.x0, m = new THREE.Matrix4().makeTranslation((b.x0 + b.x1) / 2, b.z0, -(b.y0 + b.y1) / 2); if (north) m.multiply(new THREE.Matrix4().makeRotationY(Math.PI / 2));
    for (const g of Object.values(part).flat()) (g.geometry ?? g).applyMatrix4(m);
    return fitInside(part, b);
  }

  /** Shell and tube exchanger: a long vessel with a bolted end cover. */
  function exchanger(b) {
    const L = Math.max(b.x1 - b.x0, b.y1 - b.y0), W = Math.min(b.x1 - b.x0, b.y1 - b.y0), H = b.z1 - b.z0, r = Math.min(W * .4, H * .32), z = H - r - .35, v = p.vessel({ x: 0, y: 0, z, length: L - .1, radius: r }), end = -L / 2 + r * .5 + .15;
    v.body.push(pipe([end, 0, z], [end + .1, 0, z], r * 1.14, 32), pipe([end + .16, 0, z], [end + .26, 0, z], r * 1.14, 32));
    return stand(v, b);
  }

  /** Motor, coupling and a casing with two flanged nozzles on one skid. */
  function compressor(b) {
    const L = Math.max(b.x1 - b.x0, b.y1 - b.y0), W = Math.min(b.x1 - b.x0, b.y1 - b.y0), H = b.z1 - b.z0, rc = Math.min(W * .32, H * .3), rm = rc * .72, z = .35 + rc, steel = [], body = [];
    for (const w of [-1, 1]) steel.push(beam([-L / 2, w * (W / 2 - .1), .12], [L / 2, w * (W / 2 - .1), .12], .2, .24)); for (const u of range(4)) steel.push(beam([-L / 2 + .1 + u * (L - .2) / 3, -W / 2, .12], [-L / 2 + .1 + u * (L - .2) / 3, W / 2, .12], .2, .2));
    body.push(block(-L * .46, -rm * .8, .2, -L * .08, rm * .8, z - rm * .5), pipe([-L * .46, 0, z], [-L * .08, 0, z], rm, 28), ...range(7).map((i) => pipe([-L * (.43 - i * .05), 0, z], [-L * (.42 - i * .05), 0, z], rm * 1.08, 28)));
    steel.push(pipe([-L * .08, 0, z], [L * .1, 0, z], rm * .22, 14), pipe([-L * .02, 0, z], [L * .04, 0, z], rm * .5, 20));
    body.push(block(L * .12, -rc * .7, .2, L * .42, rc * .7, z), pipe([L * .1, 0, z], [L * .44, 0, z], rc, 32), pipe([L * .12, 0, z], [L * .15, 0, z], rc * 1.1, 32), pipe([L * .39, 0, z], [L * .42, 0, z], rc * 1.1, 32));
    for (const u of [.2, .34]) steel.push(...p.nozzle([L * u, 0, z + rc * .8], [L * u, 0, H], rc * .24));
    return stand({ body, steel }, b);
  }

  /** A sensor head at its real position. The post stands `side` metres away, towards the compass direction `post`, and is illustrative. */
  function detector({ x, y, z, post = 270, side = .32, ground = 0 }) {
    const a = post * Math.PI / 180, q = [x + side * Math.sin(a), y + side * Math.cos(a)];
    return { head: [pipe([x, y, z], [x, y, z + .32], .16, 18), pipe([x, y, z - .2], [x, y, z], .09, 14)], steel: [beam([x, y, z + .12], [...q, z + .12], .07), pipe([...q, ground], [...q, z + .3], .045, 10), block(q[0] - .17, q[1] - .17, ground, q[0] + .17, q[1] + .17, ground + .03)] };
  }

  /** Tubes and boards inside the box of a scaffold, so that nobody takes it for equipment. */
  function scaffold(b, clear = () => true) {
    const r = .03, nx = Math.max(1, Math.round((b.x1 - b.x0) / 2)), ny = Math.max(1, Math.round((b.y1 - b.y0) / 1.5)), X = range(nx + 1).map((i) => b.x0 + r + (b.x1 - b.x0 - 2 * r) * i / nx), Y = range(ny + 1).map((i) => b.y0 + r + (b.y1 - b.y0 - 2 * r) * i / ny), steel = [], boards = [];
    const bar = (a, c) => { if (clear(a, c, r)) steel.push(pipe(a, c, r, 8)); };
    for (const x of X) for (const y of Y) bar([x, y, b.z0], [x, y, b.z1]);
    for (let z = b.z0 + 2; z <= b.z1 + .01; z += 2) {
      const h = Math.min(z, b.z1 - r); for (const y of Y) bar([X[0], y, h], [X.at(-1), y, h]); for (const x of X) bar([x, Y[0], h], [x, Y.at(-1), h]);
      if (h + .1 < b.z1 - .8) for (let y = b.y0 + .14; y < b.y1 - .1; y += .26) if (clear([X[0], y, h + .07], [X.at(-1), y, h + .07], .12)) boards.push(block(X[0], y - .11, h + .05, X.at(-1), y + .11, h + .09));
    }
    for (const y of [Y[0], Y.at(-1)]) bar([X[0], y, b.z0], [X[1], y, Math.min(b.z1, b.z0 + 2)]);
    return fitInside({ steel, boards }, b);
  }

  /** Frame and stacked pipes inside the box of a congested area. `clear(a, b, radius)` refuses whatever comes too near a real point. */
  function pipeModule(b, clear = () => true, materials = ["process", "gas", "process", "water"]) {
    const north = b.y1 - b.y0 > b.x1 - b.x0, L = Math.max(b.x1 - b.x0, b.y1 - b.y0), W = Math.min(b.x1 - b.x0, b.y1 - b.y0), H = b.z1 - b.z0, at = (u, w, z) => north ? [b.x0 + w, b.y0 + u, b.z0 + z] : [b.x0 + u, b.y0 + w, b.z0 + z], steel = [], pipes = [], n = Math.max(1, Math.round(L / 3.2)), e = .12;
    const post = (a, c, w = .2) => { if (clear(a, c, w * .7)) steel.push(beam(a, c, w)); }, tiers = [H * .12, H * .5, H * .88];
    for (const i of range(n + 1)) { const u = e + (L - 2 * e) * i / n; for (const w of [e, W - e]) post(at(u, w, 0), at(u, w, H)); for (const z of tiers.slice(1)) post(at(u, e, z), at(u, W - e, z), .16); }
    for (const w of [e, W - e]) for (const z of tiers.slice(1)) post(at(0, w, z), at(L, w, z), .16);
    const m = Math.max(2, Math.floor(W / .8)), spot = (j) => .5 + (W - 1) * j / (m - 1), run = (path, r, material) => { if (path.every((q, i) => !i || clear(path[i - 1], q, r))) path.forEach((q, i) => { if (i) pipes.push({ material, geometry: pipe(path[i - 1], q, r, 12) }); if (i && i < path.length - 1) pipes.push({ material, geometry: ball(q, r) }); }); };
    tiers.forEach((z, t) => { for (const j of range(m)) { const r = [.07, .13, .1][(j + t) % 3]; if (z + .1 + 2 * r < H + .01) run([at(.02, spot(j), z + .1 + r), at(L - .02, spot(j), z + .1 + r)], r, materials[(j + t) % materials.length]); } });
    for (const i of range(Math.floor(L / 1.1))) { const u = .7 + i * 1.1, a = spot(i % m), c = spot((i * 2 + 1) % m), z = H * (i % 2 ? .3 : .68), low = tiers[i % 2 ? 0 : 1] + .2, high = tiers[i % 2 ? 1 : 2]; if (Math.abs(a - c) > .3 && u < L - .3) run([at(u, a, low), at(u, a, z), at(u, c, z), at(u, c, high)], .055, materials[i % materials.length]); }
    return fitInside({ steel, pipes }, b);
  }
  return { exchanger, compressor, detector, scaffold, pipeModule, fitInside, stand };
}

/** A cloud along a calculated path: [{ x, y, z, radius, value, t }]. It ends where the calculation ends and breaks where a value is missing.
 *  until(t) shows the part that has arrived by then. */
export function cloud(THREE, path, colors, { sides = 20, opacity = [.34, .64] } = {}) {
  const at = path.map((q) => new THREE.Vector3(q.x, q.z, -q.y)), rings = [], pos = [], col = [], idx = [], times = [], side = new THREE.Vector3(), up = new THREE.Vector3(), dir = new THREE.Vector3(), q = new THREE.Vector3(), c = new THREE.Color();
  if (path.length < 2) throw new Error("A cloud needs at least two points");
  at.forEach((o, i) => {
    dir.copy(at[Math.min(i + 1, at.length - 1)]).sub(at[Math.max(i - 1, 0)]).normalize(); side.set(-dir.z, 0, dir.x); if (side.lengthSq() < 1e-6) side.set(1, 0, 0); side.normalize(); up.crossVectors(dir, side);
    rings.push(range(sides + 1).map((k) => { const a = k / sides * Math.PI * 2; q.copy(o).addScaledVector(side, Math.cos(a) * path[i].radius).addScaledVector(up, Math.sin(a) * path[i].radius); return [q.x, Math.max(.02, q.y), q.z]; }).flat());
  });
  for (let i = 1; i < path.length; i++) {
    const band = colors.band((path[i - 1].value + path[i].value) / 2); if (band === null) continue;
    const [r, g, b] = colors.color(band), n = pos.length / 3; c.setRGB(r / 255, g / 255, b / 255, THREE.SRGBColorSpace); pos.push(...rings[i - 1], ...rings[i]);
    for (let k = 0; k < 2 * (sides + 1); k++) col.push(c.r, c.g, c.b, opacity[0] + (opacity[1] - opacity[0]) * band / (colors.steps - 1));
    for (let k = 0; k < sides; k++) { const a = n + k, d = a + sides + 1; idx.push(a, d, a + 1, a + 1, d, d + 1); } times.push(path[i].t ?? 0);
  }
  const g = new THREE.BufferGeometry(); g.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3)); g.setAttribute("color", new THREE.Float32BufferAttribute(col, 4)); g.setIndex(idx);
  const mesh = new THREE.Mesh(g, new THREE.MeshBasicMaterial({ vertexColors: true, transparent: true, depthWrite: false, side: THREE.DoubleSide, toneMapped: false })); mesh.renderOrder = 4;
  return { mesh, until(t) { g.setDrawRange(0, times.filter((v) => v <= t).length * sides * 6); }, dispose() { g.dispose(); mesh.material.dispose(); mesh.removeFromParent(); } };
}
