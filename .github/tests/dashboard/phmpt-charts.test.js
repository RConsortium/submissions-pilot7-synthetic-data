// PHMPT overview charts (docs/assets/phmpt/charts.js): the tooltip of a stacked bar.
// Seam: the module's pure functions; the bar below is invented.
import test from "node:test";
import assert from "node:assert/strict";
import { activeIndex, placeTip, tipModel } from "../../../docs/assets/phmpt/charts.js";

const segments = [
  { key: "phmpt-c-full", value: "8 datasets", name: "Fully reproduced", share: "88.9%", meaning: "Every cell matches." },
  { key: "phmpt-c-defect", value: "1 dataset", name: "Submitted-file defect", share: "11.1%", meaning: "A malformed cell." },
];

test("the tooltip lists every segment of the bar and the meaning of the one under the pointer", () => {
  const m = tipModel({ title: "Cut A", total: "9 datasets" }, segments, 1);
  assert.equal(m.title, "Cut A");
  assert.equal(m.total, "9 datasets");
  assert.deepEqual(m.rows.map((r) => [r.value, r.name, r.share, r.active]),
    [["8 datasets", "Fully reproduced", "88.9%", false], ["1 dataset", "Submitted-file defect", "11.1%", true]]);
  assert.equal(m.meaning, "A malformed cell.");
});

test("on keyboard focus no segment is active and no meaning is shown", () => {
  const m = tipModel({ title: "Cut A" }, segments);
  assert.ok(m.rows.every((r) => !r.active));
  assert.equal(m.meaning, "");
  assert.equal(m.total, "");
});

test("the active segment is the one under the pointer, else the nearest, and none outside the bar", () => {
  const bar = { left: 0, right: 100 };
  const boxes = [{ left: 0, right: 60 }, { left: 62, right: 63 }, { left: 65, right: 100 }];
  assert.equal(activeIndex(boxes, 30, bar), 0);
  assert.equal(activeIndex(boxes, 62.5, bar), 1, "a 1px segment can be hit");
  assert.equal(activeIndex(boxes, 61, bar), 0, "in a gap, the nearest segment");
  assert.equal(activeIndex(boxes, 150, bar), -1, "past the end of a short bar");
  assert.equal(activeIndex([], 30, bar), -1);
});

test("the tooltip stays inside the viewport", () => {
  const view = { width: 400, height: 300 };
  assert.deepEqual(placeTip(10, 10, 100, 50, view), { left: 24, top: 24 });
  assert.deepEqual(placeTip(380, 280, 100, 50, view), { left: 266, top: 216 }, "flips left and up at the edges");
  assert.deepEqual(placeTip(50, 280, 300, 50, view), { left: 64, top: 216 });
  assert.deepEqual(placeTip(20, 20, 600, 50, view), { left: 8, top: 34 }, "wider than the viewport: pinned left");
});
