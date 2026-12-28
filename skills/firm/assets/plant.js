/* What a working view of a site needs on top of models.js: more equipment, sensors, scaffolds, clouds with a color scale, results at
 * points, and the rules that keep invented detail away from real things. It fits any site with sensors and results: a plant, a
 * building, a mine, a farm. For things that move or change over time, add motion.js.
 *
 *   import { kindOf, freeSpot, reach, scale, worstAt, clearestView, plantParts, cloud } from "./plant.js";
 *
 * Boxes are { x0, y0, z0, x1, y1, z1 } in site metres: x east, y north, z up. Nothing here calculates a result.
 */
const range = (n) => Array.from({ length: n }, (_, i) => i), clamp = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v));

// ------------------------------------------------------------------ rules, without any drawing

const WORDS = { rack: ["pipe rack", "piperack"], exchanger: ["exchanger", "cooler", "condenser"], compressor: ["compressor", "blower"], pump: ["pump"], column: ["column", "tower", "stripper", "absorber"], vessel: ["vessel", "separator", "drum", "tank"] };
const NOT = ["building", "house", "shelter", "room", "cabin", "panel", "platform", "foundation", "wall", "pit"];
const FITS = { column: ({ wide, high }) => high >= 1.5 * wide && wide >= .8, rack: ({ long, wide, high }) => long > 2 * wide && high >= 1.5, any: ({ long, high }) => high <= 2 * long };
/** The shape that an item's stated type or name allows, or null for a clean box. "Pump house" is no pump, and odd sizes stay boxes.
 *  `more` adds the words of your own field, such as { conveyor: ["conveyor", "belt"], robot: ["agv", "robot"] }; they are tried first. */
export function kindOf(item, more = {}) {
  const name = ` ${String(item.type ?? item.name ?? "").toLowerCase()} `, sides = [item.x1 - item.x0, item.y1 - item.y0], size = { long: Math.max(...sides), wide: Math.min(...sides), high: item.z1 - item.z0 };
  const has = (words) => words.some((w) => new RegExp(`[^a-z]${w}s?[^a-z]`).test(name)), first = (list) => Object.keys(list).find((k) => has(list[k])) ?? null;
  if (!Object.values(size).every((v) => v > 0)) return null;
  const own = first(more); if (own) return own;
  if (has(NOT) || Math.min(...Object.values(size)) < .4) return null;
  let kind = first(WORDS); if (kind === "vessel" && size.high > 1.5 * size.long) kind = "column";
  return kind && (FITS[kind] ?? FITS.any)(size) ? kind : null;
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

/** One color from light to dark in clear steps, for gas, heat, load, noise or waiting time. A value that is not a number gets no color.
 *  `tones` are red, green and blue from light to dark; give your product's own. */
export function scale({ min = 0, max = 100, steps = 10, unit = "%", limit = null, title = "", tones = [[238, 226, 203], [196, 128, 84], [92, 42, 58]] } = {}) {
  if (!(max > min) || !(steps >= 1)) throw new Error("A scale needs a max above its min, and at least one step");
  const color = (i) => { const place = i * (tones.length - 1) / Math.max(1, steps - 1), low = Math.min(tones.length - 2, Math.trunc(place)), part = place - low; return [0, 1, 2].map((c) => Math.round((1 - part) * tones[low][c] + part * tones[low + 1][c])); };
  const band = (v) => Number.isFinite(v) ? clamp(Math.floor((v - min) / (max - min) * steps), 0, steps - 1) : null;
  const at = (v) => clamp((v - min) / (max - min)) * 100;
  /** The legend, with the limit marked, as an element. */
  function legend() {
    const el = (tag, css, ...kids) => { const e = document.createElement(tag); e.style.cssText = css; e.append(...kids); return e; };
    const bar = el("div", "position:relative;display:flex;height:14px", ...range(steps).map((i) => el("i", `flex:1;background:rgb(${color(i)})`)));
    if (limit !== null) bar.append(el("b", `position:absolute;top:-3px;bottom:-3px;width:2px;background:#16181d;left:${at(limit)}%`));
    return el("div", "min-width:190px", el("strong", "display:block;margin-bottom:6px", title ? `${title}, ${unit}` : unit), bar, el("div", "display:flex;justify-content:space-between;gap:16px", el("span", "", min === 0 ? "0" : `${min} or less`), el("span", "", `${max} or more`)), ...(limit === null ? [] : [el("span", "", `Line: limit ${limit} ${unit}`)]));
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
    const wide = [b.x1 - b.x0, b.y1 - b.y0], bays = [Math.ceil(wide[0] / 2.5), Math.ceil(wide[1] / 1.5)], tube = .028, steel = [], boards = [], lift = 2;
    const at = (i, j, z) => [b.x0 + tube + (wide[0] - 2 * tube) * i / bays[0], b.y0 + tube + (wide[1] - 2 * tube) * j / bays[1], z], add = (from, to) => { if (clear(from, to, tube)) steel.push(pipe(from, to, tube, 8)); };
    for (const i of range(bays[0] + 1)) for (const j of range(bays[1] + 1)) add(at(i, j, b.z0), at(i, j, b.z1));
    for (const n of range(Math.max(1, Math.floor((b.z1 - b.z0) / lift)))) {
      const z = Math.min(b.z0 + (n + 1) * lift, b.z1 - tube);
      for (const j of range(bays[1] + 1)) add(at(0, j, z), at(bays[0], j, z)); for (const i of range(bays[0] + 1)) add(at(i, 0, z), at(i, bays[1], z));
      if (z > b.z1 - 1) continue;                                                  // boards only where a person can stand
      const rows = Math.max(1, Math.floor(wide[1] / .3)); for (const k of range(rows)) { const y = b.y0 + wide[1] * (k + .5) / rows, from = [b.x0 + .02, y, z + .06], to = [b.x1 - .02, y, z + .06]; if (clear(from, to, .15)) boards.push(block(from[0], y - .13, z + .04, to[0], y + .13, z + .08)); }
    }
    add(at(0, 0, b.z0), at(1, 0, Math.min(b.z1, b.z0 + lift)));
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

/** A cloud along a calculated path: [{ x, y, z, radius, value, t }]. It is a row of open cones, one for each step of the path. It
 *  ends where the calculation ends and leaves a gap where a value is missing. until(t) shows the part that has arrived by then. */
export function cloud(THREE, path, colors, { sides = 20, clear = .7, faint = .35 } = {}) {
  if (path.length < 2) throw new Error("A cloud needs at least two points");
  const place = [], paint = [], order = [], arrived = [], tint = new THREE.Color();
  for (const [i, end] of path.entries()) {
    const start = path[i - 1]; if (!start || ![start, end].every((q) => ["x", "y", "z", "radius", "value"].every((k) => Number.isFinite(q[k])))) continue;
    const step = colors.band((start.value + end.value) / 2); if (step === null) continue;
    const a = new THREE.Vector3(start.x, start.z, -start.y), way = new THREE.Vector3(end.x, end.z, -end.y).sub(a), length = way.length(); if (!length) continue;
    const cone = new THREE.CylinderGeometry(end.radius, start.radius, length, sides, 1, true).rotateX(Math.PI / 2).lookAt(way).translate(...a.addScaledVector(way, .5).toArray());
    const spots = cone.attributes.position, first = place.length / 3; tint.setStyle(`rgb(${colors.color(step)})`);
    for (const k of range(spots.count)) { place.push(spots.getX(k), Math.max(.03, spots.getY(k)), spots.getZ(k)); paint.push(tint.r, tint.g, tint.b, faint + (clear - faint) * step / Math.max(1, colors.steps - 1)); }
    for (const k of cone.index.array) order.push(first + k);
    arrived.push({ t: end.t ?? 0, count: order.length }); cone.dispose();
  }
  const g = new THREE.BufferGeometry().setIndex(order); g.setAttribute("position", new THREE.Float32BufferAttribute(place, 3)); g.setAttribute("color", new THREE.Float32BufferAttribute(paint, 4));
  const mesh = new THREE.Mesh(g, new THREE.MeshBasicMaterial({ vertexColors: true, transparent: true, side: THREE.DoubleSide, depthWrite: false, toneMapped: false })); mesh.renderOrder = 3;
  return { mesh, until(t) { g.setDrawRange(0, arrived.reduce((n, s) => s.t <= t ? s.count : n, 0)); }, dispose() { mesh.removeFromParent(); mesh.material.dispose(); g.dispose(); } };
}
