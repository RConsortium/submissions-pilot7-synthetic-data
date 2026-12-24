/** Measured development coverage and human review drafts for synthetic studies. */
import { esc } from "./ui.js";
import { browserStorage, createReviewDrafts, reviewLedger, reviewStatus } from "./review-drafts.js";
import { mountReviewForm, reviewForm } from "./review-form.js";
import { handOverReviews, ledgerView } from "./review-ledger.js";

const quantity = (n) => Number(n).toLocaleString("en-US");
const resource = (model, dataRoot, relative) =>
  new URL(`synthetic/${model.id}/${relative}`, dataRoot).href;
const badge = (label, kind = "attention") =>
  `<span class="report-status ${kind}">${esc(label)}</span>`;

function matrix(label, headings, rows) {
  return `<div class="report-table"><table class="report-matrix" aria-label="${esc(label)}"><thead><tr>${headings.map((h) => `<th scope="col">${esc(h)}</th>`).join("")}</tr></thead><tbody>${rows.join("")}</tbody></table></div>`;
}

export function developmentReport(model, dataRoot) {
  const d = model.development;
  if (!d || d.status !== "succeeded")
    return '<h2 id="analysis-development">Analysis development</h2><p>No successful study build is recorded at this revision.</p>';
  const findings = d.review.findings;
  const documents = new Map(d.documents.map((doc) => [doc.id, doc]));
  const counts = (kind) => findings.filter((f) => f.kind === kind).length;
  const coverage = matrix("Analysis coverage", ["Analysis", "Support", "Available scope", "Review findings"],
    d.review.coverage.map((c) => `<tr><th scope="row">${esc(c.analysis)}</th><td>${badge(c.status, c.status === "supported" ? "neutral" : "attention")}</td><td>${esc(c.supported_scope)}</td><td>${c.findings.map((id) => `<a href="#finding-${esc(id)}">${esc(id)}</a>`).join(", ")}</td></tr>`));
  const datasets = matrix("Built synthetic datasets", ["Stage", "Dataset", "Records", "Columns", "Independent checks", "Specification"],
    d.datasets.map((r) => `<tr><td>${esc(r.section.toUpperCase())}</td><th scope="row">${esc(r.domain)}</th><td>${quantity(r.rows)}</td><td>${r.columns}</td><td>Keys / subjects: ${esc(r.key_subject_checks)}; XPT read-back: ${esc(r.xpt_roundtrip)}</td><td><a href="${esc(resource(model, dataRoot, r.spec_view))}">View YAML</a></td></tr>`));
  const cohort = matrix("Synthetic cohort", ["Planned treatment", "Subjects", "Safety subjects", "Source-summary deaths"],
    d.summaries.cohort.map((r) => `<tr><th scope="row">${esc(r.TRT01P)}</th><td>${quantity(r.subjects)}</td><td>${quantity(r.safety_subjects)}</td><td>${quantity(r.source_summary_deaths)}</td></tr>`));
  const rows = findings.map((f) => {
    const e = f.evidence;
    const measured = e
      ? `<p><strong>Measured evidence:</strong> ${quantity(e.count)} / ${quantity(e.denominator)} ${esc(e.unit)}; ${quantity(e.subject_count)} distinct subjects.${e.note ? ` ${esc(e.note)}` : ""}</p>${e.examples.length ? `<details><summary>Representative source / derived records (up to 10)</summary><pre>${esc(JSON.stringify(e.examples, null, 2))}</pre><p>The count above uses the full data, not this example list.</p></details>` : ""}`
      : "<p>Impact is not quantified for this documentation or data-availability finding.</p>";
    const quotes = f.citations.map((c) => `<blockquote><p>${esc(c.quote)}</p><footer><a href="${esc(`${documents.get(c.document).url}#page=${c.page}`)}">${esc(c.section)} - ${esc(documents.get(c.document).publisher)} PDF, page ${c.page}</a></footer></blockquote>`).join("");
    return `<details class="synthetic-finding" id="finding-${esc(f.id)}" data-finding-id="${esc(f.id)}" data-kind="${esc(f.kind)}" data-search="${esc([f.id, f.title, f.summary, f.datasets.join(" ")].join(" ").toLowerCase())}"><summary><strong>${esc(f.id)}: ${esc(f.title)}</strong> ${badge(f.kind)} <span class="synthetic-open">Open - human review pending</span> <small class="human-review-status" data-development-review="${esc(f.id)}"></small></summary><div class="synthetic-finding-body"><p>${esc(f.summary)}</p><p><strong>Datasets:</strong> ${esc(f.datasets.join(", "))}</p>${measured}${quotes}<p><strong>Proposed action:</strong> ${esc(f.proposed_action)}</p><div data-review-form="${esc(f.id)}"></div></div></details>`;
  }).join("");
  return `<section class="synthetic-development" aria-label="Analysis development and findings"><h2 id="analysis-development">Analysis development</h2>
    <p>${badge("Build and independent file checks passed", "neutral")} ${badge("Human analysis review pending")}</p>
    <p>${quantity(d.source_subjects)} subjects; ${d.datasets.filter((r) => r.section === "sdtm").length} SDTM and ${d.datasets.filter((r) => r.section === "adam").length} ADaM datasets. Both Define-XML files passed the CDISC 2.1 XSD. Every XPT cell was read back independently and compared with Parquet.</p>
    <p>No independent comparison with generated ADaM datasets is available. The files are development outputs; endpoint source summaries and record candidates remain distinct, and primary efficacy records have not been approved.</p>
    <p class="synthetic-downloads"><a href="${esc(resource(model, dataRoot, d.package))}" download>Download study package</a> <a href="${esc(resource(model, dataRoot, d.report))}">Build evidence JSON</a> ${d.documents.map((doc) => `<a href="${esc(doc.url)}">${esc(doc.title)} (${esc(doc.publisher)})</a>`).join(" ")} <a href="${esc(resource(model, dataRoot, "define-sdtm.xml"))}">SDTM Define-XML</a> <a href="${esc(resource(model, dataRoot, "define-adam.xml"))}">ADaM Define-XML</a></p>
    ${cohort}<h2 id="analysis-coverage">Analysis coverage</h2>${coverage}
    <h2 id="review-findings">Findings for review</h2><p>${findings.length} open findings: ${counts("gap")} data/metadata gaps, ${counts("conflict")} measured conflicts, and ${counts("decision")} decisions. Agreement and resolution require human review.</p>
    <div class="synthetic-review-controls"><label>Search findings<input type="search" data-findings-search placeholder="Endpoint, dataset, or finding"></label><label>Finding type<select data-findings-kind><option value="all">All</option><option value="gap">Gaps</option><option value="conflict">Conflicts</option><option value="decision">Decisions</option></select></label></div>
    <div class="review-ledger"></div>
    <p class="report-foot">Open a finding for its evidence and record both decisions under Human Review. Drafts stay in this browser until you share them; they do not change the source findings, resolve an issue, or approve the analysis.</p>
    <div data-findings-list>${rows}</div><h2 id="derived-inventory">Built datasets</h2>${datasets}</section>`;
}

/** The review model's view of a development finding, which spans datasets and cites its own evidence. */
export function developmentIssues(model) {
  return model.development.review.findings.map((f) => ({
    id: f.id, label: f.id, dataset: "", variable: "", datasets: f.datasets, anchor: `finding-${f.id}`,
    title: f.title, summary: f.summary, expected: "", observed: "", action: f.proposed_action,
    critical_question: "Is this finding critical to the analysis?",
    choices: f.choices.length ? [...f.choices, "Other - explain in Comments"] : [],
    check_ids: [], trace: [], basis: [f.evidence || null, f.citations, f.choices, f.datasets],
  }));
}

export function mountDevelopment(main, model, { drafts = createReviewDrafts(browserStorage()), comments = () => null } = {}) {
  if (model.development?.status !== "succeeded") return;
  const issues = developmentIssues(model), report = { review: { checks: [] } },
    findings = new Map([...main.querySelectorAll("[data-finding-id]")].map((el) => [el.dataset.findingId, el])),
    search = main.querySelector("[data-findings-search]"), kind = main.querySelector("[data-findings-kind]"),
    ledger = (listed) => reviewLedger(drafts, model.id, listed, report),
    listed = () => issues.filter((issue) => !findings.get(issue.id).hidden);
  function refresh() {
    for (const issue of issues) {
      const element = findings.get(issue.id).querySelector("[data-development-review]"), draft = drafts.load(model.id, issue, report);
      element.dataset.reviewStatus = draft.status;
      element.textContent = reviewStatus(draft);
    }
    main.querySelector(".review-ledger").outerHTML = ledgerView(ledger(listed()).counts, {
      reviewed: ledger(issues).counts.reviewed, total: issues.length, id: "development-ledger", scope: "in this tab" });
  }
  for (const issue of issues) {
    const host = findings.get(issue.id).querySelector("[data-review-form]"), name = `review-${issue.id}`;
    host.innerHTML = reviewForm(issue, drafts.load(model.id, issue, report), { comments: comments(), id: name, prefix: name });
    mountReviewForm(host.firstElementChild, { model, issue, report, drafts, comments, changed: refresh });
  }
  refresh();
  main.oninput = main.onchange = (event) => {
    if (event.target !== search && event.target !== kind) return;
    const text = search.value.trim().toLowerCase();
    for (const el of findings.values())
      el.hidden = (kind.value !== "all" && el.dataset.kind !== kind.value) || !el.dataset.search.includes(text);
    refresh();
  };
  main.onclick = (event) => {
    const target = event.target.closest("a[href^='#finding-']");
    if (target) {
      const finding = main.querySelector(target.getAttribute("href"));
      if (finding) { finding.hidden = false; finding.open = true; refresh(); }
    }
    const how = event.target.closest("[data-review-ledger]")?.dataset.reviewLedger;
    if (!how) return;
    const listing = ["Analysis development", search.value.trim() && `search "${search.value.trim()}"`,
      kind.value !== "all" && `type ${kind.value}`].filter(Boolean).join(", ");
    return handOverReviews(how, { model, ...ledger(listed()), listing, strip: main.querySelector(".review-ledger"), name: "analysis-review" });
  };
  const linked = location.hash.startsWith("#finding-") && findings.get(location.hash.slice("#finding-".length));
  if (linked) { linked.open = true; linked.scrollIntoView(); }
}
