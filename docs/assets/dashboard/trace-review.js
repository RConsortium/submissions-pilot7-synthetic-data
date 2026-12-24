/** Expanded, source-backed evidence and an independent human review per issue. */
import { esc } from "./ui.js";
import { mountReviewForm, reviewForm } from "./review-form.js";
import { findIssue, readReview } from "./issues.js";
import { browserStorage, createReviewDrafts, draftLabel, nextUnreviewed, reviewStatus } from "./review-drafts.js";
import { reviewComparison } from "./review-sources.js";

const display = (value) => value == null ? "(missing)" : value === "" ? "(blank)" : String(value);
const cell = (item) => esc(!item?.present ? "(no record)" : item.column_present === false ? "(variable absent)" : display(item.value));

// Compare record presence, variable presence and typed values independently.
const sameCell = (a, b) => Boolean(a?.present) === Boolean(b?.present) &&
  (!a?.present || (a.column_present !== false) === (b.column_present !== false) &&
    (a.column_present === false || Object.is(a.value, b.value)));

export function subjectDifferenceCells(row, calculations) {
  const differs = calculations.map((p) => !sameCell(row.reference, row.calculations[p.column]));
  const render = (item, different) => `<td${different ? ' class="trace-cell-difference" title="Differs from the compared value"' : ""}>${different ? '<span class="sr-only">Difference: </span>' : ""}${cell(item)}</td>`;
  return render(row.reference, differs.some(Boolean)) + calculations.map((p, i) => render(row.calculations[p.column], differs[i])).join("");
}

export function createTraceReview(ctx, sources) {
  const drafts = ctx.drafts || createReviewDrafts(browserStorage());
  const comments = () => ctx.index?.comments;
  let dialog = null, issue = null, opener = null, overflow = "", subject = "";
  const all = () => readReview(ctx.report).issues;
  const siblings = () => all().filter((i) => i.dataset === issue.dataset && i.variable === issue.variable);
  const currentDraft = () => drafts.load(ctx.model.id, issue, ctx.report);
  const next = () => nextUnreviewed(drafts, ctx.model.id, all(), ctx.report, issue.id);
  const examples = () => ctx.report.trace_examples?.[`${issue.dataset}.${issue.variable}`];

  function refreshRows(onlyId = "") {
    for (const element of ctx.root()?.querySelectorAll("[data-human-review]") || []) {
      if (onlyId && element.dataset.humanReview !== onlyId) continue;
      const item = findIssue(ctx.report, element.dataset.humanReview);
      if (!item) continue;
      const draft = drafts.load(ctx.model.id, item, ctx.report);
      element.dataset.reviewStatus = draft.status;
      element.textContent = reviewStatus(draft);
    }
    ctx.refreshLedger?.();
  }
  function close(restoreFocus = true) {
    sources?.close(false);
    if (!dialog) return;
    const target = opener;
    dialog.close(); dialog.remove(); dialog = null;
    document.body.style.overflow = overflow;
    // Drop the finding from the link only while the link still names it: a navigation that
    // closes the review has already moved on, and saving would rewrite its destination.
    if (ctx.state?.review) { ctx.state.review = ""; if (location.hash.includes("review=")) ctx.save?.(); }
    if (restoreFocus && target?.isConnected) target.focus({ preventScroll: true });
    refreshRows(issue.id);
  }
  function jump(id) {
    const scroller = dialog.querySelector(".trace-scroll"), section = dialog.querySelector(`#${id}`);
    scroller.scrollTo({ top: scroller.scrollTop + section.getBoundingClientRect().top - scroller.getBoundingClientRect().top - 22,
      behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "instant" : "smooth" });
    if (id === "trace-your-review") section.querySelector("input")?.focus({ preventScroll: true });
  }
  function sampleSubjects() {
    const candidates = examples()?.subjects || [];
    const relevant = candidates.filter((s) => issue.impact.subjects.includes(s.id));
    return (relevant.length ? relevant : candidates).slice(0, 2);
  }
  function sampleView() {
    const data = examples(), choices = sampleSubjects();
    if (!choices.length) return `<p>${esc(data?.reason || "No row-aligned subject example is available for this finding.")}</p>`;
    const calculations = data.calculations.filter((p) => p.reading === "literal");
    if (calculations.length !== 1) return '<p class="trace-limit">A single documented-rule calculation is unavailable for this finding.</p>';
    if (!choices.some((s) => s.id === subject)) subject = choices[0].id;
    const chosen = choices.find((s) => s.id === subject),
      columns = [...data.keys.filter((k) => k !== data.subject_key), ...data.input_columns];
    return `<div class="trace-subject-tabs" role="tablist" aria-label="Example subjects">${choices.map((s, i) => `<button type="button" role="tab" id="trace-subject-${i}" aria-controls="trace-subject-panel" aria-selected="${s.id === subject}" tabindex="${s.id === subject ? 0 : -1}" data-trace-subject="${esc(s.id)}">${esc(s.id)}</button>`).join("")}</div><div id="trace-subject-panel" role="tabpanel" aria-labelledby="trace-subject-${choices.indexOf(chosen)}"><p class="trace-scope"><strong>${esc(chosen.id)}</strong>: ${chosen.rows.length} of ${chosen.total_rows} subject records shown${chosen.rows.length < chosen.total_rows ? "; the example is abbreviated" : ""}.</p><div class="trace-data-scroll" role="region" aria-label="Subject example calculations" tabindex="0"><table class="trace-data-table"><caption>${esc(issue.dataset + "." + issue.variable)}</caption><thead><tr>${columns.map((c) => `<th scope="col">${esc(c)}</th>`).join("")}<th scope="col">ADaM data</th><th scope="col">Documented Rule</th></tr></thead><tbody>${chosen.rows.map((r) => `<tr>${columns.map((c) => `<td>${esc(display(Object.hasOwn(r.keys, c) ? r.keys[c] : r.inputs[c]))}</td>`).join("")}${subjectDifferenceCells(r, calculations)}</tr>`).join("")}</tbody></table></div><p class="trace-scope">Highlighted cells differ between ADaM data and the Define-XML rule as written. Missing values, blank text, absent variables and absent records remain distinct.</p></div>`;
  }
  function updateStatus() {
    const advance = dialog.querySelector("[data-trace-next-unreviewed]");
    if (advance) { advance.disabled = !next(); advance.title = next() ? "Continue through the whole study" : "No other unreviewed findings"; }
    for (const button of dialog.querySelectorAll("[data-trace-sibling]")) {
      const other = findIssue(ctx.report, button.dataset.traceSibling);
      button.querySelector("small").textContent = draftLabel(drafts.load(ctx.model.id, other, ctx.report));
    }
    refreshRows(issue.id);
  }
  function render() {
    const group = siblings(), at = group.indexOf(issue);
    // The footer walks the findings the listing shows when this one is among them, else its variable's findings.
    const listed = ctx.listed?.() || [], inList = listed.some((i) => i.id === issue.id),
      walk = inList ? listed : group, pos = walk.findIndex((i) => i.id === issue.id),
      step = (n, text) => n >= 0 && n < walk.length ? `<button class="button" data-trace-sibling="${esc(walk[n].id)}" aria-label="${text}${inList ? " in list" : ""}"><span aria-hidden="true">${n < pos ? "&larr;" : "&rarr;"}</span><span class="sibling-label">${text}${inList ? " in list" : ""}</span><small hidden></small></button>` : "";
    if (ctx.state && ctx.state.review !== issue.id) { ctx.state.review = issue.id; ctx.save?.(); }
    dialog.dataset.reviewDataset = issue.dataset;
    dialog.innerHTML = `<div class="trace-review-shell"><header class="trace-review-header"><div><p>${esc(ctx.model.title)} / ${esc(issue.dataset)} / Finding review</p><h2>${esc(issue.dataset + (issue.variable ? "." + issue.variable : ""))}</h2></div><div><button class="button" data-trace-close aria-label="Close review">Close</button></div></header><div class="trace-review-layout"><section class="trace-review-nav" aria-label="Review navigation"><h3>Findings for this variable</h3><nav aria-label="Choose a finding">${group.map((i, n) => `<button data-trace-sibling="${esc(i.id)}" ${i.id === issue.id ? 'aria-current="page"' : ""}><span>${String(n + 1).padStart(2, "0")}</span><span>${esc(i.title)}<small></small></span></button>`).join("")}</nav><h3>On this page</h3><nav aria-label="Evidence sections">${[["trace-finding", "The finding"], ["trace-sources", "Define-XML vs. reproduced yamaa specification from ADaM data"], ["trace-examples", "Subject examples"], ["trace-your-review", "Human Review"]].map(([id, text]) => `<button data-trace-section="${id}">${text}</button>`).join("")}</nav></section><div class="trace-scroll"><div class="trace-review-content"><section id="trace-finding"><p class="eyebrow">${group.length > 1 ? `Finding ${at + 1} of ${group.length} for this variable ` : ""}<span class="status neutral">${esc(issue.kind.replaceAll("_", " "))}</span></p><h2 id="trace-review-title" tabindex="-1">${esc(issue.title)}</h2>${issue.expected || issue.observed ? `<dl class="issue-comparison">${issue.expected ? `<dt>Expected behavior</dt><dd>${esc(issue.expected)}</dd>` : ""}${issue.observed ? `<dt>Observed behavior</dt><dd>${esc(issue.observed)}</dd>` : ""}</dl>` : ""}</section><section id="trace-sources"><h3>Define-XML vs. reproduced yamaa specification from ADaM data</h3>${reviewComparison(issue, ctx.report, ctx.specifications)}</section><section id="trace-examples"><h3>Subject examples</h3><div data-trace-samples>${sampleView()}</div></section>${reviewForm(issue, currentDraft(), { comments: comments() })}</div></div></div><footer class="trace-review-footer"><div><small>${inList ? `Finding ${pos + 1} of ${walk.length} in the current list` : "Share your assessment on GitHub"}</small></div><div>${step(pos - 1, "Previous finding")}${step(pos + 1, "Next finding")}<button class="button" data-trace-next-unreviewed>Next not reviewed</button><a class="text-link" href="#trace-your-review" data-trace-section="trace-your-review">Go to Human Review</a></div></footer></div>`;
    mountReviewForm(dialog.querySelector("form"), { model: ctx.model, issue, report: ctx.report, drafts, comments, changed: updateStatus });
    updateStatus();
    dialog.querySelector(".trace-scroll").scrollTop = 0;
  }
  function open(id, trigger) {
    const found = findIssue(ctx.report, id);
    if (!found) return;
    close(false); issue = found; opener = trigger; subject = "";
    dialog = document.createElement("dialog"); dialog.className = "trace-review-dialog";
    dialog.setAttribute("aria-labelledby", "trace-review-title");
    ctx.root().append(dialog); render();
    overflow = document.body.style.overflow; document.body.style.overflow = "hidden";
    dialog.addEventListener("cancel", (event) => { event.preventDefault(); close(); });
    dialog.addEventListener("click", (event) => {
      const target = event.target.closest("button, a[data-trace-section]");
      if (!target) return;
      if (target.hasAttribute("data-trace-close")) close();
      else if (target.dataset.traceSibling) { issue = findIssue(ctx.report, target.dataset.traceSibling); render(); dialog.querySelector("h2[tabindex]").focus({ preventScroll: true }); }
      else if (target.hasAttribute("data-trace-next-unreviewed")) { const found = next(); if (found) { issue = found; render(); dialog.querySelector("h2[tabindex]").focus({ preventScroll: true }); } }
      else if (target.dataset.traceSection) { event.preventDefault(); jump(target.dataset.traceSection); }
      else if (target.dataset.traceSubject) { subject = target.dataset.traceSubject; dialog.querySelector("[data-trace-samples]").innerHTML = sampleView(); jump("trace-examples"); dialog.querySelector('[aria-selected="true"]')?.focus({ preventScroll: true }); }
    });
    dialog.addEventListener("keydown", (event) => {
      if (!event.target.matches("[data-trace-subject]") || !["ArrowLeft", "ArrowRight", "Home", "End"].includes(event.key)) return;
      event.preventDefault();
      const tabs = [...dialog.querySelectorAll("[data-trace-subject]")], at = tabs.indexOf(event.target),
        next = event.key === "Home" ? 0 : event.key === "End" ? tabs.length - 1 : (at + (event.key === "ArrowRight" ? 1 : -1) + tabs.length) % tabs.length;
      tabs[next].click();
    });
    dialog.showModal(); dialog.querySelector("[data-trace-close]").focus({ preventScroll: true });
  }
  return { open, close, refreshRows, get isOpen() { return Boolean(dialog); } };
}
