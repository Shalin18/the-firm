// Camera moves, captions, MP4 tables and picture checks, without a browser. Run: node --test tests/film_test.mjs
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { existsSync, mkdtempSync, readdirSync, readFileSync, symlinkSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";
const assets = new URL("../skills/firm/assets/", import.meta.url), { mp4, readMp4, judge, record, check } = await import(new URL("record.mjs", assets));
const { film, orbit, glide, view, rng, captions } = await import("data:text/javascript," + encodeURIComponent(readFileSync(new URL("film.js", assets), "utf8")));
const near = (a, b, e = 1e-6) => assert.ok(Math.abs(a - b) < e, `${a} is not ${b}`), A = { from: [0, -20, 5], look: [0, 0, 3] }, B = { from: [10, -20, 5], look: [0, 0, 3] };

test("the camera follows its keys, and time alone decides the picture", () => {
  const f = film([{ seconds: 4, lens: 35, keys: [A, B] }, { seconds: 2, keys: [B] }]);
  assert.equal(f.duration, 6); assert.deepEqual(f.at(0).from, A.from); near(f.at(2).from[0], 5); near(f.at(3.999999).from[0], 10, 1e-4);
  assert.equal(f.at(4).index, 1); assert.equal(f.at(99).index, 1); f.at(5); assert.deepEqual(f.at(1), f.at(1));
  assert.equal(f.at(0).black, 1); assert.equal(f.at(3).black, 0); near(f.at(6).black, 1);
  const three = film([{ seconds: 1, ease: "steady", keys: [A, { ...B, at: .3 }, { ...A, at: 1 }].map((k, i) => ({ at: 0, ...k, ...(i ? {} : { at: 0 }) })) }]); near(three.at(.3).from[0], 10);
  const zoom = film([{ seconds: 1, ease: "steady", keys: [{ ...A, lens: 20 }, { ...A, lens: 20 }, { ...A, lens: 200 }] }]); for (let t = 0; t <= 1; t += .01) assert.ok(zoom.at(t).lens >= 20 && zoom.at(t).lens <= 200);
  let last = 0; for (let u = 0; u <= 1.0001; u += .01) { const v = glide(u); assert.ok(v >= last - 1e-12); last = v; } near(glide(.5), .5); near(glide(1), 1);
});
test("lenses match a photographer's tables", () => { near(view(24, 1.5), 53.13, .01); near(view(50, 1.5), 26.99, .01); near(view(85, 1.5), 16.07, .01); near(view(50, 2 / 3), 39.6, .01); });
test("an orbit keeps its distance and speed", () => {
  const f = film([{ seconds: 5, ease: "steady", keys: orbit({ around: [3, 4, 2], radius: 10, height: 6, start: 180, end: 90 }) }]), d = [];
  near(f.at(0).from[1], -6); near(f.at(5).from[0], 13);
  for (let i = 0; i < 50; i++) { const a = f.at(i / 10).from, b = f.at((i + 1) / 10).from; near(Math.hypot(a[0] - 3, a[1] - 4), 10, .02); d.push(Math.hypot(a[0] - b[0], a[1] - b[1])); }
  assert.ok(Math.max(...d) / Math.min(...d) < 1.05);
});
test("bad shots are refused, weak ones are named", () => {
  for (const bad of [[], [{ seconds: 0, keys: [A] }], [{ seconds: 1, keys: [] }], [{ seconds: 1, keys: [{ from: [0, NaN, 0], look: [0, 0, 0] }] }], [{ seconds: 1, keys: [{ ...A, at: 0 }, { ...B, at: 0 }] }], [{ seconds: 1, ease: "x", keys: [A] }]]) assert.throws(() => film(bad));
  assert.deepEqual(film([{ seconds: 4, title: "Two words", keys: [A, B] }]).faults(), []);
  const say = (s) => film(s).faults().join();
  assert.match(say([{ seconds: 1, title: "A title with far too many words", keys: [A] }]), /too short to read/); assert.match(say([{ seconds: 1.8, title: "Two words", keys: [A] }]), /too short to read/);
  assert.match(say([{ seconds: 3, keys: [{ ...A, from: [0, -9, -1] }] }]), /below the ground/);
  assert.match(say([{ seconds: 2, keys: [A, { from: A.from, look: [20, -20, 3] }] }]), /turns past/);
  const pan = [{ seconds: 5, lens: 40, keys: [{ from: [0, 0, 2], look: [0, 10, 2] }, { from: [0, 0, 2], look: [10, 10, 2] }] }]; assert.deepEqual(film(pan).faults(), []); assert.match(film(pan, { aspect: 9 / 16 }).faults().join(), /turns past/);
  assert.match(say([{ seconds: 2, keys: [A] }, { seconds: 2, keys: [{ from: [1, -20, 5], look: A.look }] }]), /looks like a mistake/);
});
test("random numbers repeat", () => { const a = rng(7), b = rng(7), v = Array.from({ length: 500 }, a); assert.deepEqual(v, Array.from({ length: 500 }, b)); near(v.reduce((x, y) => x + y) / 500, .5, .05); });
test("captions", () => { assert.equal(captions([[0, 1.5, "Gas < 20%"], [3661.25, 3663, "End"]]), "WEBVTT\n\n00:00:00.000 --> 00:00:01.500\nGas &lt; 20%\n\n01:01:01.250 --> 01:01:03.000\nEnd\n"); for (const bad of [[[1, 1, "x"]], [[0, 2, "x"], [1, 3, "y"]], [[0, 1, " "]]]) assert.throws(() => captions(bad)); });
test("the MP4 tables can be read back, and broken files are refused", () => {
  const dir = mkdtempSync(join(tmpdir(), "film-")), file = join(dir, "a.mp4"), sizes = [500, 40, 30, 600, 20], data = Buffer.alloc(1190, 7), made = mp4({ width: 640, height: 360, fps: 29.97, config: Buffer.from([1, 100, 0, 40]), sizes, keys: [0, 3], data });
  try {
    writeFileSync(file, made); const r = readMp4(file);
    assert.deepEqual([r.width, r.height, r.frames, r.codec, r.sound, r.startsAtOnce, r.evenSpeed], [640, 360, 5, "avc1", false, true, true]); near(r.fps, 29.97, 1e-6);
    const at = made.readUInt32BE(made.indexOf("stco") + 12); assert.ok(made.subarray(at).equals(data));                 // the table points at the first frame
    writeFileSync(file, Buffer.concat([made, Buffer.from([0, 0, 0, 8]), Buffer.from("moof")])); assert.throws(() => readMp4(file), /fragmented/);
    for (const cut of [made.subarray(0, 900), Buffer.from("no film at all"), Buffer.alloc(0)]) { writeFileSync(file, cut); assert.throws(() => readMp4(file)); }
  } finally { rmSync(dir, { recursive: true }); }
});
test("flashing, black and still pictures are found", () => {
  const flat = (v, n = 2304) => Array(n).fill(v), blink = (hz, dark = 0, light = 1, cells = 2304) => Array.from({ length: 60 }, (_, i) => flat(dark).map((v, c) => c < cells && Math.floor(i / 30 * hz * 2) % 2 ? light : v));
  assert.equal(judge(blink(5), 30).flashesInOneSecond >= 4, true); assert.equal(judge(blink(2), 30).flashesInOneSecond <= 2, true);
  assert.equal(judge(blink(5, .5, .55), 30).flashesInOneSecond, 0); assert.equal(judge(blink(5, 0, 1, 40), 30).flashesInOneSecond, 0); assert.equal(judge(blink(5, .85, 1), 30).flashesInOneSecond, 0);
  assert.equal(judge(blink(5), 30, false).flashesInOneSecond, null);
  const r = judge([...Array(30).fill(flat(0)), ...Array(45).fill(flat(.5))], 30); near(r.black[0][1], 1); assert.equal(r.still.length, 2);
});
test("the command says what is wrong and never overwrites", () => {
  const run = (...a) => spawnSync(process.execPath, [fileURLToPath(new URL("record.mjs", assets)), ...a], { encoding: "utf8" }), page = fileURLToPath(new URL("film-example.html", assets));
  for (const [args, words] of [[[], /Use:/], [["none.html", "x.mp4"], /does not exist/], [[page, "x.gif"], /must be/], [[page, page.replace("film-example.html", "x.mp4"), "--size", "641x360"], /even size/], [[page, "x.mp4", "--speed", "2"], /Unknown/], [["check", page], /damaged|not a finished/]]) { const r = run(...args); assert.equal(r.status, 1); assert.match(r.stderr, words); }
});

// With a real browser, where Chrome is installed. The page draws a white bar whose place is the frame number.
const chrome = [process.env.CHROME, "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", "/usr/bin/google-chrome"].some((p) => p && existsSync(p));
test("real films in a real browser", { skip: !chrome && "Chrome is not installed" }, async (t) => {
  const dir = mkdtempSync(join(tmpdir(), "film-")), put = (name, script) => { writeFileSync(join(dir, name), `<canvas id=c width=320 height=180></canvas>${script}`); return join(dir, name); }, left = () => readdirSync(tmpdir()).filter((n) => n.startsWith("record-")).length, before = left();
  const start = "<script>const g=c.getContext('2d');window.film={duration:1,canvas:c,draw(t){", end = "}}</script>", quick = { size: [320, 180], fps: 20 };
  try {
    await Promise.all([
      t.test("a see-through canvas leaves no trace of earlier frames", async () => {
        const r = await record(put("bar.html", `${start}g.clearRect(0,0,320,180);g.fillStyle='#fff';g.fillRect(Math.floor(t*20+.001)*16,0,16,180)${end}`), join(dir, "bar.mp4"), quick); assert.deepEqual([r.frames, r.seconds, r.fps], [20, 1, 20]);
        const c = await check(r.file, join(dir, "bar.jpg")); assert.deepEqual([c.black, c.still, c.flashesInOneSecond], [[], [], 1], "the bar lights each place once and goes; a trace would stay lit and count 0"); assert.ok(readFileSync(join(dir, "bar.jpg")).length > 2000);
        await assert.rejects(check(r.file, r.file, { replace: true }), /\.jpg/); await assert.rejects(record(join(dir, "bar.html"), r.file, quick), /exists/);
      }),
      t.test("flashing is found, and sizes above full HD work", async () => { const r = await record(put("flash.html", `${start}g.fillStyle=Math.floor(t*10+.001)%2?'#fff':'#000';g.fillRect(0,0,320,180)${end}`), join(dir, "flash.mp4"), { size: [2560, 1440], fps: 30 }); assert.equal((await check(r.file)).flashesInOneSecond, 4); }),
      t.test("broken addresses, messages and hidden files do no harm", async () => {
        writeFileSync(join(dir, ".env"), "secret"); symlinkSync(join(dir, ".env"), join(dir, "open.txt"));
        const page = put("odd.html", `<img src="100%.png"><script>alert(1)</script>${start}g.fillStyle=window.leak?'#f00':'#0f0';g.fillRect(0,0,320,180)},ready:fetch('open.txt').then((r)=>{if(r.ok)throw new Error('leak')})}</script>`);
        assert.equal((await record(page, join(dir, "odd.png"), { ...quick, at: 0 })).width, 320);
      }),
      t.test("a page with a fault says so and leaves no file", async () => { await assert.rejects(record(put("bad.html", `${start}if(t>.5)throw new Error('broken here')${end}`), join(dir, "bad.mp4"), quick), /broken here/); assert.ok(!existsSync(join(dir, "bad.mp4"))); }),
    ]);
    assert.equal(left(), before);                                       // nothing stays behind
  } finally { rmSync(dir, { recursive: true, force: true }); }
});
