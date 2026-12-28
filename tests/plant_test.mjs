// The rules in plant.js and motion.js that decide what a view may show. They need no browser and no three.js.
import test from "node:test";
import assert from "node:assert/strict";
import { kindOf, reach, freeSpot, scale, worstAt, clearestView } from "../skills/firm/assets/plant.js";
import { track } from "../skills/firm/assets/motion.js";

const item = (name, w, d, h) => ({ name, x0: 0, y0: 0, z0: 0, x1: w, y1: d, z1: h });

test("a shape needs a name and a size that fit", () => {
  assert.equal(kindOf(item("Export pump", 2, 1, 1.4)), "pump");
  for (const name of ["Pump house", "Compressor building", "", "V-101"]) assert.equal(kindOf(item(name, 4, 3, 3)), null, name);
  assert.equal(kindOf(item("Separator", 5, 2, 3)), "vessel");
  assert.equal(kindOf(item("Separator", 2, 2, 9)), "column");
  assert.equal(kindOf(item("Pipe rack", 3, 3, 5)), null);
  assert.equal(kindOf(item("Pump", .2, .2, .2)), null);
  assert.equal(kindOf(item("Pump", NaN, 1, 1)), null);
  assert.equal(kindOf(item("Pump pit", 2, 1, 1.4)), null);
  assert.equal(kindOf(item("Belt conveyor 3", 20, 1, 1), { conveyor: ["conveyor", "belt"] }), "conveyor");
});

test("distance to a line stops at its ends", () => {
  assert.equal(reach([5, 3, 0], [0, 0, 0], [10, 0, 0]), 3);
  assert.equal(reach([13, 4, 0], [0, 0, 0], [10, 0, 0]), 5);
  assert.equal(reach([0, 2, 0], [0, 0, 0], [0, 0, 0]), 2);
});

test("invented structures stand on free ground or not at all", () => {
  const extent = { x0: 0, y0: 0, x1: 20, y1: 10 }, items = [item("Tank", 9, 10, 4)], spot = freeSpot(extent, items, [[18, 5, 1]], 5, 6, .8);
  assert.ok(spot.x0 >= 9.8 && spot.x1 <= 17.2 && spot.y0 >= 0 && spot.y1 <= 10, JSON.stringify(spot));
  assert.equal(freeSpot(extent, items, [[14, 5, 1]], 8, 9, .8), null);
});

test("a scale never invents a value", () => {
  const s = scale({ min: 0, max: 100, steps: 10 });
  assert.deepEqual([-5, 0, 9.9, 10, 99, 100, 400].map(s.band), [0, 0, 0, 1, 9, 9, 9]);
  for (const v of [NaN, null, undefined, "20", Infinity]) assert.equal(s.css(v), null, String(v));
  assert.throws(() => scale({ min: 5, max: 5 }), /above its min/);
  const dark = [...Array(10).keys()].map((i) => s.color(i).reduce((a, b) => a + b));
  assert.ok(dark.every((v, i) => !i || v < dark[i - 1]));
});

test("a place shows its worst result, and an unknown word is refused", () => {
  const order = ["Missed", "Unknown", "Late", "Seen"], at = (id, x, result) => ({ id, x, y: 0, z: 0, result });
  const { marks, counts } = worstAt([at("a", 1, "Seen"), at("b", 1, "Missed"), at("c", 1, "Late"), at("d", 2, "Unknown")], order);
  assert.deepEqual(marks.map((m) => [m.id, m.cases.length]), [["b", 3], ["d", 1]]);
  assert.deepEqual(counts, { Missed: 1, Unknown: 1, Late: 0, Seen: 0 });
  assert.throws(() => worstAt([at("a", 1, "Fine")], order), /Unknown result/);
  assert.throws(() => worstAt([at("a", NaN, "Seen")], order), /no position/);
});

test("a close-up turns away from what stands in front", () => {
  const wall = { x0: -5, y0: -2, z0: 0, x1: 5, y1: -1, z1: 9 }, open = clearestView([[0, 0, 1]], []), turned = clearestView([[0, 0, 1]], [wall]);
  assert.deepEqual(open, { from: 200, above: 35 });
  assert.ok(Math.cos(turned.from * Math.PI / 180) > -.5, JSON.stringify(turned));
});

test("a track never says more than it knows", () => {
  const k = track([{ t: 0, x: 0, y: 0, state: "full", value: 1 }, { t: 10, x: 10, y: 0, state: "waiting" }, { t: 20, x: 10, y: 0, state: "empty" }, { t: 100, x: 10, y: 9 }], { gap: 30 });
  assert.deepEqual([k.at(5).x, k.at(5).heading, k.at(5).state, k.at(5).value], [5, 90, "full", null]);
  assert.deepEqual([k.at(15).heading, k.at(15).state, k.at(20).state, k.at(100).y], [90, "waiting", "empty", 9]);
  for (const t of [-1, 60, 101, NaN]) assert.equal(k.at(t), null, String(t));
  assert.throws(() => track([{ t: 0, x: 0, y: 0, z: 3 }, { t: 1, x: 0, y: 0 }]), /every point or for none/);
  assert.throws(() => track([]), /at least one/);
  assert.throws(() => track([{ t: 1, x: 0, y: 0 }, { t: 0, x: 0, y: 0 }]), /back in time/);
  assert.throws(() => track([{ t: 1, x: NaN, y: 0 }]), /no time or position/);
});
