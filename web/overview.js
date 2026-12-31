// Home. One card lets the visitor guess about a real saying before the prices answer.
import { cumulativeTrace } from "./charts.js";
import { blank } from "./blank.js";
import { el, signed, svg } from "./dom.js";
import { explain } from "./explain.js";

const link = (href, content, style = "") => el("a", { href, class: style }, content);
const starters = [
  ["cn-vol", "低波动", "过去 5 日波动较小的股票，未来 5 日跑赢同期平均"],
  ["cn-rebound", "超跌反弹", "过去 5 日跌幅较大的股票，未来 5 日跑赢同期平均"],
  ["cn-stall", "放量滞涨", "成交量放大而涨幅落后的股票，未来 5 日跑输同期平均"],
];
const TEASER = 0.32;

const held = (row) => row.checks?.find((c) => c.id === "out_sample");

// The reason for the verdict, with the recorded numbers behind it.
function inShort(run) {
  const row = run.results[0], last = held(row);
  if (row.in_sample?.rank_ic * row.direction < 0) return `样本内 RankIC 为 ${signed(row.in_sample.rank_ic)}，方向与假设相反，因此未进入样本外检验。`;
  if (last && !last.passed) {
    const same = row.out_sample.rank_ic * row.direction > 0;
    return `样本内各项检查均通过。样本外 RankIC 为 ${signed(row.out_sample.rank_ic)}，${same ? "方向与假设一致" : "方向与假设相反"}，p 值为 ${row.out_sample.p.toFixed(2)}，高于 ${run.spec.alpha} 的标准，不能排除偶然因素。`;
  }
  return explain(run);
}

const icon = (d) => svg("svg", { viewBox: "0 0 24 24", "aria-hidden": "true" }, svg("path", { d }));
const ICONS = {
  write: "M4 20h4L19 9l-4-4L4 16zM13 7l4 4", lock: "M6 11h12v9H6zM8.5 11V8a3.5 3.5 0 0 1 7 0v3", chart: "M4 19h16M6 15l4-5 3 3 5-7",
  word: "M5 5h9a4 4 0 0 1 4 4v10H9a4 4 0 0 1-4-4zM9 9h5M9 13h5", help: "M9 9.2a3 3 0 1 1 4.4 2.6c-1 .5-1.4 1.1-1.4 2.2M12 17.4v.1M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18",
  chip: "M7 7h10v10H7zM10 3v4M14 3v4M10 17v4M14 17v4M3 10h4M3 14h4M17 10h4M17 14h4", plug: "M8 3v5M16 3v5M6 8h12v3a6 6 0 0 1-12 0zM12 17v4",
  file: "M6 3h8l4 4v14H6zM12 11v6M9 14l3-3 3 3",
  code: "M8 7l-5 5 5 5M16 7l5 5-5 5", book: "M4 5h6a2 2 0 0 1 2 2v12a2 2 0 0 0-2-2H4zM20 5h-6a2 2 0 0 0-2 2v12a2 2 0 0 1 2-2h6z", talk: "M4 5h16v11H11l-4 4v-4H4z",
};

// The running total, turned so that up always means "in the stated direction".
function curve(run) {
  const row = run.results[0], values = cumulativeTrace(run, row).map((v) => v === null ? null : v * row.direction);
  const known = values.filter((v) => v !== null), low = Math.min(0, ...known), high = Math.max(0, ...known);
  const at = (v, i) => [i * 1000 / (values.length - 1), 20 + (1 - (v - low) / (high - low || 1)) * 260];
  const list = values.map((v, i) => v === null ? null : at(v, i)).filter(Boolean);
  const line = list.map((p, i) => `${i ? "L" : "M"}${p[0].toFixed(1)} ${p[1].toFixed(1)}`).join("");
  return { line, area: `${line}L${list.at(-1)[0].toFixed(1)} 300L0 300Z`, end: list.findLast((p) => p[0] <= TEASER * 1000), opened: list.at(-1)[0] > run.spec.in_sample * 1000 + 20 };
}

function question([id, , claim], run) {
  const { line, area, end, opened } = curve(run), data = run.dataset;
  const mark = el("span", { class: "mark", "aria-hidden": "true" }, "?");
  mark.style.left = `${end[0] / 10}%`;
  mark.style.top = `${end[1] / 3}%`;
  const plot = el("div", { class: "plotted" },
    svg("svg", { viewBox: "0 0 1000 300", preserveAspectRatio: "none", role: "img", "aria-label": `“${claim}”从 ${data.start} 到 ${data.end} 的累计 RankIC` },
      svg("path", { d: area, class: "area" }), svg("path", { d: line, class: "line" })),
    mark, el("div", { class: "later" }, el("span", {}, opened ? "样本外" : "样本外（未检验）")));
  const reply = el("div", { class: "reply", role: "status" }, el("p", {}, "曲线为累计 RankIC，即因子排名与后续收益排名的每日相关系数之和。曲线上升，表示该时段的结果与假设方向一致。请判断：这一假设能否通过检验？"));
  const box = el("div", { class: "case" }, el("div", { class: "case-text" }, el("h2", {}, claim), reply), plot);
  const open = () => {
    box.classList.add("open");
    reply.replaceChildren(el("strong", { class: run.conclusion.level }, { passed: "通过检验", insufficient: "证据不足" }[run.conclusion.level] ?? "未通过检验"),
      el("p", {}, inShort(run)), link("#" + id, "查看完整结果", "act soft"));
  };
  reply.append(el("div", { class: "guess" }, el("button", { type: "button", class: "primary", onclick: open }, "能通过"), el("button", { type: "button", onclick: open }, "不能通过")));
  return box;
}

function quiz(catalog) {
  const ready = starters.filter(([id]) => catalog?.runs?.[id]);
  if (!ready.length) return null;
  const cases = ready.map((s) => question(s, catalog.runs[s[0]])), data = catalog.runs[ready[0][0]].dataset;
  const body = el("div", { class: "quiz-body" }, cases[0]);
  const tabs = ready.map(([, saying], i) => el("button", { type: "button", "aria-pressed": String(!i), onclick: () => {
    tabs.forEach((t, j) => t.setAttribute("aria-pressed", String(i === j)));
    body.replaceChildren(cases[i]);
  } }, saying));
  return el("section", { class: "quiz", "aria-label": "检验示例" }, el("div", { class: "pills" }, tabs), body,
    el("p", { class: "quiz-note" }, `预计算示例。数据为 ${data.assets} 只沪市股票 ${data.start} 至 ${data.end} 的日线，“同期平均”指这 ${data.assets} 只股票的平均收益。曲线已按假设方向调整符号，不代表投资收益。`));
}

// One hundred made-up markets as dots; the filled ones were wrongly called "a pattern".
function dots(filled, label) {
  const picture = svg("svg", { viewBox: "0 0 200 200", role: "img", "aria-label": label });
  for (let i = 0; i < 100; i++) picture.append(svg("circle", { cx: 10 + (i % 10) * 20, cy: 10 + Math.floor(i / 10) * 20, r: 6.6, class: i < filled ? "wrong" : "right" }));
  return picture;
}

// Two groups only: what the visitor brings, and where to learn. Everything else lives inside those pages.
const groups = (status) => {
  const model = status?.sources.find((s) => s.id === "llm"), own = status?.datasets.some((d) => ["api", "user"].includes(d.kind));
  return [
    ["接入数据与模型", "connect", [
      ["#data/model", "chip", "AI 模型接口", model ? `已连接 ${model.label}` : "DeepSeek、Kimi、通义千问、OpenAI 等，使用自有 Key"],
      ["#data/market", "plug", "行情接口", "Tushare（A 股）、Twelve Data、Massive、FMP、Binance"],
      ["#data", "file", "本地数据", own ? "已载入自有数据，可继续导入" : "导入 CSV 文件，自动识别列名"]]],
    ["学习与社区", "", [
      ["#learn/lessons", "book", "入门课程", "共五节，含练习与名词表"],
      ["#learn/prompts", "help", "AI 提问模板", "用于处理报错、配置接口和解读结果"],
      ["#ideas", "talk", "假设库与社区", "检验示例、讨论与书单"]]],
  ];
};

export function homePage(root, catalog, actions, status) {
  const line = blank();
  const go = (event) => { event.preventDefault(); actions.check(line.text()); };
  root.replaceChildren(el("div", { class: "wrap home" },
    el("section", { class: "top" },
      el("h1", {}, "用历史数据", el("em", {}, "检验选股假设")),
      el("p", {}, "面向课题研究者与个人量化初学者的因子检验工具。", el("mark", {}, "无需编写代码，内置 A 股日线，可接入自有数据与 AI 模型。"))),
    el("div", { class: "desk" },
      el("section", { class: "maker", "aria-labelledby": "maker-title" },
        el("h2", { id: "maker-title" }, "开始一次检验"),
        el("form", { onsubmit: go }, line.node, el("div", { class: "actions" }, el("button", { type: "submit", class: "big" }, "生成检验方案"), link("#guide", "查看示例讲解"))),
        el("ol", {}, ["提出假设", "锁定方案", "查看结论"].map((step) => el("li", {}, step)))),
      groups(status).map(([title, style, items]) => el("nav", { class: `group ${style}`, "aria-label": title }, el("h2", {}, title),
        items.map(([href, name, label, text]) => link(href, [icon(ICONS[name]), el("div", {}, el("strong", {}, label), el("span", {}, text))]))))),
    quiz(catalog),

    el("section", { class: "soft-card luck", id: "method" },
      el("div", {}, el("h2", {}, "尝试次数越多，", el("em", {}, "检验标准越严格")),
        el("p", {}, "在同一份数据上尝试多个公式，仅凭偶然也可能得到显著结果。我们在 100 个不含规律的模拟市场中各检验 10 个公式：早期规则（v0.1）在 83 个市场中出现误报，现行规则降至 1 个。"),
        el("p", {}, "现行规则会记录尝试次数，第 m 个公式的 p 值须不高于 0.05 ÷ m。更严格的标准也会造成漏检：在另外 100 个植入规律的模拟市场中，检出 84 个，漏检 16 个。"),
        link("#about", "查看判定标准", "act soft")),
      el("div", { class: "dots" }, el("figure", {}, dots(83, "早期规则在 100 个市场中误报 83 个"), el("figcaption", {}, el("b", {}, "83"), "早期规则误报的市场数")),
        el("figure", {}, dots(1, "现行规则在 100 个市场中误报 1 个"), el("figcaption", {}, el("b", {}, "1"), "现行规则误报的市场数"))))));
}
