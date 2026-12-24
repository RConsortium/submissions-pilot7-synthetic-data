/** The one Human Review form: two decisions, an optional question, comments and one way to share. */
import { esc, link } from "./ui.js";
import { reviewComment } from "./review-comment.js";
import { reviewDestination, reviewDiscussion } from "./review-submit.js";
import { AGREEMENTS, CRITICALITIES, SIDES } from "./review-drafts.js";

/** `prefix` keeps element IDs unique when a page shows several forms; `id` names the form itself. */
export function reviewForm(issue, draft, { comments, id = "trace-your-review", prefix = "trace" } = {}) {
  const target = reviewDestination(comments);
  const choices = (name, entries, layout = "") => `<div class="trace-review-choices${layout}">${entries.map(([value, text]) =>
    `<label><input type="radio" name="${name}" value="${esc(value)}" ${draft[name] === value ? "checked" : ""}> ${esc(text)}</label>`).join("")}</div>`;
  // A finding that lists its options asks for one of them; others ask which source is right.
  const optional = !issue.choices
    ? `<fieldset><legend>Which source is right? <small>Optional</small></legend>${choices("side", Object.entries(SIDES))}</fieldset>`
    : issue.choices.length
      ? `<fieldset><legend>Which option do you recommend? <small>Optional</small></legend>${choices("option", issue.choices.map((c) => [c, c]), " trace-review-options")}</fieldset>`
      : "";
  return `<form id="${esc(id)}" class="trace-human-review" novalidate><header><h3>Human Review</h3></header><div class="trace-form-body">${draft.stale ? '<p class="trace-limit" role="status">The evidence changed since your previous assessment. Your choices are retained as a draft; review the current evidence before sharing.</p>' : ""}<fieldset><legend>Do you agree with this finding? <small>Required</small></legend>${choices("agreement", Object.entries(AGREEMENTS))}</fieldset><fieldset><legend>${esc(issue.critical_question || "Is this finding critical if an analysis use this variable")} <small>Required</small></legend>${choices("criticality", Object.entries(CRITICALITIES))}<p class="trace-scope">Working definition: a critical issue could materially affect analysis results or their interpretation.</p></fieldset>${optional}<label class="trace-comment-label" for="${esc(prefix)}-review-comment">Comments <small>Optional</small></label><textarea id="${esc(prefix)}-review-comment" name="comment" rows="4" maxlength="10000" placeholder="Explain your assessment, suggest a correction, or note missing evidence.">${esc(draft.comment)}</textarea><p class="trace-review-feedback" role="status" aria-live="polite" hidden></p><div class="trace-review-actions"><p class="trace-storage-note">Drafts save automatically in this browser. ${target ? "Submitting opens GitHub with your review filled in; select Start discussion there to publish." : "Copy your assessment to share on GitHub."}</p><div><button class="button primary" type="submit">${target ? "Submit review on GitHub" : "Copy review"}</button></div></div><div data-trace-prepared hidden><label for="${esc(prefix)}-github-comment">Review text to copy</label><textarea id="${esc(prefix)}-github-comment" data-github-comment rows="7" readonly></textarea><p data-trace-comment-stale class="trace-limit" role="status" hidden>Your assessment changed. Submit or copy the review again before posting.</p></div></div></form>`;
}

/** Save, submit and copy for one rendered form. `changed` runs after every stored change. */
export function mountReviewForm(form, { model, issue, report, drafts, comments, changed = () => {} }) {
  const find = (selector) => form.querySelector(selector);
  const values = () => Object.fromEntries(new FormData(form));
  const current = () => drafts.load(model.id, issue, report);
  function feedback(message, error = false, html = false) {
    const element = find(".trace-review-feedback");
    if (html) element.innerHTML = message; else element.textContent = message;
    element.hidden = false;
    element.classList.toggle("trace-error", error);
  }
  function incomplete(error, { agreement }) {
    feedback(error.message, true);
    find(`input[name="${agreement ? "criticality" : "agreement"}"]`)?.focus({ preventScroll: true });
  }
  function stored() {
    if (!drafts.available) find(".trace-storage-note").textContent = "Browser storage is unavailable. Your draft lasts for this session. Submit or copy your review to share it on GitHub.";
    changed();
  }
  function save() {
    const input = values();
    try {
      // Both decisions chosen is a complete assessment, saved locally until it is shared.
      drafts.save(model.id, issue, report, input,
        Object.hasOwn(AGREEMENTS, input.agreement) && Object.hasOwn(CRITICALITIES, input.criticality));
      stored();
      return true;
    } catch (error) { incomplete(error, input); return false; }
  }
  /** Record how a complete assessment left this browser; later edits return it to a draft. */
  function markShared(shared) {
    try { drafts.save(model.id, issue, report, { ...values(), shared }, true); stored(); }
    catch { /* An incomplete assessment stays a draft. */ }
  }
  function showPrepared(text) {
    find("[data-github-comment]").value = text;
    find("[data-trace-prepared]").hidden = false;
    find("[data-trace-comment-stale]").hidden = true;
  }
  async function copyForGitHub() {
    let text;
    try { text = reviewComment(model, issue, current(), location.href); }
    catch (error) { incomplete(error, current()); return; }
    if (!save()) return;
    showPrepared(text);
    let copied = false;
    try { await navigator.clipboard.writeText(text); copied = true; }
    catch { /* The visible, selectable text remains available without clipboard access. */ }
    if (!form.isConnected) return;
    feedback(copied
      ? "Review copied. Paste it into a GitHub discussion or the dataset's Comments box to publish."
      : "Clipboard access is unavailable. Copy the review text below to share on GitHub.");
    if (!copied) { const textarea = find("[data-github-comment]"); textarea.focus({ preventScroll: true }); textarea.select(); }
    markShared("clipboard");
  }
  function submitOnGitHub() {
    let prepared;
    try { prepared = reviewDiscussion(comments(), model, issue, current(), location.href); }
    catch (error) { incomplete(error, current()); return; }
    if (!save()) return;
    // Opened synchronously inside the submit event, so browsers treat the tab as user-initiated.
    const tab = window.open(prepared.url, "_blank");
    if (tab) tab.opener = null;
    showPrepared(prepared.body);
    markShared("github");
    const again = link(prepared.url, tab ? "Open GitHub again" : "Open GitHub");
    if (!prepared.prefilled) {
      navigator.clipboard?.writeText(prepared.body).catch(() => { /* The prepared text stays selectable below. */ });
      feedback(`Your review is longer than a prefilled link allows, so the composer holds the title only. Paste the prepared text below into the discussion on GitHub, then select Start discussion. ${again}`, false, true);
    } else if (tab) feedback(`GitHub opened in a new tab with your review filled in. Sign in if asked, then select Start discussion to publish. ${again}`, false, true);
    else feedback(`Your browser blocked the new tab. ${again} with your review filled in, sign in if asked, then select Start discussion to publish.`, false, true);
  }
  form.addEventListener("input", () => {
    save();
    find(".trace-review-feedback").hidden = true;
    if (!find("[data-trace-prepared]").hidden) find("[data-trace-comment-stale]").hidden = false;
  });
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    if (reviewDestination(comments())) submitOnGitHub(); else void copyForGitHub();
  });
}
