/** What a reviewer has done with the listed findings, and the one Markdown document that hands it over. */
import { esc } from "./ui.js";
import { reviewLedgerDocument } from "./review-comment.js";

/** `reviewed` of `total` covers every finding; `counts` covers the findings now listed. */
export function ledgerView(counts, { reviewed, total, id = "review-ledger", scope = "in this study" }) {
  const parts = [`${counts.reviewed} with both decisions`, `${counts.drafts} draft${counts.drafts === 1 ? "" : "s"}`];
  if (counts.shared) parts.push(`${counts.shared} opened in GitHub or copied`);
  if (counts.stale) parts.push(`${counts.stale} with changed evidence`);
  return `<div id="${esc(id)}" class="review-ledger" role="group" aria-label="Your reviews"><span class="field-label">Your reviews</span><strong>${reviewed} of ${total} reviewed ${esc(scope)}</strong> <span>(${counts.started} of ${counts.listed} listed started)</span>${counts.started ? ` <span class="ledger-detail">(${parts.join("; ")})</span>` : ""}<span class="ledger-actions"><button type="button" class="text-link" data-review-ledger="copy" ${counts.started ? "" : "disabled"}>Copy your reviews</button><button type="button" class="text-link" data-review-ledger="download" ${counts.started ? "" : "disabled"}>Download your reviews</button></span><span class="ledger-feedback" role="status" aria-live="polite"></span></div>`;
}

/** Copy or download every assessment this browser holds for the listed findings. */
export async function handOverReviews(how, { model, entries, counts, listing, strip, name = "review" }) {
  const text = reviewLedgerDocument(model, entries, counts, location.href, { listing }),
    feedback = strip?.querySelector(".ledger-feedback"),
    say = (message) => { if (feedback) feedback.textContent = message; };
  if (how === "download") {
    const url = URL.createObjectURL(new Blob([text], { type: "text/markdown" })),
      anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = `${model.id}-${name}-${model.revision.slice(0, 7)}.md`;
    document.body.append(anchor); anchor.click(); anchor.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
    say(`Downloaded ${anchor.download}.`);
    return;
  }
  try {
    await navigator.clipboard.writeText(text);
    say(`Copied ${counts.started} review${counts.started === 1 ? "" : "s"} as Markdown.`);
  } catch { say("Clipboard access is unavailable; download your reviews instead."); }
}
