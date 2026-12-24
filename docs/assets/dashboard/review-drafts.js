/** Human assessments stay local and are bound to the evidence reviewed. */
export const AGREEMENTS = {
  agree: "Agree",
  disagree: "Disagree",
  needs_clarification: "Need clarification",
};
export const CRITICALITIES = {
  critical: "Critical",
  not_critical: "Not critical",
  unsure: "Unsure",
};
/** Dataset correctness assessment; retain side values for existing local drafts. */
export const SIDES = {
  specification: "Dataset",
  document: "Define-XML",
  neither: "Neither",
  unsure: "Unsure",
};
/** How a completed assessment left this browser; the dashboard never confirms publication. */
export const SHARED = { github: "Opened in GitHub composer", clipboard: "Copied for GitHub" };

/** The reviewer's own browser storage, or one that reports itself unavailable. */
export function browserStorage() {
  try { return window.localStorage; }
  catch { return { getItem() { throw Error("Storage unavailable"); }, setItem() { throw Error("Storage unavailable"); } }; }
}

export function draftLabel(draft) {
  if (draft.status === "reviewed") return SHARED[draft.shared] || "Saved locally";
  return draft.status === "draft" ? "Draft" : "Not reviewed";
}

/** The reviewer's own status beside a finding; empty until they start. */
export const reviewStatus = (draft) =>
  draft.status === "unreviewed" ? "" : `Your review: ${draftLabel(draft)}${draft.stale ? " (evidence changed)" : ""}`;

/** Counts a listing can state about the reviewer's own work, with each issue's draft. */
export function reviewLedger(drafts, study, issues, report) {
  const entries = issues.map((issue) => ({ issue, draft: drafts.load(study, issue, report) }));
  const counts = { listed: issues.length, started: 0, drafts: 0, reviewed: 0, shared: 0, stale: 0 };
  for (const { draft } of entries) {
    if (draft.status === "unreviewed") continue;
    counts.started++;
    if (draft.stale) counts.stale++;
    if (draft.status === "reviewed") { counts.reviewed++; if (draft.shared) counts.shared++; }
    else counts.drafts++;
  }
  return { entries, counts };
}

/** Continue through the whole study, including stale assessments and partially filled drafts. */
export function nextUnreviewed(drafts, study, issues, report, currentId) {
  const at = issues.findIndex((issue) => issue.id === currentId);
  const ordered = [...issues.slice(at + 1), ...issues.slice(0, Math.max(0, at))];
  return ordered.find((issue) => drafts.load(study, issue, report).status !== "reviewed") || null;
}

export function evidenceSignature(issue, report) {
  const checks = report.review.checks.filter((c) => issue.check_ids.includes(c.id));
  return JSON.stringify([
    issue.id, issue.title, issue.summary, issue.expected, issue.observed, issue.action,
    checks.map((c) => [c.id, c.basis]).sort(),
    issue.trace.map((t) => [t.evidence_id, t.role]).sort(),
    report.trace_examples?.[`${issue.dataset}.${issue.variable}`] || null,
    // Findings without checks carry their own evidence; others keep their existing signature.
    ...(issue.basis ? [issue.basis] : []),
  ]);
}

export function createReviewDrafts(storage) {
  const memory = new Map();
  let available = true;
  const key = (study, issue) => `pilot7:human-review:v1:${study}:${issue.id}`;

  function load(study, issue, report) {
    const id = key(study, issue);
    let raw = memory.get(id);
    try { raw ??= JSON.parse(storage.getItem(id) || "null"); }
    catch { available = false; }
    if (!raw || raw.schema_version !== 1) raw = {};
    const signature = evidenceSignature(issue, report),
      stale = Boolean(raw.signature && raw.signature !== signature),
      agreement = Object.hasOwn(AGREEMENTS, raw.agreement) ? raw.agreement : "",
      criticality = Object.hasOwn(CRITICALITIES, raw.criticality) ? raw.criticality : "";
    const status = !stale && raw.status === "reviewed" && agreement && criticality
      ? "reviewed" : raw.signature ? "draft" : "unreviewed";
    return {
      schema_version: 1, signature, agreement, criticality,
      comment: typeof raw.comment === "string" ? raw.comment.slice(0, 10000) : "",
      side: Object.hasOwn(SIDES, raw.side) ? raw.side : "",
      option: issue.choices?.includes(raw.option) ? raw.option : "",
      status,
      shared: status === "reviewed" && Object.hasOwn(SHARED, raw.shared) ? raw.shared : "",
      updated_at: typeof raw.updated_at === "string" ? raw.updated_at : "",
      stale,
    };
  }

  function save(study, issue, report, input, complete = false) {
    if (complete && (!Object.hasOwn(AGREEMENTS, input.agreement) ||
      !Object.hasOwn(CRITICALITIES, input.criticality)))
      throw Error("Choose both an agreement assessment and a criticality assessment.");
    const value = {
      schema_version: 1, signature: evidenceSignature(issue, report),
      agreement: Object.hasOwn(AGREEMENTS, input.agreement) ? input.agreement : "",
      criticality: Object.hasOwn(CRITICALITIES, input.criticality) ? input.criticality : "",
      comment: String(input.comment || "").slice(0, 10000),
      side: Object.hasOwn(SIDES, input.side) ? input.side : "",
      option: issue.choices?.includes(input.option) ? input.option : "",
      status: complete ? "reviewed" : "draft",
      shared: complete && Object.hasOwn(SHARED, input.shared) ? input.shared : "",
      updated_at: new Date().toISOString(),
    };
    const id = key(study, issue);
    memory.set(id, value);
    try { storage.setItem(id, JSON.stringify(value)); available = true; }
    catch { available = false; }
    return { ...value, stale: false };
  }

  return { load, save, get available() { return available; } };
}
