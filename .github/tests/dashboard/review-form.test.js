import test from "node:test";
import assert from "node:assert/strict";
import { reviewForm } from "../../../docs/assets/dashboard/review-form.js";
import { ledgerView } from "../../../docs/assets/dashboard/review-ledger.js";

const draft = { agreement: "", criticality: "", side: "", option: "", comment: "", stale: false };
const comments = { review_url: "https://github.com/org/repo/discussions/new?category=general" };
const legends = (html) => [...html.matchAll(/<legend>(.*?) <small>(.*?)<\/small>/g)].map((m) => `${m[1]} (${m[2]})`);

test("every finding asks the same two required questions; only the optional one follows the finding", () => {
  const required = ["Do you agree with this finding? (Required)", "Is this finding critical if an analysis use this variable (Required)"];
  assert.deepEqual(legends(reviewForm({}, draft)), [...required, "Which source is right? (Optional)"]);
  assert.deepEqual(legends(reviewForm({ choices: ["A", "B"] }, draft)), [...required, "Which option do you recommend? (Optional)"]);
  assert.deepEqual(legends(reviewForm({ choices: [] }, draft)), required);
  assert.doesNotMatch(reviewForm({ choices: ["A"] }, draft), /checked/);
});

test("saved answers and text are restored escaped, with IDs that stay unique on one page", () => {
  const html = reviewForm({ choices: ['Use "A" <b>'] }, { ...draft, agreement: "agree", option: 'Use "A" <b>', comment: "</textarea><b>" }, { comments, id: "one", prefix: "one" });
  assert.match(html, /value="agree" checked/);
  assert.match(html, /value="Use &quot;A&quot; &lt;b&gt;" checked/);
  assert.doesNotMatch(html, /<\/textarea><b>|<b>/);
  assert.match(html, /<form id="one"[^]*for="one-review-comment"[^]*id="one-github-comment"/);
});

test("one action shares the review: the GitHub composer when configured, otherwise a copy", () => {
  assert.match(reviewForm({}, draft, { comments }), /type="submit">Submit review on GitHub</);
  assert.match(reviewForm({}, draft), /type="submit">Copy review</);
});

test("the ledger counts all findings and offers the hand-over once a review has started", () => {
  const counts = { listed: 3, started: 0, drafts: 0, reviewed: 0, shared: 0, stale: 0 };
  const empty = ledgerView(counts, { reviewed: 0, total: 17, scope: "in this tab" });
  assert.match(empty, /0 of 17 reviewed in this tab<\/strong> <span>\(0 of 3 listed started\)/);
  assert.equal(empty.match(/disabled/g).length, 2);
  const started = ledgerView({ ...counts, started: 2, drafts: 1, reviewed: 1, stale: 1 }, { reviewed: 1, total: 17 });
  assert.match(started, /1 with both decisions; 1 draft; 1 with changed evidence/);
  assert.doesNotMatch(started, /disabled/);
});
