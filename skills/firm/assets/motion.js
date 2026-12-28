/* Views of things that move or change over time: vehicles, robots, people, loads, floors that fill up, wind, flow, bending.
 * They play back results that were calculated or measured elsewhere, and never add any.
 *
 *   import { track, movers, field, arrows, bend, clock } from "./motion.js";
 *
 * Positions are site metres as in models.js: x east, y north, z up. Times are in the unit of your data.
 */
const range = (n) => Array.from({ length: n }, (_, i) => i), good = (...v) => v.every(Number.isFinite);

/** Positions over time: [{ t, x, y, z?, state?, value? }] in the order of time. at(t) gives the place between two points and the
 *  state of the earlier one. It returns null before the first point, after the last, and inside a gap longer than `gap`: unknown
 *  stays unknown. `heading` is degrees from north; it follows the movement, and is kept while standing still. */
export function track(points, { gap = Infinity } = {}) {
  if (!points.length) throw new Error("A track needs at least one point");
  points.forEach((p, i) => { if (!good(p.t, p.x, p.y, p.z ?? 0)) throw new Error(`Point ${i + 1} has no time or position`); if (i && p.t < points[i - 1].t) throw new Error(`Point ${i + 1} goes back in time`); });
  if (points.some((p) => p.z == null) && points.some((p) => p.z != null)) throw new Error("Give a height for every point or for none");
  const heading = []; let last = null;
  for (const [i, p] of points.entries()) { const n = points[i + 1]; if (n && Math.hypot(n.x - p.x, n.y - p.y) > 1e-6) last = (Math.atan2(n.x - p.x, n.y - p.y) * 180 / Math.PI + 360) % 360; heading.push(last); }
  const start = heading.find((h) => h !== null) ?? 0;
  return {
    from: points[0].t, to: points.at(-1).t,
    at(t) {
      if (!(t >= points[0].t && t <= points.at(-1).t)) return null;
      let low = 0, high = points.length - 1; while (low < high) { const m = Math.ceil((low + high) / 2); if (points[m].t <= t) low = m; else high = m - 1; }
      const a = points[low], b = points[low + 1] ?? a, span = b.t - a.t; if (span > gap && t > a.t) return null;
      const f = span ? (t - a.t) / span : 0, mix = (k) => (a[k] ?? 0) + ((b[k] ?? 0) - (a[k] ?? 0)) * f;
      return { x: mix("x"), y: mix("y"), z: mix("z"), heading: heading[low] ?? start, state: a.state, value: good(a.value, b.value) ? mix("value") : null };
    },
  };
}

/** One shape, drawn once for each track. The shape's front points north. `color(place)` may give a color for a state; without one the thing is grey. Things whose
 *  place is unknown are not drawn; set(t) returns the places, so that the page can say who is missing. */
export function movers(THREE, geometry, material, tracks, { color } = {}) {
  const mesh = new THREE.InstancedMesh(geometry, material, tracks.length), m = new THREE.Matrix4(), tint = new THREE.Color(); mesh.frustumCulled = false; mesh.castShadow = true;
  return { mesh, set(t) {
    const places = tracks.map((k) => k.at(t));
    places.forEach((p, i) => { if (p) m.makeRotationY(-p.heading * Math.PI / 180).setPosition(p.x, p.z, -p.y); else m.makeScale(0, 0, 0); mesh.setMatrixAt(i, m); if (color) mesh.setColorAt(i, tint.set((p && color(p)) || "#9aa0a6")); });
    mesh.instanceMatrix.needsUpdate = true; if (mesh.instanceColor) mesh.instanceColor.needsUpdate = true; return places;
  }, dispose() { mesh.removeFromParent(); mesh.dispose(); } };
}

/** Values on a floor or at a height: heat, noise, crowding, water depth. `colors` comes from scale() in plant.js. set(values) takes
 *  rows from south to north, each from west to east. A cell without a number is left out, never drawn as zero. */
export function field(THREE, { x0, y0, cell, columns, rows, z = .02 }, colors, { opacity = .85 } = {}) {
  const g = new THREE.BufferGeometry(), spots = new Float32Array(columns * rows * 12), paint = new Float32Array(columns * rows * 12), c = new THREE.Color();
  for (const i of range(columns * rows)) { const x = x0 + (i % columns) * cell, y = y0 + Math.floor(i / columns) * cell; [[x, y], [x + cell, y], [x + cell, y + cell], [x, y + cell]].forEach(([a, b], k) => spots.set([a, z, -b], i * 12 + k * 3)); }
  g.setAttribute("position", new THREE.BufferAttribute(spots, 3)); g.setAttribute("color", new THREE.BufferAttribute(paint, 3)); g.setIndex([]);
  const mesh = new THREE.Mesh(g, new THREE.MeshBasicMaterial({ vertexColors: true, transparent: true, opacity, depthWrite: false, toneMapped: false })); mesh.renderOrder = 1;
  return { mesh, set(values) {
    if (values.length !== columns * rows) throw new Error(`The field needs ${columns * rows} values, not ${values.length}`);
    const index = []; let missing = 0;
    values.forEach((v, i) => { const band = colors.band(v); if (band === null) { missing++; return; } c.setStyle(`rgb(${colors.color(band)})`); for (const k of range(4)) paint.set([c.r, c.g, c.b], i * 12 + k * 3); index.push(...[0, 1, 2, 0, 2, 3].map((k) => i * 4 + k)); });
    g.setIndex(index); g.attributes.color.needsUpdate = true; return { missing };
  }, dispose() { mesh.removeFromParent(); g.dispose(); mesh.material.dispose(); } };
}

/** Wind, flow or force at points: [{ x, y, z, east, north, up }]. The length is the size times `metres`; say in the legend what one
 *  metre stands for. Arrows without a number, or of size zero, are not drawn. */
export function arrows(THREE, list, { metres = 1, thick = .05, color = "#2b3a42" } = {}) {
  const shaft = new THREE.CylinderGeometry(thick, thick, .75, 8).translate(0, .375, 0), tip = new THREE.ConeGeometry(thick * 2.6, .25, 12).translate(0, .875, 0), material = new THREE.MeshBasicMaterial({ color, toneMapped: false });
  const shown = list.filter((a) => good(a.x, a.y, a.z ?? 0, a.east, a.north, a.up ?? 0) && Math.hypot(a.east, a.north, a.up ?? 0) > 0), group = new THREE.Group(), o = new THREE.Object3D(), up = new THREE.Vector3(0, 1, 0);
  for (const g of [shaft, tip]) { const mesh = new THREE.InstancedMesh(g, material, shown.length); mesh.frustumCulled = false; shown.forEach((a, i) => { const d = new THREE.Vector3(a.east, a.up ?? 0, -a.north), size = d.length() * metres; o.position.set(a.x, a.z ?? 0, -a.y); o.quaternion.setFromUnitVectors(up, d.normalize()); o.scale.set(1, size, 1); o.updateMatrix(); mesh.setMatrixAt(i, o.matrix); }); group.add(mesh); }
  return { group, shown: shown.length, dispose() { group.removeFromParent(); group.children.forEach((m) => { m.geometry.dispose(); m.dispose(); }); material.dispose(); } };
}

/** Bending or vibration: moves every point of a shape by move(x, y, z), which returns [east, north, up] in metres, times `factor`.
 *  Real movements are too small to see, so the page must state the factor: "movement drawn 50 times larger". */
export function bend(THREE, geometry, move) {
  const rest = Float32Array.from(geometry.attributes.position.array), now = geometry.attributes.position;
  return { set(factor) { for (let i = 0; i < now.count; i++) { const [x, y, z] = rest.subarray(i * 3, i * 3 + 3), d = move(x, -z, y); if (!good(...d, factor)) throw new Error("A movement is not a number"); now.setXYZ(i, x + d[0] * factor, y + d[2] * factor, z - d[1] * factor); } now.needsUpdate = true; geometry.computeVertexNormals(); } };
}

/** Play, pause and jump. `speed` is how many time units of the data pass in one second. show(t) draws one moment and depends on t
 *  alone, so that jumping, films and tests give the same picture. It never starts by itself, and stops when the page is hidden. */
export function clock({ from, to, speed = 1, show, changed = () => {} }) {
  if (!good(from, to, speed) || to <= from || speed <= 0) throw new Error("The clock needs a start before its end, and a speed");
  let t = from, asked = 0, before = null;
  const seek = (v) => { if (!good(v)) return; t = Math.min(to, Math.max(from, v)); show(t); changed({ t, playing: !!asked }); };
  const pause = () => { cancelAnimationFrame(asked); asked = 0; before = null; changed({ t, playing: false }); };
  const step = (now) => { const passed = before === null ? 0 : Math.min(.25, (now - before) / 1000); before = now; asked = requestAnimationFrame(step); seek(t + passed * speed); if (t >= to) pause(); };
  const play = () => { if (asked) return; if (t >= to) t = from; asked = requestAnimationFrame(step); changed({ t, playing: true }); }, hide = () => { if (document.hidden) pause(); };
  document.addEventListener("visibilitychange", hide);
  return { seek, play, pause, get t() { return t; }, set speed(v) { if (good(v) && v > 0) speed = v; }, dispose() { pause(); document.removeEventListener("visibilitychange", hide); } };
}
