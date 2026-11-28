/** PHMPT overview charts: a tooltip on each stacked bar of docs/phmpt/index.md.
 *
 * phmpt/scripts/site/build_pages.py (`bar`) writes every bar's title and total, and each segment's value, name,
 * share of the bar and meaning, as data- attributes. Hovering a bar, or focusing it with the keyboard, lists every
 * segment of that bar with its number; the segment under the pointer is emphasized and its meaning shown. The
 * same numbers are printed beside each bar and in the results tables, so the tooltip never holds the only copy.
 * Text is inserted with textContent only. */

/** The tooltip's content for one bar: its title and total, and one row per segment, the active one marked. */
export function tipModel(bar, segments, active = -1) {
  const rows = segments.map((s, i) => ({
    key: s.key, value: s.value, name: s.name, share: s.share, meaning: s.meaning, active: i === active,
  }));
  const on = rows.find((r) => r.active);
  return { title: bar.title || "", total: bar.total || "", rows, meaning: on ? on.meaning : "" };
}

/** Which segment the pointer is over: the one containing x, else the nearest, or -1 outside the bar. */
export function activeIndex(boxes, x, bar) {
  if (!boxes.length || x < bar.left || x > bar.right) return -1;
  let best = -1;
  let gap = Infinity;
  boxes.forEach((b, i) => {
    const d = x < b.left ? b.left - x : x > b.right ? x - b.right : 0;
    if (d < gap) { gap = d; best = i; }
  });
  return best;
}

/** Where the tooltip goes, in viewport coordinates: beside the point, kept inside the viewport. */
export function placeTip(x, y, width, height, view, offset = 14) {
  let left = x + offset;
  let top = y + offset;
  if (left + width > view.width - 8) left = Math.max(8, x - offset - width);
  if (top + height > view.height - 8) top = Math.max(8, y - offset - height);
  return { left, top };
}

const SEGMENT = "phmpt-seg";

function segmentsOf(bar) {
  return [...bar.querySelectorAll(`.${SEGMENT}`)].map((el) => ({
    el,
    key: [...el.classList].find((c) => c.startsWith("phmpt-c-")) || "",
    value: el.dataset.value || "",
    name: el.dataset.name || "",
    share: el.dataset.share || "",
    meaning: el.dataset.meaning || "",
  }));
}

let tip = null;
let current = null;

function tipElement() {
  if (tip && tip.isConnected) return tip;
  tip = document.createElement("div");
  tip.className = "phmpt-tip";
  tip.setAttribute("aria-hidden", "true"); // the bar's aria-label already states every number
  tip.hidden = true;
  document.body.appendChild(tip);
  return tip;
}

function el(tag, cls, text) {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text !== undefined) e.textContent = text;
  return e;
}

function render(model) {
  const box = tipElement();
  box.replaceChildren();
  const head = el("p", "phmpt-tip-title", model.title);
  if (model.total) head.append(" ", el("small", "", model.total));
  const list = el("ul", "phmpt-tip-rows");
  for (const r of model.rows) {
    const li = el("li", r.active ? "is-active" : "");
    li.append(el("span", `phmpt-tip-key ${r.key}`), el("strong", "", r.value), el("span", "", r.name),
      el("small", "", r.share));
    list.append(li);
  }
  box.append(head, list);
  if (model.meaning) box.append(el("p", "phmpt-tip-meaning", model.meaning));
  box.style.left = "0px"; // measured at the page origin, where max-width alone limits it
  box.style.top = "0px";
  box.hidden = false;
  return box;
}

function show(bar, active, at) {
  const segs = segmentsOf(bar);
  if (!segs.length) return;
  if (current && current !== bar) clear();
  current = bar;
  bar.classList.toggle("is-hover", active >= 0);
  segs.forEach((s, i) => s.el.classList.toggle("is-active", i === active));
  const box = render(tipModel({ title: bar.dataset.title, total: bar.dataset.total }, segs, active));
  const r = box.getBoundingClientRect();
  const pos = placeTip(at.x, at.y, r.width, r.height, { width: window.innerWidth, height: window.innerHeight });
  // Placed on the page, not the viewport, so a scroll carries it along with its bar.
  box.style.left = `${pos.left + window.scrollX}px`;
  box.style.top = `${pos.top + window.scrollY}px`;
}

function clear() {
  if (current) {
    current.classList.remove("is-hover");
    for (const s of current.querySelectorAll(`.${SEGMENT}.is-active`)) s.classList.remove("is-active");
  }
  current = null;
  if (tip) tip.hidden = true;
}

/** The bar a pointer or focus event belongs to: the bar itself, or the bar in the same track. */
function barOf(target) {
  const track = target instanceof Element ? target.closest(".phmpt-viz .phmpt-track") : null;
  return track ? track.querySelector(".phmpt-bar[data-title]") : null;
}

function onPointer(e) {
  const bar = barOf(e.target);
  if (!bar) { if (current) clear(); return; }
  const segs = segmentsOf(bar);
  const i = activeIndex(segs.map((s) => s.el.getBoundingClientRect()), e.clientX, bar.getBoundingClientRect());
  show(bar, i, { x: e.clientX, y: e.clientY });
}

function onFocus(e) {
  const bar = barOf(e.target);
  if (!bar) return;
  const r = bar.getBoundingClientRect();
  show(bar, -1, { x: r.left, y: r.bottom });
}

if (typeof document !== "undefined") {
  document.addEventListener("pointermove", onPointer, { passive: true });
  document.addEventListener("pointerdown", onPointer, { passive: true });
  document.addEventListener("focusin", onFocus);
  document.addEventListener("focusout", (e) => { if (barOf(e.target)) clear(); });
  document.documentElement.addEventListener("mouseleave", clear);
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") clear(); });
  if (typeof document$ !== "undefined") document$.subscribe(clear);
}
