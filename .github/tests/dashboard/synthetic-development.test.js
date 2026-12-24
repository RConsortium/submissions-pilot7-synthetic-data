import test from "node:test";
import assert from "node:assert/strict";
import { developmentIssues, developmentReport } from "../../../docs/assets/dashboard/synthetic-development.js";
import { createReviewDrafts } from "../../../docs/assets/dashboard/review-drafts.js";
import { reviewComment } from "../../../docs/assets/dashboard/review-comment.js";

const root = new URL("https://example.test/prefix/evidence/dashboard/");
const model = {
  id: "kn564", development: {
    status: "succeeded", source_subjects: 994, package: "kn564-development.zip",
    report: "build-report.json",
    documents: [{ id: "protocol-sap", title: "Protocol & SAP", publisher: "ClinicalTrials.gov",
      url: "https://cdn.example.test/Prot_SAP_000.pdf" }],
    datasets: [{ domain: "ADSL", section: "adam", rows: 994, columns: 40,
      key_subject_checks: "passed", xpt_roundtrip: "passed", spec_view: "specs/adsl.yaml" }],
    summaries: { cohort: [{ TRT01P: "Placebo", subjects: 497, safety_subjects: 497, source_summary_deaths: 42 }] },
    review: { coverage: [{ analysis: "Week-52 PRO", status: "unsupported",
      supported_scope: "No measurements in window", findings: ["GAP-PRO52"] }],
      findings: [{ id: "GAP-PRO52", title: "Missing <week 52>", kind: "gap", summary: "A & B",
        datasets: ["ADQS"], choices: ["Provide source", "Exclude with justification"],
        proposed_action: "Resolve before use", evidence: { count: 0, denominator: 17085,
          unit: "records", subject_count: 0, examples: [], note: "Denominator is recorded scores" },
        citations: [{ quote: '<source value="literal">', document: "protocol-sap", section: "SAP section 10", page: 163 }] }] },
  },
};

test("development report retains measured zero, unsupported scope and source anchors", () => {
  const html = developmentReport(model, root);
  assert.match(html, /0 \/ 17,085 records; 0 distinct subjects/);
  assert.match(html, /unsupported/);
  assert.match(html, /href="https:\/\/cdn\.example\.test\/Prot_SAP_000\.pdf#page=163">SAP section 10 - ClinicalTrials\.gov PDF, page 163</);
  assert.match(html, /href="https:\/\/cdn\.example\.test\/Prot_SAP_000\.pdf">Protocol &amp; SAP \(ClinicalTrials\.gov\)</);
  assert.match(html, /synthetic\/kn564\/specs\/adsl.yaml/);
  assert.match(html, /1 open findings: 1 data\/metadata gaps, 0 measured conflicts, and 0 decisions/);
  assert.match(html, /Human analysis review pending/);
  assert.match(html, /data-review-form="GAP-PRO52"/);
  assert.doesNotMatch(html, /Export review draft|data-review-choice|<select data-review/);
  assert.match(html, /&lt;source value=&quot;literal&quot;&gt;/);
  assert.doesNotMatch(html, /<source |undefined|NaN/);
});

test("missing or failed builds cannot render success metrics", () => {
  for (const development of [undefined, { status: "failed" }, { status: "not_run" }]) {
    const html = developmentReport({ id: "kn189", development }, root);
    assert.match(html, /No successful study build/);
    assert.doesNotMatch(html, /checks passed|Download study package/);
  }
});

test("development findings use the shared review model with their own evidence and options", () => {
  const [issue] = developmentIssues(model);
  assert.deepEqual(issue.choices, ["Provide source", "Exclude with justification", "Other - explain in Comments"]);
  const report = { review: { checks: [] } }, data = new Map();
  const drafts = createReviewDrafts({ getItem: (k) => data.get(k), setItem: (k, v) => data.set(k, v) });
  const review = { agreement: "agree", criticality: "critical", option: "Provide source", comment: "Ask the sponsor." };
  assert.equal(drafts.save(model.id, issue, report, review, true).option, "Provide source");
  assert.equal(drafts.load(model.id, issue, report).status, "reviewed");
  assert.equal(drafts.save(model.id, issue, report, { ...review, option: "invented" }, true).option, "");
  // A changed measurement returns the assessment to a draft.
  const changed = structuredClone(model);
  changed.development.review.findings[0].evidence.count = 3;
  assert.equal(drafts.load(model.id, developmentIssues(changed)[0], report).stale, true);
  const text = reviewComment({ id: "kn564", revision: "1234567890" }, issue, review, "https://example.org/p/studies/kn564/?x=1#kn564/development/ADSL");
  for (const fragment of ["## Review: GAP-PRO52 - Missing <week 52>", "**Agreement:** Agree\n**Criticality:** Critical\n**Recommended option:** Provide source",
    "**Datasets:** ADQS", "(https://example.org/p/studies/kn564/?v=1234567#finding-GAP-PRO52)"])
    assert.ok(text.includes(fragment), fragment);
  assert.doesNotMatch(text, /Supporting checks|Which source/);
});
