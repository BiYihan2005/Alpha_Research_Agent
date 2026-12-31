// SVG charts drawn from numbers the engine returned.
import { el, signed, svg } from "./dom.js";

const LEFT = 46, RIGHT = 12, TOP = 18, BOTTOM = 22;

function ticks(low, high, count = 4) {
  const raw = (high - low) / count || 1;
  const power = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 5, 10].find((m) => m * power >= raw) * power;
  const list = [];
  for (let v = Math.ceil(low / step) * step; v <= high + step * 1e-6; v += step) list.push(Math.abs(v) < step * 1e-6 ? 0 : v);
  return list;
}

// Redraw at the real pixel width so text never scales.
function responsive(plot, draw) {
  let width = 0;
  new ResizeObserver(([entry]) => {
    const now = Math.round(entry.contentRect.width);
    if (now > 0 && now !== width) draw((width = now));
  }).observe(plot);
}

// Reuse the same display series in the overview and the full report. Never
// extend it into a period that the engine did not open.
export function cumulativeTrace(run, row) {
  const daily = row.daily_rank_ic;
  let sum = 0;
  const last = daily.reduce((found, v, i) => v === null ? found : i, -1);
  return run.dates.map((_, i) => i > last ? null : (sum += daily[i] ?? 0));
}

// One line over dates, with a tooltip and optional drag selection.
export function lineChart({ dates, values, reference, format, height = 210, split, zero, label, onSelect, tip, initial, phases = false }) {
  const plot = el("div", { class: `plot${onSelect ? " pick" : ""}` });
  const bubble = el("div", { class: "tip", hidden: true });
  let range = initial ? [dates.indexOf(initial.start), dates.indexOf(initial.end)] : null;
  if (range?.includes(-1)) range = null;
  let draw;
  responsive(plot, (width) => draw(width));
  draw = (width) => {
    const known = [...values, ...(reference ?? [])].filter((v) => v !== null);
    let low = Math.min(...known, ...(zero ? [0] : [])), high = Math.max(...known, ...(zero ? [0] : []));
    const pad = (high - low || 1) * 0.06;
    low -= pad; high += pad;
    const x = (i) => LEFT + (i / Math.max(dates.length - 1, 1)) * (width - LEFT - RIGHT);
    const y = (v) => TOP + ((high - v) / (high - low)) * (height - TOP - BOTTOM);
    const root = svg("svg", { viewBox: `0 0 ${width} ${height}`, height, role: "img", "aria-label": label });
    for (const t of ticks(low, high)) {
      root.append(svg("line", { class: zero && t === 0 ? "zero" : "grid", x1: LEFT, x2: width - RIGHT, y1: y(t), y2: y(t) }),
        text(LEFT - 6, y(t) + 4, format(t), "end"));
    }
    const count = Math.max(2, Math.min(5, Math.floor(width / 120)));
    for (let k = 0; k < count; k++) {
      const i = Math.round((k / (count - 1)) * (dates.length - 1));
      if (phases) root.append(svg("line", { class:"grid", x1:x(i), x2:x(i), y1:TOP, y2:height-BOTTOM }));
      root.append(text(x(i), height - 5, dates[i].slice(0, 7), k === 0 ? "start" : k === count - 1 ? "end" : "middle"));
    }
    let path = "", pen = false, heldOut = "";
    values.forEach((v, i) => {
      if (v === null) { pen = false; return; }
      if (phases && split && i >= split.index) {
        if (!heldOut && pen) heldOut = "M" + x(i-1) + " " + y(values[i-1]);
        heldOut += (heldOut ? "L" : "M") + x(i) + " " + y(v);
        return;
      }
      path += `${pen ? "L" : "M"}${x(i).toFixed(1)} ${y(v).toFixed(1)}`;
      pen = true;
    });
    const brush = svg("rect", { class: "brush", y: TOP, height: height - TOP - BOTTOM, width: 0, x: 0 });
    if (reference) root.append(svg("path", { class: "line ref", d: "M" + reference.map((v, i) => `${x(i).toFixed(1)} ${y(v).toFixed(1)}`).join("L") }));
    root.append(brush, svg("path", { class: "line", d: path }));
    if (heldOut) root.append(svg("path", {class:"line held", d:heldOut}));
    if (phases) {
      const end = values.findLastIndex(v=>v!==null);
      if (end >= 0) root.append(svg("circle", {cx:x(end), cy:y(values[end]), r:4.5, class:heldOut?"last held":"last"}));
    }
    if (split) {
      const sx = x(split.index), right = sx > width * 0.7;
      root.append(svg("line", { class: "split", x1: sx, x2: sx, y1: 2, y2: height - BOTTOM }), text(sx + (right ? -4 : 4), 11, split.text, right ? "end" : "start"));
    }
    const cursor = svg("line", { class: "cursor", y1: TOP, y2: height - BOTTOM, visibility: "hidden" });
    const dot = svg("circle", { class: "dot", r: 4.5, visibility: "hidden" });
    root.append(cursor, dot);
    const paint = () => {
      if (!range) return brush.setAttribute("width", 0);
      const [a, b] = [Math.min(...range), Math.max(...range)];
      brush.setAttribute("x", x(a));
      brush.setAttribute("width", Math.max(x(b) - x(a), 1));
    };
    paint();
    const at = (event) => {
      const box = root.getBoundingClientRect();
      const share = ((event.clientX - box.left) * (width / box.width) - LEFT) / (width - LEFT - RIGHT);
      return Math.round(Math.min(1, Math.max(0, share)) * (dates.length - 1));
    };
    let from = null;
    root.addEventListener("pointermove", (event) => {
      const i = at(event);
      if (from !== null) { range = [from, i]; paint(); }
      bubble.hidden = false;
      bubble.replaceChildren(...tip(i).map((line) => el("div", {}, line)));
      const left = x(i) > width / 2;
      bubble.style.left = left ? "auto" : `${x(i) + 12}px`;
      bubble.style.right = left ? `${width - x(i) + 12}px` : "auto";
      cursor.setAttribute("x1", x(i)); cursor.setAttribute("x2", x(i)); cursor.setAttribute("visibility", "visible");
      dot.setAttribute("visibility", values[i] === null ? "hidden" : "visible");
      if (values[i] !== null) { dot.setAttribute("cx", x(i)); dot.setAttribute("cy", y(values[i])); }
    });
    const hide = () => { bubble.hidden = true; cursor.setAttribute("visibility", "hidden"); dot.setAttribute("visibility", "hidden"); };
    root.addEventListener("pointerleave", hide);
    if (onSelect) {
      root.addEventListener("pointerdown", (event) => { from = at(event); range = [from, from]; root.setPointerCapture(event.pointerId); event.preventDefault(); });
      root.addEventListener("pointerup", () => {
        if (from === null) return;
        from = null;
        const [a, b] = [Math.min(...range), Math.max(...range)];
        if (b > a) onSelect(dates[a], dates[b]);
      });
      root.addEventListener("pointercancel", () => { from = null; });
    }
    plot.replaceChildren(root, bubble);
  };
  return plot;
}

function text(x, y, content, anchor = "start") {
  const node = svg("text", { x, y, "text-anchor": anchor });
  node.textContent = content;
  return node;
}

function bar(x, width, from, to) {
  // Rounded at the data end only, square on the zero line.
  const r = Math.min(4, width / 2, Math.abs(to - from)), s = to < from ? -1 : 1;
  return `M${x} ${from}V${to - s * r}Q${x} ${to} ${x + r} ${to}H${x + width - r}Q${x + width} ${to} ${x + width} ${to - s * r}V${from}Z`;
}

// Group averages, in-sample and out-of-sample side by side.
export function groupChart({ series, height = 210, label }) {
  const plot = el("div", { class: "plot" });
  const bubble = el("div", { class: "tip", hidden: true });
  responsive(plot, (width) => {
    const all = series.flatMap((s) => s.values);
    let low = Math.min(0, ...all), high = Math.max(0, ...all);
    const pad = (high - low || 1) * 0.08;
    low -= pad; high += pad;
    const y = (v) => TOP + ((high - v) / (high - low)) * (height - TOP - BOTTOM);
    const n = series[0].values.length, slot = (width - LEFT - RIGHT) / n;
    const thick = Math.min(24, (slot * 0.7 - 2 * (series.length - 1)) / series.length);
    const root = svg("svg", { viewBox: `0 0 ${width} ${height}`, height, role: "img", "aria-label": label });
    for (const t of ticks(low, high)) {
      root.append(svg("line", { class: t === 0 ? "zero" : "grid", x1: LEFT, x2: width - RIGHT, y1: y(t), y2: y(t) }), text(LEFT - 6, y(t) + 4, `${signed(t * 100, 1)}%`, "end"));
    }
    for (let g = 0; g < n; g++) {
      const middle = LEFT + slot * (g + 0.5), total = thick * series.length + 2 * (series.length - 1);
      series.forEach((s, k) => root.append(svg("path", { class: s.mark, d: bar(middle - total / 2 + k * (thick + 2), thick, y(0), y(s.values[g])) })));
      root.append(text(middle, height - 5, g === 0 ? "最低" : g === n - 1 ? "最高" : String(g + 1), "middle"));
      const hit = svg("rect", { x: LEFT + slot * g, y: TOP, width: slot, height: height - TOP - BOTTOM, fill: "transparent" });
      hit.addEventListener("pointerenter", () => {
        bubble.hidden = false;
        bubble.replaceChildren(el("div", {}, `第 ${g + 1} 组`), ...series.map((s) => el("div", {}, `${s.name} ${signed(s.values[g] * 100, 2)}%`)));
        const left = middle > width / 2;
        bubble.style.left = left ? "auto" : `${middle + slot / 2}px`;
        bubble.style.right = left ? `${width - middle + slot / 2}px` : "auto";
      });
      hit.addEventListener("pointerleave", () => { bubble.hidden = true; });
      root.append(hit);
    }
    plot.replaceChildren(root, bubble);
  });
  return plot;
}
