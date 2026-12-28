/* Parts for detailed 3D models in the browser, built from code: no model files needed.
 *
 *   import * as THREE from "three";
 *   import { parts, Model, stage } from "./models.js";
 *   const p = parts(THREE), m = new Model(THREE);
 *   m.add("paint", p.vessel({ x: 0, y: 0, z: 1, length: 4, radius: .8 }).body);
 *   const view = stage(THREE, canvas, { extent: { x0: -5, y0: -5, x1: 5, y1: 5 } });
 *   view.scene.add(m.build(materials));  view.fit(m.group);  view.draw();
 *
 * Coordinates are metres as on a site drawing: x east, y north, z up. Works with three.js 0.160 or later.
 * Parts that share a material are merged, so a whole plant takes a handful of draw calls.
 * Everything is drawn on demand: call view.draw() after a change. There is no running loop.
 */
export const site = (x, y, z = 0) => [x, z, -y];          // site metres to three.js axes

export function parts(THREE) {
  /** Makes a part of the right length, turns it from a to b, and puts it in the middle. A beam keeps its height upright. */
  const between = (make) => (a, b, ...size) => {
    const from = new THREE.Vector3(...site(...a)), way = new THREE.Vector3(...site(...b)).sub(from);
    return make(way.length(), ...size).rotateX(Math.PI / 2).lookAt(way).translate(...from.addScaledVector(way, .5).toArray());
  };
  /** A round pipe and a square beam between two points. */
  const pipe = between((l, r, sides = 16) => new THREE.CylinderGeometry(r, r, l, sides));
  const beam = between((l, w, h = w) => new THREE.BoxGeometry(w, l, h));
  const block = (x0, y0, z0, x1, y1, z1) => { const low = site(x0, y0, z0), high = site(x1, y1, z1); return new THREE.BoxGeometry(...low.map((c, i) => Math.abs(high[i] - c))).translate(...low.map((c, i) => c + (high[i] - c) / 2)); };
  const ball = (c, r, squash = [1, 1, 1]) => new THREE.SphereGeometry(r, 28, 18).scale(squash[0], squash[2], squash[1]).translate(...site(...c));
  const hoop = (c, r, bar, from = 0, arc = Math.PI * 2) => new THREE.TorusGeometry(r, bar, 6, 36, arc).rotateX(-Math.PI / 2).rotateY(from).translate(...site(...c));
  const range = (n) => Array.from({ length: n }, (_, i) => i);

  /** Straight handrail: top rail at 1.1 m, knee rail, and a post about every 1.5 m. */
  function rail(a, b) {
    const n = Math.max(1, Math.round(Math.hypot(b[0] - a[0], b[1] - a[1]) / 1.5)), up = (p, h) => [p[0], p[1], p[2] + h];
    const at = (t) => a.map((c, i) => c + (b[i] - c) * t);
    return [pipe(up(a, 1.1), up(b, 1.1), .025, 8), pipe(up(a, .55), up(b, .55), .018, 8), ...range(n + 1).map((i) => pipe(at(i / n), up(at(i / n), 1.1), .022, 8))];
  }

  /** Ladder at (x, y), leaning away from the thing it serves: rungs every 0.3 m, a safety cage above 2.4 m. `turn` in radians. */
  function ladder(x, y, z0, z1, turn = 0) {
    const c = Math.cos(turn), s = Math.sin(turn), at = (a, b, z) => [x + a * c - b * s, y + a * s + b * c, z], out = [];
    for (const side of [-.22, .22]) out.push(pipe(at(0, side, z0), at(0, side, z1), .025, 6));
    for (let z = z0 + .3; z < z1; z += .3) out.push(pipe(at(0, -.22, z), at(0, .22, z), .012, 5));
    for (let z = z0 + 2.4; z < z1; z += .9) out.push(hoop(at(.32, 0, z), .36, .014));
    if (z1 - z0 > 3.3) for (const a of [-.9, 0, .9]) out.push(pipe(at(.32 + .36 * Math.cos(a), .36 * Math.sin(a), z0 + 2.4), at(.32 + .36 * Math.cos(a), .36 * Math.sin(a), z1), .012, 5));
    return out;
  }

  /** Flanged nozzle from a to b. */
  const nozzle = (a, b, r) => { const e = a.map((c, i) => b[i] + (c - b[i]) * .12); return [pipe(a, b, r, 14), pipe(e, b, r * 1.7, 18)]; };

  /** Horizontal vessel on two saddles, centred at (x, y, z), along x or, with `north`, along y. Heads stay inside `length`. */
  function vessel({ x, y, z, length, radius, north = false }) {
    const h = radius * .5, half = length / 2 - h, at = (u, w, t) => north ? [x + w, y + u, t] : [x + u, y + w, t];
    const head = (s) => ball(at(s * half, 0, z), radius, north ? [1, .5, 1] : [.5, 1, 1]);
    const body = [pipe(at(-half, 0, z), at(half, 0, z), radius, 36), head(-1), head(1)], steel = [];
    for (const s of [-.6, .6]) {
      steel.push(beam(at(s * half, 0, 0), at(s * half, 0, z - radius * .55), north ? radius * 1.5 : .22, north ? .22 : radius * 1.5));
      body.push(...nozzle(at(s * half * .8, 0, z + radius * .9), at(s * half * .8, 0, z + radius + .3), radius * .13));
    }
    for (const s of [-.35, .35]) body.push(pipe(at(s * half - .03, 0, z), at(s * half + .03, 0, z), radius * 1.012, 36));     // weld seams
    return { body, steel };
  }

  /** Vertical column with a skirt, a domed top, platforms with rails, and a caged ladder. */
  function column({ x, y, height, radius, platforms = [.45, .75, .97] }) {
    const top = height - radius * .5, body = [pipe([x, y, 0], [x, y, top], radius, 40), ball([x, y, top], radius, [1, 1, .5])], steel = [], r = radius + .75;
    for (let z = 1.5; z < top; z += 2) body.push(pipe([x, y, z], [x, y, z + .05], radius * 1.012, 40));
    for (const z of platforms.map((f) => f * top)) {
      steel.push(new THREE.RingGeometry(radius, r, 40).rotateX(-Math.PI / 2).translate(...site(x, y, z)), hoop([x, y, z], r, .04), hoop([x, y, z + .55], r, .018), hoop([x, y, z + 1.1], r, .025));
      for (const i of range(12)) { const a = i / 12 * Math.PI * 2, q = [x + r * Math.cos(a), y + r * Math.sin(a)]; steel.push(pipe([...q, z], [...q, z + 1.1], .022, 6)); }
    }
    steel.push(...ladder(x - radius - .15, y, 0, top, Math.PI));
    return { body, steel };
  }

  /** Open steel frame with decks and rails. `levels` are the deck heights; the last one is the top. */
  function frame({ x0, y0, x1, y1, levels, bay = 4, rails = true, post = .25 }) {
    const top = levels.at(-1), steel = [], deck = [], nx = Math.max(1, Math.round((x1 - x0) / bay)), ny = Math.max(1, Math.round((y1 - y0) / bay));
    const X = range(nx + 1).map((i) => x0 + (x1 - x0) * i / nx), Y = range(ny + 1).map((i) => y0 + (y1 - y0) * i / ny);
    for (const x of X) for (const y of Y) if (x === x0 || x === x1 || y === y0 || y === y1) steel.push(beam([x, y, 0], [x, y, top], post));
    for (const z of levels) {
      for (const y of Y) steel.push(beam([x0, y, z], [x1, y, z], post, post * .8));
      for (const x of X) steel.push(beam([x, y0, z], [x, y1, z], post, post * .8));
      for (let y = y0 + .15; y < y1; y += .3) deck.push(block(x0, y - .1, z + .1, x1, y + .1, z + .14));                   // open grating
      if (rails) for (const [a, b] of [[[x0, y0], [x1, y0]], [[x1, y0], [x1, y1]], [[x1, y1], [x0, y1]], [[x0, y1], [x0, y0]]]) steel.push(...rail([...a, z + .14], [...b, z + .14]));
    }
    steel.push(beam([x0, y0, 0], [Math.min(x1, X[1]), y0, levels[0]], post * .5));                                         // one brace
    return { steel, deck };
  }

  /** Pipe rack along x, or along y with `north`. `runs` are pipes per level: [{ level, across: -1..1, radius, material }]. */
  function rack({ x, y, length, width, levels, runs = [], bay = 6, north = false, post = .28 }) {
    const at = (u, w, z) => north ? [x + w, y + u, z] : [x + u, y + w, z], steel = [], pipes = [], n = Math.max(1, Math.round(length / bay)), L = length / 2, W = width / 2 - post / 2;
    for (const i of range(n + 1)) {
      const u = -L + post / 2 + (length - post) * i / n;
      for (const w of [-W, W]) steel.push(beam(at(u, w, 0), at(u, w, levels.at(-1)), post));
      for (const z of levels) steel.push(beam(at(u, -W, z), at(u, W, z), post));
    }
    for (const z of levels) for (const w of [-W, W]) steel.push(beam(at(-L, w, z), at(L, w, z), post * .8));
    for (const r of runs) { const z = levels[r.level] + post * .5 + r.radius, w = r.across * (W - post); pipes.push({ material: r.material, geometry: pipe(at(-L, w, z), at(L, w, z), r.radius, 14) }); }
    return { steel, pipes };
  }

  /** Pump and motor on a skid. */
  function pump({ x, y, length = 2, width = .9 }) {
    const L = length / 2, W = width / 2, z = .62, r = width * .24;
    return { steel: [...[-W, W].map((w) => beam([x - L, y + w, .1], [x + L, y + w, .1], .16, .2)), ...[-L, L].map((u) => beam([x + u, y - W, .1], [x + u, y + W, .1], .16, .2)), block(x - L * .8, y - W * .5, .2, x + L * .8, y + W * .5, .32), pipe([x - .1, y, z], [x + L * .35, y, z], .05, 10)],
      body: [pipe([x - L * .8, y, z], [x - L * .05, y, z], r, 24), ...range(5).map((i) => pipe([x - L * .7 + i * L * .13, y, z], [x - L * .68 + i * L * .13, y, z], r * 1.12, 24)), pipe([x + L * .35, y, z], [x + L * .6, y, z], r * 1.15, 26), ...nozzle([x + L * .48, y, z], [x + L * .48, y, z + r * 2.2], r * .4), ...nozzle([x + L * .6, y, z], [x + L * .95, y, z], r * .45)] };
  }

  return { pipe, beam, block, ball, hoop, rail, ladder, nozzle, vessel, column, frame, rack, pump };
}

/** Collects parts by material name and merges each set into one mesh. */
export class Model {
  constructor(THREE) { this.THREE = THREE; this.sets = new Map(); this.group = new THREE.Group(); }

  add(material, geometry) {
    if (!this.sets.has(material)) this.sets.set(material, []);
    this.sets.get(material).push(...[geometry].flat());
    return this;
  }

  /** Adds a part made of { body, steel, deck }; the names map to materials. */
  put(part, names) {
    for (const [key, list] of Object.entries(part)) for (const g of list) g.geometry ? this.add(g.material, g.geometry) : this.add(names[key] || key, g);
    return this;
  }

  /** `edges` names the materials whose parts get thin outlines, so that light shapes stand out from a light page. */
  build(materials, { edges = [], line = 0x59626a } = {}) {
    for (const [name, list] of this.sets) {
      if (!materials[name]) throw new Error(`No material named ${name}`);
      const mesh = new this.THREE.Mesh(this.merge(list), materials[name]);
      mesh.name = name; mesh.castShadow = mesh.receiveShadow = true;
      this.group.add(mesh);
      if (edges.includes(name)) { const e = new this.THREE.LineSegments(new this.THREE.EdgesGeometry(mesh.geometry, 30), new this.THREE.LineBasicMaterial({ color: line, transparent: true, opacity: .55 })); e.name = `${name} edges`; this.group.add(e); }
    }
    this.sets.clear();
    return this.group;
  }

  merge(list) {
    const plain = list.map((g) => { const n = g.index ? g.toNonIndexed() : g; if (n !== g) g.dispose(); return n; }), out = new this.THREE.BufferGeometry();
    for (const key of ["position", "normal"]) {
      const all = new Float32Array(plain.reduce((n, g) => n + g.attributes[key].array.length, 0));
      let at = 0;
      for (const g of plain) { all.set(g.attributes[key].array, at); at += g.attributes[key].array.length; }
      out.setAttribute(key, new this.THREE.BufferAttribute(all, 3));
    }
    plain.forEach((g) => g.dispose());
    return out;
  }

  dispose() { this.group.traverse((o) => o.geometry?.dispose()); this.group.removeFromParent(); }
}

/** Scene, light, ground, camera and labels. Bring your own controls and call draw() when they change. */
export function stage(THREE, canvas, { extent, back = 0xffffff, sky = 0xffffff, floor = 0x9aa0a8, shadow = .28 }) {
  const gl = new THREE.WebGLRenderer({ canvas, antialias: true }), scene = new THREE.Scene(), camera = new THREE.PerspectiveCamera(28, 1, .1, 2000);
  const cx = (extent.x0 + extent.x1) / 2, cy = (extent.y0 + extent.y1) / 2, half = Math.max(extent.x1 - extent.x0, extent.y1 - extent.y0) / 2 + 8, mid = new THREE.Vector3(...site(cx, cy));
  gl.setPixelRatio(Math.min(devicePixelRatio, 2));
  gl.shadowMap.enabled = true;
  gl.shadowMap.type = THREE.PCFSoftShadowMap;
  scene.background = new THREE.Color(back);
  scene.add(new THREE.HemisphereLight(sky, floor, 1.5));
  const sun = new THREE.DirectionalLight(0xffffff, 1.9);
  sun.position.copy(mid).add(new THREE.Vector3(-.45, 1, .55).multiplyScalar(half * 2)); sun.target.position.copy(mid);
  sun.castShadow = true; sun.shadow.mapSize.set(2048, 2048); sun.shadow.normalBias = .04; sun.shadow.bias = -.0004;
  Object.assign(sun.shadow.camera, { left: -half, right: half, top: half, bottom: -half, near: 1, far: half * 6 });
  scene.add(sun, sun.target);

  // A small bright room, reflected in metal and paint. Without it, steel looks like grey plastic.
  const room = new THREE.Scene(), lamp = (x, y, z, w, h, d, power) => { const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), new THREE.MeshBasicMaterial({ color: new THREE.Color(power, power, power) })); m.position.set(x, y, z); room.add(m); };
  room.add(new THREE.Mesh(new THREE.BoxGeometry(20, 20, 20), new THREE.MeshBasicMaterial({ color: 0x8d9298, side: THREE.BackSide })));
  lamp(0, 9.5, 0, 12, .2, 12, 5); lamp(-9.5, 3, 0, .2, 6, 10, 3); lamp(9.5, 2, 4, .2, 5, 5, 2);
  const pm = new THREE.PMREMGenerator(gl); scene.environment = pm.fromScene(room, .04).texture; scene.environmentIntensity = .55; pm.dispose();
  room.traverse((o) => { o.geometry?.dispose(); o.material?.dispose(); });

  const ground = new THREE.Mesh(new THREE.PlaneGeometry(half * 3, half * 3).rotateX(-Math.PI / 2), new THREE.ShadowMaterial({ opacity: shadow, depthWrite: false }));
  ground.position.copy(mid); ground.position.y = .002; ground.receiveShadow = true; scene.add(ground);
  const lines = [], put = (a, b) => lines.push(...site(...a, 0), ...site(...b, 0));
  for (let x = Math.ceil(extent.x0); x <= extent.x1; x++) put([x, extent.y0], [x, extent.y1]);
  for (let y = Math.ceil(extent.y0); y <= extent.y1; y++) put([extent.x0, y], [extent.x1, y]);
  scene.add(new THREE.LineSegments(new THREE.BufferGeometry().setAttribute("position", new THREE.Float32BufferAttribute(lines, 3)), new THREE.LineBasicMaterial({ color: 0xe9ebed })));

  const labels = [], tray = document.createElement("div");
  Object.assign(tray.style, { position: "absolute", inset: "0", overflow: "hidden", pointerEvents: "none" });
  canvas.parentElement.append(tray);

  tray.insertAdjacentHTML("beforeend", '<svg style="position:absolute;inset:0;width:100%;height:100%"><path fill="none" stroke="#5b646b"/></svg>');
  const leader = tray.querySelector("path");

  /** An HTML label at a point in site metres. A higher rank wins when two would overlap. With `must`, it is moved until it is free,
   *  with a line back to its point: use that for results, warnings and whatever is selected. `node` puts your own element there. */
  function label(text, x, y, z, { rank = 0, className = "tag3d", must = false, node } = {}) {
    const el = node || document.createElement("span");
    if (!node) el.textContent = text, el.className = className; Object.assign(el.style, { position: "absolute", left: "0", top: "0", whiteSpace: "nowrap" });
    tray.append(el); labels.push({ el, rank: rank + (must ? 1e6 : 0), must, at: new THREE.Vector3(...site(x, y, z)) }); labels.sort((a, b) => b.rank - a.rank);
    return el;
  }

  let asked = 0;
  function now() {
    asked = 0;
    const w = canvas.clientWidth, h = canvas.clientHeight, taken = [], lead = [], q = new THREE.Vector3();
    if (!w || !h) return;
    if (canvas.width !== Math.floor(w * gl.getPixelRatio()) || canvas.height !== Math.floor(h * gl.getPixelRatio())) { gl.setSize(w, h, false); camera.aspect = w / h; camera.updateProjectionMatrix(); }
    gl.render(scene, camera);
    for (const l of labels) {
      q.copy(l.at).project(camera);
      const bw = l.el.offsetWidth, bh = l.el.offsetHeight, px = (q.x + 1) / 2 * w, py = (1 - q.y) / 2 * h, seen = q.z < 1 && px > 0 && px < w && py > 0 && py < h;
      let x = px - bw / 2, y = py - bh - 4;
      const fits = () => x > 0 && y > 0 && x + bw < w && y + bh < h && !taken.some((t) => x < t[2] + 3 && x + bw > t[0] - 3 && y < t[3] + 3 && y + bh > t[1] - 3);
      let free = seen && fits();
      for (let i = 0; seen && l.must && !free && i < 96; i++) {                // rings of 12 places, each a little further out
        const r = 34 + 26 * Math.floor(i / 12), a = i * Math.PI / 6; x = px + Math.sin(a) * r * 1.4 - bw / 2; y = py - Math.cos(a) * r - bh / 2; free = fits();
        if (free) lead.push(`M${px.toFixed(1)} ${py.toFixed(1)}L${(x + bw / 2).toFixed(1)} ${(y + bh / 2).toFixed(1)}`);
      }
      l.el.style.visibility = free ? "visible" : "hidden"; l.el.style.transform = `translate(${x}px, ${y}px)`;
      if (free) taken.push([x, y, x + bw, y + bh]);
    }
    leader.setAttribute("d", lead.join(""));
  }
  const draw = () => { asked ||= requestAnimationFrame(now); };

  /** Looks at an object, or at a list of points in site metres, from a compass direction (degrees, 180 is from the south) and an angle above the ground. */
  function fit(object, from = 200, above = 24) {
    const box = new THREE.Box3(), pts = Array.isArray(object) ? object.map((p) => new THREE.Vector3(...site(...p))) : (box.setFromObject(object), [0, 1, 2, 3, 4, 5, 6, 7].map((i) => new THREE.Vector3(i & 1 ? box.max.x : box.min.x, i & 2 ? box.max.y : box.min.y, i & 4 ? box.max.z : box.min.z)));
    const c = box.setFromPoints(pts).getCenter(new THREE.Vector3()), a = from * Math.PI / 180, e = above * Math.PI / 180, dir = new THREE.Vector3(Math.sin(a) * Math.cos(e), Math.sin(e), -Math.cos(a) * Math.cos(e));
    const right = new THREE.Vector3(0, 1, 0).cross(dir).normalize(), up = dir.clone().cross(right), t = Math.tan(camera.fov * Math.PI / 360), wide = t * (canvas.clientWidth || 16) / (canvas.clientHeight || 9), q = new THREE.Vector3();
    let far = Math.max(1, box.getSize(q).length() * 2);
    for (let i = 0; i < 12; i++) {                                            // the nearest place from which everything fits, with the picture centred
      let l = Infinity, r = -Infinity, lo = Infinity, hi = -Infinity;
      for (const p of pts) { q.copy(p).sub(c); const z = Math.max(.5, far - q.dot(dir)), x = q.dot(right) / (z * wide), y = q.dot(up) / (z * t); l = Math.min(l, x); r = Math.max(r, x); lo = Math.min(lo, y); hi = Math.max(hi, y); }
      c.addScaledVector(right, (l + r) / 2 * far * wide).addScaledVector(up, (lo + hi) / 2 * far * t); far = Math.max(1, far * Math.max((r - l) / 2, (hi - lo) / 2) * 1.1);
    }
    camera.position.copy(c).addScaledVector(dir, far); camera.lookAt(c); draw();
    return c;                                               // the point that orbit controls should turn around
  }
  const watch = new ResizeObserver(draw); watch.observe(canvas);
  /** Moves a label with the thing it names. Call draw() afterwards. */
  const move = (el, x, y, z) => labels.find((l) => l.el === el)?.at.set(...site(x, y, z));
  return { gl, scene, camera, label, move, draw, fit, dispose() { watch.disconnect(); cancelAnimationFrame(asked); tray.remove(); scene.environment?.dispose(); gl.dispose(); } };
}
