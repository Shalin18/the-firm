/* Makes and checks films with Node 22+ and an installed Chrome. No other packages.
 *
 *   node record.mjs page.html film.mp4 [--size 1920x1080] [--fps 30] [--blur 8] [--mbps 12]    every frame of window.film
 *   node record.mjs page.html still.png --at 2.5 [--size 3840x2160]                            one picture
 *   node record.mjs check film.mp4 [sheet.jpg]                                                 decodes any MP4 and reports
 *
 * The page sets window.film = { duration, canvas, draw(t), size(w, h), ready?, overlay?(context, w, h, t) }.
 * draw(t) must finish the picture before it returns, and must depend on t alone. Frames are made one by one, so a slow
 * scene gives a slow recording but never a jerky film. --blur averages that many moments per frame, as an open shutter does.
 * Files are served from the page's folder to this computer only. An existing file is not overwritten without --replace.
 */
import { spawn } from "node:child_process";
import { createReadStream, existsSync, mkdtempSync, openSync, readFileSync, readSync, closeSync, realpathSync, rmSync, statSync, writeFileSync } from "node:fs";
import { createServer } from "node:http";
import { tmpdir } from "node:os";
import { basename, dirname, extname, join, resolve, sep } from "node:path";
import { pathToFileURL } from "node:url";

// ------------------------------------------------------------------ MP4: writing one H.264 track, reading any file's tables
const u8 = (...v) => Buffer.from(v), u16 = (...v) => { const b = Buffer.alloc(v.length * 2); v.forEach((x, i) => b.writeUInt16BE(x, i * 2)); return b; }, u32 = (...v) => { const b = Buffer.alloc(v.length * 4); v.forEach((x, i) => b.writeUInt32BE(x >>> 0, i * 4)); return b; };
const box = (name, ...parts) => { const body = Buffer.concat(parts); return Buffer.concat([u32(body.length + 8), Buffer.from(name, "latin1"), body]); };
const CODES = { bt709: 1, bt470bg: 5, smpte170m: 6, "iec61966-2-1": 13, rgb: 0, bt2020: 9, "bt2020-ncl": 9 };

export function mp4({ width, height, fps, config, sizes, keys, data, color = {} }) {
  const scale = Math.round(fps * 1000), n = sizes.length, long = n * 1000, matrix = u32(0x10000, 0, 0, 0, 0x10000, 0, 0, 0, 0x40000000);
  if (!n || keys[0] !== 0) throw new Error("The film has no first key frame");
  if (data.length > 4e9) throw new Error("The film is over 4 GB. Record it in parts");
  const colr = box("colr", Buffer.from("nclx"), u16(CODES[color.primaries] ?? 1, CODES[color.transfer] ?? 1, CODES[color.matrix] ?? 1), u8(color.fullRange ? 128 : 0));
  const avc1 = box("avc1", u32(0), u16(0, 1), u32(0, 0, 0, 0), u16(width, height), u32(0x480000, 0x480000, 0), u16(1), Buffer.alloc(32), u16(24, 0xffff), box("avcC", config), colr);
  const moov = (at) => box("moov", box("mvhd", u32(0, 0, 0, scale, long, 0x10000), u16(0x100, 0), u32(0, 0), matrix, u32(0, 0, 0, 0, 0, 0, 2)),
    box("trak", box("tkhd", u32(3, 0, 0, 1, 0, long, 0, 0), u16(0, 0, 0, 0), matrix, u32(width * 65536, height * 65536)),
      box("mdia", box("mdhd", u32(0, 0, 0, scale, long), u16(0x55c4, 0)), box("hdlr", u32(0, 0), Buffer.from("vide"), u32(0, 0, 0), Buffer.from("Video\0")),
        box("minf", box("vmhd", u32(1), u16(0, 0, 0, 0)), box("dinf", box("dref", u32(0, 1), box("url ", u32(1)))),
          box("stbl", box("stsd", u32(0, 1), avc1), box("stts", u32(0, 1, n, 1000)), box("stss", u32(0, keys.length, ...keys.map((k) => k + 1))), box("stsc", u32(0, 1, 1, n, 1)), box("stsz", u32(0, 0, n, ...sizes)), box("stco", u32(0, 1, at)))))));
  const head = box("ftyp", Buffer.from("isom"), u32(512), Buffer.from("isomiso2avc1mp41"));
  return Buffer.concat([head, moov(head.length + moov(0).length + 8), u32(data.length + 8), Buffer.from("mdat"), data]);
}

/** Size, frames, speed and tracks from the file's own tables, without decoding. */
export function readMp4(file) {
  const fd = openSync(file, "r"), end = statSync(file).size, top = [], tracks = [];
  try {
    let moov; const head = Buffer.alloc(16);
    for (let at = 0; at + 8 <= end;) {
      readSync(fd, head, 0, 16, at); let size = head.readUInt32BE(0); const name = head.toString("latin1", 4, 8), wide = size === 1;
      size = wide ? Number(head.readBigUInt64BE(8)) : size || end - at;
      if (size < 8 || at + size > end) throw new Error(`${basename(file)} is damaged or cut off`);
      top.push(name);
      if (name === "moov") { if (size > 2e8) throw new Error("The file's tables are too large"); moov = Buffer.alloc(size - 8); readSync(fd, moov, 0, size - 8, at + 8); }
      at += size;
    }
    if (!moov) throw new Error(`${basename(file)} is not a finished MP4 file`);
    const walk = (b, see) => { for (let at = 0; at + 8 <= b.length;) { const size = b.readUInt32BE(at); if (size < 8 || at + size > b.length) return; see(b.toString("latin1", at + 4, at + 8), b.subarray(at + 8, at + size)); at += size; } };
    walk(moov, (name, trak) => { if (name !== "trak") return; const t = {}; tracks.push(t);
      const deep = (b) => walk(b, (n, d) => {
        if (["mdia", "minf", "stbl"].includes(n)) deep(d);
        else if (n === "mdhd") { const one = d[0] === 1; t.scale = d.readUInt32BE(one ? 20 : 12); t.seconds = (one ? Number(d.readBigUInt64BE(24)) : d.readUInt32BE(16)) / t.scale; }
        else if (n === "hdlr") t.kind ??= d.toString("latin1", 8, 12);
        else if (n === "stsd") { t.codec = d.toString("latin1", 12, 16); if (t.kind === "vide") { t.width = d.readUInt16BE(40); t.height = d.readUInt16BE(42); } }
        else if (n === "stsz") t.frames = d.readUInt32BE(8);
        else if (n === "stts") t.steps = d.readUInt32BE(4);
      });
      deep(trak); });
    const video = tracks.find((t) => t.kind === "vide");
    if (!video) throw new Error(`${basename(file)} has no picture`);
    if (top.includes("moof") || !(video.frames > 0 && video.seconds > 0)) throw new Error(`${basename(file)} is a fragmented MP4 without a full list of frames. Convert it first: ffmpeg -i in.mp4 -c copy -movflags +faststart out.mp4`);
    return { width: video.width, height: video.height, codec: video.codec, seconds: video.seconds, frames: video.frames, fps: video.frames / video.seconds, evenSpeed: video.steps === 1, sound: tracks.some((t) => t.kind === "soun"), startsAtOnce: top.indexOf("moov") < top.indexOf("mdat"), megabytes: end / 1e6 };
  } finally { closeSync(fd); }
}

/** Black, still and flashing pictures from small brightness maps, one row per frame. Flashing follows WCAG 2.2: a tenth of full
 *  brightness, dark side under .8, over a quarter of a 10 degree field, which is about 1/36 of the screen. A first filter, not a medical test. */
export function judge(frames, fps, every = true) {
  const mean = frames.map((f) => f.reduce((a, v) => a + v, 0) / f.length), runs = (test) => { const out = []; let a = -1; for (let i = 0; i <= frames.length; i++) { if (i < frames.length && test(i)) { if (a < 0) a = i; } else if (a >= 0) { out.push([a / fps, i / fps]); a = -1; } } return out; };
  const black = runs((i) => mean[i] < .004), still = runs((i) => i > 0 && frames[i].every((v, c) => Math.abs(v - frames[i - 1][c]) < .002)).map(([a, b]) => [a - 1 / fps, b]).filter(([a, b]) => b - a > 1 - 1e-6);
  let worst = 0;
  if (every && frames.length) {
    // Each cell counts its own swings, so that a moving edge is not taken for a flash. The answer is what enough cells do in the same second.
    const n = frames[0].length, edge = Float64Array.from(frames[0]), way = new Int8Array(n), turns = Array.from({ length: n }, () => []), first = new Int32Array(n), past = new Int32Array(n);
    frames.forEach((f, i) => { for (let c = 0; c < n; c++) {
      const d = f[c] - edge[c], s = Math.sign(d);
      if (s === way[c]) edge[c] = f[c]; else if (Math.abs(d) >= .1 && Math.min(f[c], edge[c]) < .8) { turns[c].push(i); way[c] = s; edge[c] = f[c]; }
    } });
    for (let i = 0; i < frames.length; i++) {
      const count = [];
      for (let c = 0; c < n; c++) { const t = turns[c]; while (first[c] < t.length && t[first[c]] < i) first[c]++; while (past[c] < t.length && t[past[c]] < i + fps) past[c]++; const k = (past[c] - first[c]) >> 1; count[k] = (count[k] ?? 0) + 1; }
      for (let k = count.length - 1, sum = 0; k > worst; k--) { sum += count[k] ?? 0; if (sum >= n / 36) worst = k; }
    }
  }
  return { black, still, flashesInOneSecond: every ? worst : null };
}

// ------------------------------------------------------------------ Chrome
const PLACES = [process.env.CHROME, "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge", "/usr/bin/google-chrome", "/usr/bin/google-chrome-stable", "/usr/bin/microsoft-edge", "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe", "C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe"];
const KINDS = { ".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".mjs": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8", ".json": "application/json", ".svg": "image/svg+xml", ".png": "image/png", ".jpg": "image/jpeg", ".webp": "image/webp", ".mp4": "video/mp4", ".woff2": "font/woff2", ".glb": "model/gltf-binary", ".wasm": "application/wasm" };

const SIGNALS = ["SIGINT", "SIGTERM", "SIGHUP"];
async function browser(root, routes, size, work) {
  const chrome = PLACES.find((p) => p && existsSync(p)); if (!chrome) throw new Error("Chrome was not found. Set CHROME to its path");
  root = realpathSync(root);
  const server = createServer((q, r) => {
    let path; try { path = decodeURIComponent(new URL(q.url, "http://x").pathname); } catch { return r.writeHead(400).end(); }
    if (q.headers.host !== `127.0.0.1:${server.address().port}`) return r.writeHead(403).end();
    if (routes[path]) return routes[path](q, r);
    let file; try { file = realpathSync(join(root, path)); } catch { return r.writeHead(404).end(); }
    if (!file.startsWith(root + sep) || !statSync(file).isFile() || file.slice(root.length).split(sep).some((p) => p.startsWith("."))) return r.writeHead(404).end();
    send(q, r, file);
  });
  server.on("clientError", (_, s) => s.destroy()); await new Promise((ok) => server.listen(0, "127.0.0.1", ok));
  const home = mkdtempSync(join(tmpdir(), "record-")), child = spawn(chrome, ["--headless=new", "--remote-debugging-port=0", `--user-data-dir=${home}`, "--no-first-run", "--no-default-browser-check", "--disable-background-networking", "--disable-extensions", "--force-color-profile=srgb", "--mute-audio", "about:blank"], { stdio: ["ignore", "ignore", "pipe"] });
  const gone = new Promise((ok) => child.once("exit", ok)), stop = () => child.kill(); for (const s of SIGNALS) process.once(s, stop);
  let ws;
  try {
    const url = await within(20, "Chrome did not start", new Promise((ok, no) => { let text = ""; child.stderr.on("data", (d) => { text += d; const m = text.match(/ws:\/\/\S+/); if (m) ok(m[0]); }); child.once("exit", () => no(new Error("Chrome closed at once"))); child.once("error", no); }));
    ws = new WebSocket(url); await within(10, "Chrome does not answer", new Promise((ok, no) => { ws.onopen = ok; ws.onerror = () => no(new Error("Chrome refused the connection")); }));
    let id = 0; const open = new Map(), faults = [];
    ws.onmessage = ({ data }) => { const m = JSON.parse(data); if (m.id) { open.get(m.id)?.(m); open.delete(m.id); } else if (m.method === "Runtime.exceptionThrown") faults.push(m.params.exceptionDetails.exception?.description ?? m.params.exceptionDetails.text); else if (m.method === "Page.javascriptDialogOpening") call("Page.handleJavaScriptDialog", { accept: false }, m.sessionId).catch(() => {}); };
    ws.onclose = () => { for (const f of open.values()) f({ error: { message: "Chrome closed" } }); open.clear(); };
    const call = (method, params = {}, sessionId) => new Promise((ok, no) => { if (ws.readyState !== 1) return no(new Error("Chrome closed")); open.set(++id, (m) => m.error ? no(new Error(m.error.message)) : ok(m.result)); ws.send(JSON.stringify({ id, method, params, sessionId })); });
    const { targetId } = await call("Target.createTarget", { url: "about:blank" }), { sessionId } = await call("Target.attachToTarget", { targetId, flatten: true }), page = (m, p) => call(m, p, sessionId);
    await page("Runtime.enable"); await page("Page.enable"); await page("Emulation.setDeviceMetricsOverride", { width: size[0], height: size[1], deviceScaleFactor: 1, mobile: false });
    const run = async (fn, ...args) => { const r = await page("Runtime.evaluate", { expression: `(${fn})(...${JSON.stringify(args)})`, awaitPromise: true, returnByValue: true }); if (r.exceptionDetails) throw new Error([r.exceptionDetails.exception?.description ?? r.exceptionDetails.text, ...faults].join("\n")); return r.result.value; };
    return await work({ go: (path) => page("Page.navigate", { url: `http://127.0.0.1:${server.address().port}${path}` }), run, faults });
  } finally {
    ws?.close(); child.kill(); await Promise.race([gone, new Promise((ok) => setTimeout(ok, 4000).unref())]); if (child.exitCode === null && child.signalCode === null) child.kill("SIGKILL");
    for (const s of SIGNALS) process.off(s, stop); server.closeAllConnections(); server.close(); rmSync(home, { recursive: true, force: true, maxRetries: 5, retryDelay: 100 });
  }
}
const within = (seconds, text, job) => { let timer; return Promise.race([job, new Promise((_, no) => { timer = setTimeout(() => no(new Error(text)), seconds * 1000); })]).finally(() => clearTimeout(timer)); };
const take = (q) => new Promise((ok, no) => { const parts = []; q.on("data", (d) => parts.push(d)); q.on("end", () => ok(Buffer.concat(parts))); q.on("error", no); });
function send(q, r, file) {
  const size = statSync(file).size, m = /^bytes=(\d+)-(\d*)$/.exec(q.headers.range ?? ""), a = m ? Number(m[1]) : 0, b = m && m[2] ? Math.min(Number(m[2]), size - 1) : size - 1;
  if (m && a > b) return r.writeHead(416).end();
  r.writeHead(m ? 206 : 200, { "Content-Type": KINDS[extname(file).toLowerCase()] ?? "application/octet-stream", "Content-Length": size ? b - a + 1 : 0, "Accept-Ranges": "bytes", "Cache-Control": "no-store", ...(m && { "Content-Range": `bytes ${a}-${b}/${size}` }) });
  if (size) createReadStream(file, { start: a, end: b }).on("error", () => r.destroy()).pipe(r); else r.end();
}

// These run inside the page.
const ready = async () => { for (let i = 0; !window.film; i++) { if (i > 300) throw new Error("The page did not set window.film within 30 s"); await new Promise((ok) => setTimeout(ok, 100)); } await window.film.ready; await document.fonts.ready; return window.film.duration; };
const paint = () => {
  window.__frame = (w, h, t, open, blur) => {
    const f = window.film, c = window.__c ??= Object.assign(document.createElement("canvas"), { width: w, height: h }), g = window.__g ??= c.getContext("2d", { alpha: false, willReadFrequently: false });
    if (!window.__sized) { f.size?.(w, h); window.__sized = true; }
    const one = window.__one ??= Object.assign(document.createElement("canvas"), { width: w, height: h }).getContext("2d", { alpha: false });
    for (let i = 0; i < blur; i++) {
      f.draw(Math.min(f.duration, t + open * i / blur));
      one.fillStyle = "#000"; one.fillRect(0, 0, w, h); one.drawImage(f.canvas, 0, 0, w, h);       // see-through parts become black, never the frame before
      g.globalAlpha = 1 / (i + 1); g.drawImage(one.canvas, 0, 0);
    }
    g.globalAlpha = 1; f.overlay?.(g, w, h, t); return c;
  };
};
const picture = async (w, h, t) => { const c = window.__frame(w, h, t, 0, 1), blob = await new Promise((ok) => c.toBlob(ok, "image/png")); await fetch("/__out", { method: "POST", body: blob }); };
const encode = async (w, h, fps, from, to, blur, bits, codec) => {
  if (!window.VideoEncoder) throw new Error("This browser cannot write video");
  const s = window.__enc ??= { parts: [], sizes: [], keys: [], n: 0 };
  if (!s.enc) {
    const config = { codec, width: w, height: h, bitrate: bits, framerate: fps, latencyMode: "quality", avc: { format: "avc" } };
    if (!(await VideoEncoder.isConfigSupported(config)).supported) throw new Error(`This browser cannot write H.264 at ${w}x${h}. Use installed Chrome, or a smaller size`);
    s.enc = new VideoEncoder({ error: (e) => { s.error = e; }, output: (chunk, meta) => {
      if (meta?.decoderConfig?.description) { const d = meta.decoderConfig.description; s.config ??= [...new Uint8Array(d.buffer ?? d, d.byteOffset ?? 0, d.byteLength)]; s.color ??= meta.decoderConfig.colorSpace?.toJSON?.() ?? {}; }
      if (chunk.timestamp !== Math.round(s.n * 1e6 / fps)) s.error ??= new Error("The browser changed the order of the frames");
      const b = new Uint8Array(chunk.byteLength); chunk.copyTo(b); s.parts.push(b); s.sizes.push(b.length); if (chunk.type === "key") s.keys.push(s.n); s.n++; } });
    s.enc.configure(config);
  }
  for (let i = from; i < to; i++) {
    const v = new VideoFrame(window.__frame(w, h, i / fps, .5 / fps, blur), { timestamp: Math.round(i * 1e6 / fps), duration: Math.round(1e6 / fps) });
    s.enc.encode(v, { keyFrame: i % Math.max(1, Math.round(fps / 2)) === 0 }); v.close();
    while (s.enc.encodeQueueSize > 4 && !s.error) await new Promise((ok) => setTimeout(ok, 2));
    if (s.error) throw s.error;
  }
};
const finish = async () => { const s = window.__enc; await s.enc.flush(); if (s.error) throw s.error; await fetch("/__out", { method: "POST", body: new Blob(s.parts) }); return { sizes: s.sizes, keys: s.keys, config: s.config, color: s.color }; };
const look = async (times, picks) => {
  const v = Object.assign(document.createElement("video"), { muted: true, preload: "auto", src: "/__film" }), done = (name) => new Promise((ok, no) => { v.addEventListener(name, ok, { once: true }); v.addEventListener("error", () => no(new Error(`Chrome cannot play this file: ${v.error?.message}`)), { once: true }); });
  await done("loadeddata"); const w = v.videoWidth, h = v.videoHeight;      // as shown: phones store tall films lying on their side
  const small = Object.assign(document.createElement("canvas"), { width: 64, height: 36 }), g = small.getContext("2d", { willReadFrequently: true }), linear = Array.from({ length: 256 }, (_, i) => { const c = i / 255; return c <= .04045 ? c / 12.92 : ((c + .055) / 1.055) ** 2.4; });
  const go = async (t) => { t = Math.min(t, v.duration - .0005); if (Math.abs(v.currentTime - t) < 1e-6) return; const s = done("seeked"); v.currentTime = t; await s; };
  const maps = [];
  for (const t of times) { await go(t); g.drawImage(v, 0, 0, 64, 36); const d = g.getImageData(0, 0, 64, 36).data, m = []; for (let i = 0; i < d.length; i += 4) m.push(Math.round((.2126 * linear[d[i]] + .7152 * linear[d[i + 1]] + .0722 * linear[d[i + 2]]) * 1e4) / 1e4); maps.push(m); }
  if (picks) {
    const cols = w > h ? 4 : 6, tw = w > h ? 400 : 240, th = Math.round(tw * h / w), rows = Math.ceil(picks.length / cols), c = Object.assign(document.createElement("canvas"), { width: cols * tw, height: rows * (th + 24) }), x = c.getContext("2d");
    x.fillStyle = "#111"; x.fillRect(0, 0, c.width, c.height); x.fillStyle = "#fff"; x.font = "14px monospace"; x.textBaseline = "middle";
    for (const [i, t] of picks.entries()) { await go(t); const a = i % cols * tw, b = Math.floor(i / cols) * (th + 24); x.drawImage(v, a + 2, b + 2, tw - 4, th - 4); x.fillText(`${t.toFixed(2)} s`, a + 8, b + th + 11); }
    await fetch("/__out", { method: "POST", body: await new Promise((ok) => c.toBlob(ok, "image/jpeg", .88)) });
  }
  return { maps, width: w, height: h };
};

export async function record(page, out, { size = [1920, 1080], fps = 30, blur = 1, mbps, at, replace = false, log = () => {} } = {}) {
  page = resolve(page); out = resolve(out); const still = extname(out).toLowerCase() === ".png", [w, h] = size;
  if (!existsSync(page)) throw new Error(`${page} does not exist`);
  if (!still && extname(out).toLowerCase() !== ".mp4") throw new Error("The result must be .mp4 or .png");
  if (!existsSync(dirname(out))) throw new Error(`${dirname(out)} does not exist`);
  if (existsSync(out) && !replace) throw new Error(`${out} exists. Choose another name or add --replace`);
  if (![w, h].every((v) => Number.isInteger(v) && v >= 64 && v <= 7680) || (!still && (w % 2 || h % 2 || w * h > 4096 * 2304))) throw new Error("Give an even size from 64x64, up to 4K for films and 8K for pictures");
  if (!(fps >= 1 && fps <= 60) || !(Number.isInteger(blur) && blur >= 1 && blur <= 32) || (mbps !== undefined && !(mbps > 0 && mbps <= 200))) throw new Error("Frames per second go from 1 to 60, blur from 1 to 32, mbps up to 200");
  const rate = w * h * fps, codec = `avc1.6400${w * h <= 1920 * 1088 && rate <= 1920 * 1088 * 30 ? "28" : w * h <= 1920 * 1088 ? "2a" : rate <= 4096 * 2304 * 30 ? "33" : "34"}`, bits = (mbps ?? Math.max(2, rate / (1920 * 1080 * 30) * 12)) * 1e6;
  let got; const routes = { "/__out": async (q, r) => { got = await take(q); r.writeHead(204).end(); } };
  return browser(dirname(page), routes, size, async ({ go, run, faults }) => {
    await within(30, "The page did not load within 30 s", (async () => {
      await go("/" + encodeURIComponent(basename(page)));
      while (!(await run(() => document.readyState === "complete" && location.pathname.length > 1).catch((e) => { if (e.message === "Chrome closed") throw e; return false; }))) await new Promise((ok) => setTimeout(ok, 100));
    })());
    const duration = await within(60, ["The film was not ready within 60 s", ...faults].join("\n"), run(ready)); await run(paint);
    if (!(duration > 0 && duration <= 600)) throw new Error("A film lasts up to 600 s. Record longer ones in parts");
    if (still) { if (!(at >= 0 && at <= duration)) throw new Error(`Give --at from 0 to ${duration}`); await within(120, "The picture took over 2 minutes", run(picture, w, h, at)); }
    else {
      const total = Math.max(1, Math.round(duration * fps)), step = Math.max(1, Math.round(fps / 2));
      for (let i = 0; i < total; i += step) { await within(120, "Half a second of film took over 2 minutes. Make the scene or the size smaller", run(encode, w, h, fps, i, Math.min(total, i + step), blur, bits, codec)); log(Math.min(total, i + step), total); }
      const made = await within(120, "The film could not be finished", run(finish));
      if (made.sizes.length !== total) throw new Error(`Only ${made.sizes.length} of ${total} frames were written`);
      got = mp4({ width: w, height: h, fps, config: Buffer.from(made.config), sizes: made.sizes, keys: made.keys, data: got, color: made.color });
    }
    if (faults.length) throw new Error(`The page has faults:\n${faults.join("\n")}`);
    writeFileSync(out, got, { flag: replace ? "w" : "wx" }); return still ? { file: out, width: w, height: h } : { file: out, ...readMp4(out) };
  });
}

export async function check(film, sheet, { replace = false } = {}) {
  film = resolve(film); if (sheet) { sheet = resolve(sheet); if (!/\.jpe?g$/i.test(sheet)) throw new Error("The sheet must be a .jpg file"); if (!existsSync(dirname(sheet))) throw new Error(`${dirname(sheet)} does not exist`); }
  const info = readMp4(film), every = info.frames <= 1800, n = every ? info.frames : 900, times = Array.from({ length: n }, (_, i) => (i + .5) * info.seconds / n), picks = sheet && Array.from({ length: 16 }, (_, i) => (i + .5) * info.seconds / 16);
  if (sheet && existsSync(sheet) && !replace) throw new Error(`${sheet} exists. Choose another name or add --replace`);
  let got; const routes = { "/__film": (q, r) => send(q, r, film), "/__page": (_, r) => r.writeHead(200, { "Content-Type": "text/html" }).end("<!doctype html>"), "/__out": async (q, r) => { got = await take(q); r.writeHead(204).end(); } }, maps = [];
  await browser(dirname(film), routes, [1280, 720], async ({ go, run }) => {
    await go("/__page"); await new Promise((ok) => setTimeout(ok, 200));
    for (let i = 0; i < n; i += 150) {
      const seen = await within(120, "Chrome needs too long to read this film", run(look, times.slice(i, i + 150), i + 150 >= n ? picks : null));
      maps.push(...seen.maps); Object.assign(info, { width: seen.width, height: seen.height });      // the size as shown, after any rotation
    }
  });
  if (sheet) writeFileSync(sheet, got, { flag: replace ? "w" : "wx" });
  return { ...info, ...judge(maps, n / info.seconds, every) };
}

// ------------------------------------------------------------------ Command line
if (process.argv[1] && import.meta.url === pathToFileURL(realpathSync(process.argv[1])).href) {
  const plain = [], opt = {}; const args = process.argv.slice(2);
  while (args.length) { const a = args.shift(); if (a === "--replace") opt.replace = true; else if (a.startsWith("--")) opt[a.slice(2)] = args.shift(); else plain.push(a); }
  const num = (k) => opt[k] === undefined ? undefined : Number(opt[k]), unknown = Object.keys(opt).filter((k) => !["size", "fps", "blur", "mbps", "at", "replace"].includes(k));
  try {
    if (unknown.length || plain.length < 2) throw new Error(`${unknown.length ? `Unknown: --${unknown[0]}. ` : ""}Use: record.mjs page.html film.mp4 [--size 1920x1080] [--fps 30] [--blur 8] [--mbps 12], record.mjs page.html still.png --at 2.5, or record.mjs check film.mp4 [sheet.jpg]`);
    const result = plain[0] === "check" ? await check(plain[1], plain[2], opt)
      : await record(plain[0], plain[1], { ...(opt.size && { size: opt.size.split("x").map(Number) }), ...(opt.fps && { fps: num("fps") }), ...(opt.blur && { blur: num("blur") }), mbps: num("mbps"), at: num("at"), replace: opt.replace, log: (a, b) => process.stderr.write(`\r${a} of ${b} frames${a === b ? "\n" : ""}`) });
    console.log(JSON.stringify(result, null, 2));
  } catch (e) { console.error(e.message); process.exitCode = 1; }
}
