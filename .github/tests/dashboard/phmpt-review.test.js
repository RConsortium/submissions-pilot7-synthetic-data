// PHMPT review page (docs/assets/phmpt/review.js): the table of findings, filtering them, finding their record,
// and the pre-filled discussion. Seam: the module's pure functions; the evidence below is invented.
import test from "node:test";
import assert from "node:assert/strict";
import { AGREEMENTS, confirmation, columnRows, columnSummary, columnsTable, discussionLink, evidenceRows, filterColumns, filterFindings,
  findingRecord, findingsTable, itemLabel, resolveRoute, reviewBody, statusOf } from "../../../docs/assets/phmpt/review.js";

const evidence = {
  schema_version: 5,
  meta: { yamaa_commit: "abc1234", source_commit: "def567890123", collected: "2026-01-01",
    define: { source_commit: "0123456789ab", collected: "2025-12-31" } },
  gaps: { "repeated-order": { label: "Repeated codelist `OrderNumber`", title: "Repeated codelist `OrderNumber`. Invented.",
    yamaa_issue: 1 } },
  statuses: { full: { label: "Fully reproduced, every input released", color: "full" },
    "submitted-define defect": { label: "A defect of the submitted define, which yamaa does not copy", color: "defect" } },
  studies: { s: { title: "Study S", sponsor: "X", product: "Y", cuts: { c1: {
    title: "Cut 1", application: "1", sequence: "S1", over: null,
    datasets: [{ dataset: "ADXX", verdict: "exact" }],
    define: { verdict: "MATCH", received: 10, identical: 9, gap_only: 1, no_spec: 0 } } } } },
  findings: [
    { id: "phmpt/s/c1/ADXX", kind: "dataset", study: "s", cut: "c1", dataset: "ADXX", verdict: "exact",
      status: "full", claim: "ADXX reproduces the submitted dataset cell for cell.", page: "findings/s/#c1", ci: "weekly", reproduce: [] },
    { id: "phmpt/s/c1/define/repeated-order", kind: "define-defect", study: "s", cut: "c1", dataset: null,
      verdict: "submitted-define defect", status: "submitted-define defect", claim: "1 define difference comes from a defect of the submitted define.",
      page: "findings/s/#c1", ci: "pull-request", reproduce: [] },
  ],
};
const page = "https://example.org/site/phmpt/review/?x=1#old";
const review = { agreement: "disagree", comment: "  Checked ADXX.  " };
const destination = "https://github.com/org/repo/discussions/new?category=general";

test("each filter narrows the findings, and text matches id, claim or verdict", () => {
  const cases = [
    [{}, ["phmpt/s/c1/ADXX", "phmpt/s/c1/define/repeated-order"], "no filter"],
    [{ kind: "define-defect" }, ["phmpt/s/c1/define/repeated-order"], "kind"],
    [{ status: "full" }, ["phmpt/s/c1/ADXX"], "result"],
    [{ study: "other" }, [], "study"],
    [{ ci: "pull-request" }, ["phmpt/s/c1/define/repeated-order"], "rerun in CI on each change"],
    [{ ci: "weekly" }, ["phmpt/s/c1/ADXX"], "rerun in CI weekly only"],
    [{ ci: "local" }, [], "rerun locally only"],
    [{ text: " Repeated-ORDER " }, ["phmpt/s/c1/define/repeated-order"], "text in the id, trimmed, any case"],
    [{ text: "CELL FOR CELL" }, ["phmpt/s/c1/ADXX"], "text in the claim"],
  ];
  for (const [filters, ids, label] of cases)
    assert.deepEqual(filterFindings(evidence.findings, filters).map((f) => f.id), ids, label);
});

test("a dataset finding reads its dataset row and a define finding its cut's define", () => {
  assert.equal(findingRecord(evidence, evidence.findings[0]), evidence.studies.s.cuts.c1.datasets[0]);
  assert.equal(findingRecord(evidence, evidence.findings[1]), evidence.studies.s.cuts.c1.define);
  assert.equal(findingRecord(evidence, { ...evidence.findings[0], cut: "missing" }), null);
});

test("the discussion carries the finding, the assessment and the evidence revision", () => {
  const link = discussionLink(destination, evidence, evidence.findings[0], review, page);
  const url = new URL(link.url);
  assert.equal(url.origin + url.pathname, "https://github.com/org/repo/discussions/new");
  assert.equal(url.searchParams.get("category"), "general");
  assert.equal(url.searchParams.get("title"), "PHMPT review: phmpt/s/c1/ADXX - Disagree");
  assert.equal(url.searchParams.get("body"), [
    "## PHMPT review: `phmpt/s/c1/ADXX`", "", "**Assessment:** Disagree", "", "Checked ADXX.", "",
    "**Claim:** ADXX reproduces the submitted dataset cell for cell.",
    "**Result reported:** Fully reproduced, every input released (verdict `exact`)",
    "**Evidence:** yamaa `abc1234`, results at `def567890123`, collected 2026-01-01",
    "[Open the finding](https://example.org/site/phmpt/review/#phmpt/s/c1/ADXX)", "",
    "_Do not paste rows, subject identifiers or program text from PHMPT files; describe the difference instead._",
  ].join("\n"));
  assert.equal(link.prefilled, true);
});

test("a define finding names the run of the define results, a dataset finding the run of the datasets", () => {
  const body = (finding) => reviewBody(evidence, finding, review, page).split("\n").find((l) => l.startsWith("**Evidence:**"));
  assert.equal(body(evidence.findings[0]), "**Evidence:** yamaa `abc1234`, results at `def567890123`, collected 2026-01-01");
  assert.equal(body(evidence.findings[1]), "**Evidence:** yamaa `abc1234`, results at `0123456789ab`, collected 2025-12-31");
});

test("no assessment, or a destination that is not a discussion composer, opens nothing", () => {
  assert.deepEqual(Object.keys(AGREEMENTS), ["agree", "disagree", "clarify"]);
  assert.throws(() => reviewBody(evidence, evidence.findings[0], { agreement: "", comment: "" }, page), /Choose Agree/);
  assert.throws(() => discussionLink("https://github.com/org/repo/issues/new", evidence, evidence.findings[0], review, page),
    /discussions\/new/);
});

test("an assessment too long for a link opens the composer with the title only", () => {
  const long = { agreement: "agree", comment: "x".repeat(9000) };
  const link = discussionLink(destination, evidence, evidence.findings[0], long, page);
  assert.equal(link.prefilled, false);
  assert.equal(new URL(link.url).searchParams.get("body"), null);
  assert.ok(link.body.includes("x".repeat(9000)));
});

test("the table names each finding's study, cut, dataset or define, and result, and links to it", () => {
  const [ds, defect] = evidence.findings;
  assert.equal(itemLabel(evidence, ds), "ADXX");
  assert.equal(itemLabel(evidence, { ...ds, kind: "define", dataset: null, id: "phmpt/s/c1/define" }), "Define-XML");
  assert.equal(itemLabel(evidence, defect), "Define defect: Repeated codelist `OrderNumber`");
  assert.deepEqual(statusOf(evidence, { ...ds, status: "unknown" }), { label: "exact", color: "nc" }, "an unlabelled status shows its verdict");
  const html = findingsTable(evidence, evidence.findings);
  assert.match(html, /<th scope="col">Study<\/th><th scope="col">Cut<\/th><th scope="col">Dataset or define<\/th>/);
  assert.match(html, /<tr data-id="phmpt\/s\/c1\/ADXX"><td>Study S<\/td><td>Cut 1<\/td>\s*<td><a href="#phmpt\/s\/c1\/ADXX">ADXX<\/a><\/td>/);
  assert.match(html, /phmpt-c-full"><\/span> Fully reproduced, every input released/);
  assert.match(html, /Define defect: Repeated codelist <code>OrderNumber<\/code>/);
  assert.match(html, /phmpt-c-defect"><\/span> A defect of the submitted define, which yamaa does not copy/);
  assert.match(findingsTable(evidence, []), /No finding matches/);
});

test("a dataset's evidence shows its submitted-file defect and note, and only when present", () => {
  const base = { rows: 2, cols: 3, out_rows: 2, out_cols: 3, cells: 6, mismatched_cells: 1,
    mismatched_columns: { AENDY: 1 }, redacted_columns: {}, carried_columns: [], missing_columns: [],
    missing_input: null, submitted_defect: null, note: null, reasons: [], unexplained_columns: [],
    spec: "s/c1/adxx.yaml", spec_lines: 9, layers: ["s/c1/adxx.yaml"], source: null };
  const plain = evidenceRows(evidence, evidence.findings[0], base);
  assert.ok(!plain.includes("Submitted-file defect") && !plain.includes(">Note<"));
  const html = evidenceRows(evidence, evidence.findings[0], { ...base,
    submitted_defect: { defect: "The submitted cell holds its value three times", reason: "Invented <reason>.",
      decided: "2026-01-01", columns: ["AENDY"], cells: { AENDY: 1 } },
    note: "The program & the file disagree." });
  assert.match(html, /<th scope="row">Submitted-file defect<\/th><td>The submitted cell holds its value three times\. Invented &lt;reason&gt;\. <code>AENDY<\/code> 1<\/td>/);
  assert.match(html, /<th scope="row">Note<\/th><td>The program &amp; the file disagree\.<\/td>/);
});

const table = {
  schema_version: 1, fields: ["name", "status", "cells", "redacted", "layer", "line", "note"],
  statuses: { differs: "Differs, cause to fix", reproduced: "Reproduced", absent: "Absent input" },
  datasets: { "phmpt/s/c1/ADXX": { layers: ["s/spec/yamaa/base/adam-base.yaml", "s/c1/spec/yamaa/adxx.yaml"],
    notes: ["Absent input: an invented dictionary"],
    columns: [["STUDYID", "reproduced", 0, 0, 0, 12, null], ["AVAL", "differs", 3, 0, 1, 40, null],
              ["AVALC", "absent", 5, 2, null, null, 0]] } },
};

test("a link opens a finding, a column of a dataset, or lists a study or cut", () => {
  const f = evidence.findings;
  assert.deepEqual(resolveRoute(f, "#phmpt/s/c1/ADXX"), { kind: "finding", finding: f[0] });
  assert.deepEqual(resolveRoute(f, "#phmpt/s/c1/ADXX/AVAL"), { kind: "column", finding: f[0], column: "AVAL" });
  assert.deepEqual(resolveRoute(f, "#phmpt/s/c1"), { kind: "prefix", text: "s/c1/" });
  assert.deepEqual(resolveRoute(f, "#phmpt/s/c1/"), { kind: "prefix", text: "s/c1/" });
  assert.deepEqual(resolveRoute(f, "#phmpt/s/c1/define/repeated-order/x"), { kind: "none" }, "only a dataset has columns");
  assert.deepEqual(resolveRoute(f, "#phmpt/s/c"), { kind: "none" }, "a prefix ends at a path segment");
  assert.deepEqual(resolveRoute(f, ""), { kind: "none" });
});

test("a dataset's columns read as rows, count by status and filter by status and name", () => {
  const rows = columnRows(table, "phmpt/s/c1/ADXX");
  assert.deepEqual(rows[1], { name: "AVAL", status: "differs", cells: 3, redacted: 0, layer: 1, line: 40, note: null });
  assert.equal(columnRows(table, "phmpt/s/c1/ADYY"), null);
  assert.deepEqual(columnSummary(table, rows), [["differs", 1], ["reproduced", 1], ["absent", 1]]);
  assert.deepEqual(filterColumns(rows, { status: "absent" }).map((r) => r.name), ["AVALC"]);
  assert.deepEqual(filterColumns(rows, { text: " aval " }).map((r) => r.name), ["AVAL", "AVALC"]);
});

test("the column table links each column to its spec line and shows its recorded reason", () => {
  const html = columnsTable(table, evidence.findings[0], columnRows(table, "phmpt/s/c1/ADXX"), { status: "" });
  assert.match(html, /3 of 3 columns/);
  assert.match(html, /blob\/main\/phmpt\/s\/c1\/spec\/yamaa\/adxx\.yaml#L40">adxx\.yaml:40</);
  assert.match(html, /href="#phmpt\/s\/c1\/ADXX\/AVALC"/);
  assert.match(html, /not derived/);
  assert.match(html, /Absent input: an invented dictionary/);
  assert.match(columnsTable(table, evidence.findings[0], [], {}), /No column matches/);
});

test("a finding says who reruns it from PHMPT", () => {
  assert.match(confirmation(evidence.findings[1]), /Rerun in CI\..*phmpt-check.*phmpt-rerun/s);
  assert.match(confirmation(evidence.findings[0]), /Rerun in CI weekly, and when its cut changes\..*pull\s+request.*phmpt-rerun/s);
  assert.doesNotMatch(confirmation(evidence.findings[0]), /phmpt-check/);
  assert.match(confirmation({ ...evidence.findings[0], ci: "local" }), /Rerun on your machine\./);
});
