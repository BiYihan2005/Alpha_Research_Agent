// Small DOM helpers. All text goes in as text nodes, never as HTML.
export const $ = (id) => document.getElementById(id);

export function el(tag, attributes = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(attributes)) {
    if (value === undefined || value === null || value === false) continue;
    if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
    else if (key === "class") node.className = value;
    else node.setAttribute(key, value === true ? "" : value);
  }
  node.append(...children.flat(3).filter((c) => c !== null && c !== undefined && c !== false));
  return node;
}

export function svg(tag, attributes = {}, ...children) {
  const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [key, value] of Object.entries(attributes)) node.setAttribute(key, value);
  node.append(...children);
  return node;
}

const SHAPES = {
  ok: "M3 7.5 6 10.5 11.5 4", bad: "M4 4l6 6M10 4l-6 6", warn: "M7 3v5M7 10.6v.4", none: "M4 7h6", wait: "M7 4v3.5l2 1.2",
};

export function tag(kind, text) {
  const icon = svg("svg", { viewBox: "0 0 14 14", "aria-hidden": "true" },
    svg("path", { d: SHAPES[kind], fill: "none", stroke: "currentColor", "stroke-width": 2, "stroke-linecap": "round", "stroke-linejoin": "round" }));
  return el("span", { class: `tag ${kind === "wait" ? "none" : kind}` }, icon, text);
}

export const signed = (value, digits = 3) => (value === null || value === undefined ? "—" : `${value > 0 ? "+" : value < 0 ? "−" : ""}${Math.abs(value).toFixed(digits)}`);
export const percent = (value, digits = 0) => (value === null || value === undefined ? "—" : `${(value * 100).toFixed(digits)}%`);
// The return window in words. ``skip`` is only present for days 6 to 20.
export const span = (spec) => (spec.skip ? `第 ${spec.skip + 1}–${spec.horizon} 日` : `${spec.horizon} 日`);

export function table(head, rows, attributes = {}) {
  return el("div", { class: "scroll" }, el("table", attributes,
    el("thead", {}, el("tr", {}, head.map((h) => el("th", { scope: "col", class: h.num && "num" }, h.text ?? h)))),
    el("tbody", {}, rows)));
}
