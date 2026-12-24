/** A reviewer can paste this assessment into the shared GitHub discussion. */
import { AGREEMENTS, CRITICALITIES, SIDES, draftLabel } from "./review-drafts.js";

/** A finding is named by its variable or dataset, or by its own label when it spans datasets. */
export const findingName = (issue) => issue.label || issue.dataset + (issue.variable ? "." + issue.variable : "");

/** A link back to the finding; an offline copy has no address to share. */
function contextLink(model, issue, pageUrl) {
  const url = new URL(pageUrl);
  if (!/^https?:$/.test(url.protocol)) return [];
  url.search = "";
  url.searchParams.set("v", model.revision.slice(0, 7));
  url.hash = issue.anchor || `${model.id}/overview/${issue.dataset}?findingSearch=${encodeURIComponent(findingName(issue))}`;
  return [`[Open finding context](${url.href})`];
}

const optionalAnswer = (review) => [
  ...(SIDES[review.side] ? [`**Which source is right?** ${SIDES[review.side]}`] : []),
  ...(review.option ? [`**Recommended option:** ${review.option}`] : []),
];
const support = (issue) => [
  ...(issue.datasets?.length ? [`**Datasets:** ${issue.datasets.join(", ")}`] : []),
  ...(issue.check_ids.length ? [`**Supporting checks:** ${issue.check_ids.map((id) => "`" + id + "`").join(", ")}`] : []),
];

export function reviewComment(model, issue, review, pageUrl) {
  if (!Object.hasOwn(AGREEMENTS, review.agreement) ||
      !Object.hasOwn(CRITICALITIES, review.criticality))
    throw Error("Choose both an agreement assessment and a criticality assessment.");
  return [
    `## Review: ${findingName(issue)} - ${issue.title}`,
    "",
    `**Agreement:** ${AGREEMENTS[review.agreement]}`,
    `**Criticality:** ${CRITICALITIES[review.criticality]}`,
    ...optionalAnswer(review),
    "", review.comment.trim() || "No additional comments.",
    "", `**Study:** ${model.id}`,
    `**Finding:** \`${issue.id}\``,
    `**Evidence revision:** \`${model.revision}\``,
    ...support(issue),
    ...contextLink(model, issue, pageUrl),
  ].join("\n");
}

/** Every assessment the reviewer started in this browser, as one document to hand over. */
export function reviewLedgerDocument(model, entries, counts, pageUrl, context = {}) {
  const lines = [
    `# Review of ${model.title} (${model.id})`,
    "", "**Reviewer:** (add your name)",
    `**Date:** ${context.date || new Date().toISOString().slice(0, 10)}`,
    `**Listed with:** ${context.listing || "no filters"}`,
    `**Evidence revision:** \`${model.revision}\``,
    `**Reviewed in this browser:** ${counts.started} of ${counts.listed} listed findings; ${counts.reviewed} with both decisions, ${counts.drafts} still drafts${counts.stale ? `, ${counts.stale} with changed evidence` : ""}.`,
    "", "These assessments are a reviewer's own record. They do not resolve a finding or approve a dataset.",
  ];
  for (const { issue, draft } of entries) {
    if (draft.status === "unreviewed") continue;
    lines.push("", `## ${findingName(issue)} - ${issue.title}`, "",
      `**Agreement:** ${AGREEMENTS[draft.agreement] || "(not chosen)"}`,
      `**Criticality:** ${CRITICALITIES[draft.criticality] || "(not chosen)"}`,
      ...optionalAnswer(draft),
      `**Status:** ${draftLabel(draft)}${draft.stale ? " (evidence changed)" : ""}`,
      "", draft.comment.trim() || "No additional comments.",
      "", `**Finding:** \`${issue.id}\``,
      ...support(issue),
      ...contextLink(model, issue, pageUrl));
  }
  return lines.join("\n") + "\n";
}
