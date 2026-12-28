/* Films from a 3D scene: shots and camera moves as a plain function of time, so that every frame can be made again exactly.
 *
 *   import { film, orbit } from "./film.js";
 *   const f = film([
 *     { name: "Whole site", seconds: 5, lens: 35, keys: [{ from: [-20, -30, 9], look: [14, 8, 4] }, { from: [-8, -30, 7], look: [14, 8, 4] }], title: "Compressor area" },
 *     { name: "Around the column", seconds: 6, lens: 85, keys: orbit({ around: [21, 13, 7], radius: 40, height: 6, start: 200, end: 160 }) },
 *   ]);
 *   f.aim(camera, t);  renderer.render(scene, camera);  f.overlay(context2d, width, height, t);
 *
 * Positions are site metres: x east, y north, z up. Lenses are millimetres on a 36 mm wide sensor, as photographers use them.
 * Nothing here reads a clock. Use t for everything that moves, and rng(seed) for anything random.
 * record.mjs turns a page with window.film into an MP4 file.
 */
const clamp = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v)), add = (a, b, k) => a + (b - a) * k;

/** Starts and stops gently and moves at an even speed in between, like a camera on rails. `ramp` is the share of time for each end. */
export const glide = (u, ramp = .25) => {
  u = clamp(u); const top = 1 / (1 - ramp);
  return u < ramp ? top * u * u / (2 * ramp) : u > 1 - ramp ? 1 - top * (1 - u) ** 2 / (2 * ramp) : top * (u - ramp / 2);
};
const EASE = { glide, steady: (u) => clamp(u), settle: (u) => 1 - (1 - clamp(u)) ** 3 };

/** The same seed gives the same numbers. */
export const rng = (seed = 1) => () => { seed = (seed + 0x6d2b79f5) | 0; let t = Math.imul(seed ^ (seed >>> 15), 1 | seed); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };

/** Vertical field of view in degrees. The long side of the picture is 36 mm, so a tall picture is a camera turned on its side. */
export const view = (lens, aspect = 16 / 9) => 2 * Math.atan(36 / Math.max(1, aspect) / 2 / lens) * 180 / Math.PI;

/** Keys for a move around a point. Directions are compass degrees: 180 films from the south. Height is above the ground. */
export function orbit({ around, radius, height, start, end, rise = 0 }) {
  const n = Math.max(2, Math.ceil(Math.abs(end - start) / 8));
  return Array.from({ length: n + 1 }, (_, i) => { const a = add(start, end, i / n) * Math.PI / 180; return { from: [around[0] + radius * Math.sin(a), around[1] + radius * Math.cos(a), height + rise * i / n], look: around }; });
}

/** A smooth curve through the keys; a straight line for two. */
function curve(keys, u, pick) {
  let i = 0; while (i < keys.length - 2 && u > keys[i + 1].at) i++;
  const a = keys[i], b = keys[i + 1], d = b.at - a.at, k = clamp((u - a.at) / d);
  const chord = (p, n) => pick(n).map((v, c) => (v - pick(p)[c]) / (n.at - p.at)), end = keys.length - 1;
  const slope = (j) => end === 1 ? chord(keys[0], keys[1]) : j === 0 ? chord(keys[0], keys[1]).map((v, c) => 2 * v - slope(1)[c]) : j === end ? chord(keys[end - 1], keys[end]).map((v, c) => 2 * v - slope(end - 1)[c]) : chord(keys[j - 1], keys[j + 1]);
  const A = pick(a), B = pick(b), sa = slope(i), sb = slope(i + 1), k2 = k * k, k3 = k2 * k;
  return A.map((v, c) => (2 * k3 - 3 * k2 + 1) * v + (k3 - 2 * k2 + k) * d * sa[c] + (3 * k2 - 2 * k3) * B[c] + (k3 - k2) * d * sb[c]);
}

export function film(shots, { aspect = 16 / 9, fade = .6 } = {}) {
  if (!shots.length) throw new Error("A film needs at least one shot");
  let start = 0;
  const cut = shots.map((s, n) => {
    if (!(s.seconds > 0) || !s.keys?.length) throw new Error(`Shot ${n + 1} needs seconds and keys`);
    const raw = s.keys.length > 1 ? s.keys : [s.keys[0], s.keys[0]], keys = raw.map((k, i) => ({ lens: s.lens ?? 50, roll: 0, ...k, at: raw === s.keys && k.at !== undefined ? k.at : i / (raw.length - 1) }));
    if (keys[0].at !== 0 || keys.at(-1).at !== 1 || keys.some((k, i) => i && k.at <= keys[i - 1].at)) throw new Error(`Shot ${n + 1}: key times must rise from 0 to 1`);
    if (keys.some((k) => ![...k.from, ...k.look, k.lens, k.roll].every(Number.isFinite) || k.lens <= 0)) throw new Error(`Shot ${n + 1}: a camera value is not a number`);
    if (!EASE[s.ease ?? "glide"]) throw new Error(`Shot ${n + 1}: ease is ${Object.keys(EASE).join(", ")}`);
    const made = { ...s, name: s.name ?? `Shot ${n + 1}`, keys, start, end: start + s.seconds }; start = made.end; return made;
  });
  const duration = start;

  /** Everything about one moment: the shot, the camera, and how black the picture is at the start and end of the film. */
  function at(t) {
    t = clamp(t, 0, duration);
    const index = Math.max(0, cut.findIndex((s, i) => t < s.end || i === cut.length - 1)), shot = cut[index], u = EASE[shot.ease ?? "glide"]((t - shot.start) / shot.seconds);
    const [roll] = curve(shot.keys, u, (k) => [k.roll]), j = Math.max(1, shot.keys.findIndex((k) => u <= k.at)), p = shot.keys[j - 1], q = shot.keys[j];
    const lens = add(p.lens, q.lens, clamp((u - p.at) / (q.at - p.at)));           // straight, so that it never leaves the range of the keys
    return { t, index, shot, u, since: t - shot.start, from: curve(shot.keys, u, (k) => k.from), look: curve(shot.keys, u, (k) => k.look), lens, roll, fov: view(lens, aspect), black: fade ? clamp(1 - Math.min(t, duration - t) / fade) : 0 };
  }

  /** Points a three.js camera. `site` turns site metres into the scene's axes; this is the one from models.js. */
  function aim(camera, t, site = (x, y, z) => [x, z, -y]) {
    const s = at(t); camera.up.set(0, 1, 0); camera.position.set(...site(...s.from)); camera.lookAt(...site(...s.look));
    if (s.roll) camera.rotateZ(s.roll * Math.PI / 180);
    camera.fov = view(s.lens, camera.aspect || aspect); camera.updateProjectionMatrix(); return s;
  }

  /** Title in the lower left, inside the safe area, and the fade from and to black. Sizes follow the height of the picture. */
  function overlay(c, w, h, t, { font = "system-ui, sans-serif", color = "#fff", plate = "rgba(16,20,24,.78)" } = {}) {
    const s = at(t), { title, note } = s.shot; c.save();
    if (title) {
      const seen = clamp(Math.min(s.since - .25, s.shot.seconds - s.since - .15) / .3), big = Math.min(h, w) * .046, small = big * .56, pad = big * .55, x = w * .06;
      const face = (size, weight) => `${weight} ${size}px ${font}`, fit = (text, size, weight) => { c.font = face(size, weight); return Math.min(1, w * .88 / (c.measureText(text).width + pad * 2)); };
      const k = Math.min(fit(title, big, 600), note ? fit(note, small, 400) : 1); c.font = face(big * k, 600); let wide = c.measureText(title).width; if (note) { c.font = face(small * k, 400); wide = Math.max(wide, c.measureText(note).width); }
      const tall = (big * 1.15 + (note ? small * 1.5 : 0)) * k + pad * 1.4, y = h * .92 - tall;
      c.globalAlpha = seen; c.fillStyle = plate; c.fillRect(x, y, wide + pad * 2, tall); c.fillStyle = color; c.textBaseline = "top"; c.font = face(big * k, 600); c.fillText(title, x + pad, y + pad * .7);
      if (note) { c.font = face(small * k, 400); c.fillText(note, x + pad, y + pad * .7 + big * k * 1.25); }
    }
    if (s.black) { c.globalAlpha = s.black; c.fillStyle = "#000"; c.fillRect(0, 0, w, h); }
    c.restore();
  }

  /** What an editor would send back. Empty when there is nothing to say. */
  function faults() {
    const out = [], gap = (a, b) => Math.hypot(...a.map((v, i) => v - b[i]));
    cut.forEach((s, i) => {
      const say = (text) => out.push(`${s.name}: ${text}`), words = `${s.title ?? ""} ${s.note ?? ""}`.trim().split(/\s+/).filter(Boolean).length, need = words ? 2 + words / 2.5 : 1.5;
      if (s.seconds < need) say(`${s.seconds} s is too short${words ? ` to read ${words} words. Give it ${need.toFixed(1)} s` : ""}`);
      let low = false, near = false, fast = 0; const n = 40;
      for (let j = 0; j <= n; j++) {
        const a = at(s.start + s.seconds * j / n * .9999), b = at(s.start + s.seconds * Math.min(n, j + 1) / n * .9999), far = gap(a.from, a.look);
        low ||= a.from[2] < .1; near ||= far < .3;
        if (j < n && far > .3) { const da = a.look.map((v, c) => (v - a.from[c]) / far), fb = gap(b.from, b.look) || 1, db = b.look.map((v, c) => (v - b.from[c]) / fb); const turn = Math.acos(clamp(da.reduce((q, v, c) => q + v * db[c], 0), -1, 1)) * 180 / Math.PI; fast = Math.max(fast, turn / (s.seconds / n) / (2 * Math.atan(18 * Math.min(1, aspect) / a.lens) * 180 / Math.PI)); }
      }
      if (low) say("the camera goes below the ground"); if (near) say("the camera is inside what it looks at");
      if (fast > .34) say(`the camera turns past a full picture width in ${(1 / fast).toFixed(1)} s. Under 3 s is hard to watch`);
      const lens = s.keys.map((k) => k.lens); if (Math.min(...lens) < 14 || Math.max(...lens) > 400) say("the lens is outside 14 to 400 mm");
      if (i) { const a = at(s.start - 1e-6), b = at(s.start), size = gap(b.from, b.look) / b.lens / (gap(a.from, a.look) / a.lens), va = a.from.map((v, c) => v - a.look[c]), vb = b.from.map((v, c) => v - b.look[c]);
        const angle = Math.acos(clamp(va.reduce((q, v, c) => q + v * vb[c], 0) / (gap(a.from, a.look) * gap(b.from, b.look) || 1), -1, 1)) * 180 / Math.PI;
        if (gap(a.look, b.look) < gap(b.from, b.look) * .1 && angle < 30 && size > .7 && size < 1.4) say("the cut looks like a mistake: change the angle by 30 degrees or the size of the subject"); }
    });
    return out;
  }

  return { duration, shots: cut, at, aim, overlay, faults };
}

/** Captions as a WebVTT file: [[from, to, text], ...] in seconds. */
export function captions(lines) {
  const time = (s) => { const ms = Math.round(s * 1000), p = (v, n = 2) => String(v).padStart(n, "0"); return `${p(Math.floor(ms / 3600000))}:${p(Math.floor(ms / 60000) % 60)}:${p(Math.floor(ms / 1000) % 60)}.${p(ms % 1000, 3)}`; };
  let last = 0;
  return "WEBVTT\n\n" + lines.map(([a, b, text], i) => {
    if (!(a >= last && b > a) || !text?.trim()) throw new Error(`Caption ${i + 1}: times must rise and the text cannot be empty`);
    last = b; return `${time(a)} --> ${time(b)}\n${text.trim().replace(/\n{2,}/g, "\n").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/-->/g, "--&gt;")}\n`;
  }).join("\n");
}
