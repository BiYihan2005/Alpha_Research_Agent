// Read only the engine's recorded checks. Never re-score a candidate in the browser.
import { el, signed, span } from "./dom.js";

const WHY = {
  sample: "标的或交易日过少时，个别异常值会明显影响结果。检验要求标的数量和有效天数均达到最低标准。",
  direction: "预期方向须在检验前确定。若看到结果后再调整方向，任何结果都可以解释为“成立”。",
  strength: "方向一致并不足够。RankIC 过低时，因子对收益排名的区分能力有限，研究价值较低。",
  significance: "同一份数据上检验的公式越多，偶然得到显著结果的概率越高，因此 p 值门槛随尝试次数收紧。沿用历史实验时，保留当时的门槛。",
  increment: "组合条件的效果可能只来自其中一项。该项检查会剔除单个条件已解释的部分，判断组合是否仍有额外信息。",
  redundancy: "写法不同的公式可能产生几乎相同的排名。该项检查比较新公式与已通过因子的相关性，避免重复计入。",
  complexity: "公式越复杂，越容易过度拟合历史数据，也越难给出经济含义上的解释。",
  out_sample_size: "样本外区间须达到最低交易日数，否则少数交易日的波动即可改变结论。",
  out_sample: "样本内用于筛选公式，样本外用于独立复核方向与显著性。若根据样本外结果反复修改公式，该检验将失去作用。",
  legal: "检查公式的语法、字段和窗口参数，拒绝引用未来数据的写法。",
  compute: "确认公式能得到有效且有差异的因子值，并验证修改未来数据不会改变历史因子值。",
};

export function checkHelp(id) {
  return Object.hasOwn(WHY, id) ? WHY[id] : "该标准在检验前确定，不随结果调整。";
}

const FIX = {
  look_ahead: "窗口参数为负数时会引用未来数据。如需使用 5 日前的收盘价，请写作 ts_delay(close, 5)。",
  leakage: "修改后续行情后，此前的因子值发生变化，说明公式引用了未来信息。请检查数据日期与公式写法。",
  window: "窗口参数须为正整数，不能使用算式、小数或字段名。允许范围见报错信息。",
  unknown_field: "字段名称无法识别。收盘价为 close，成交量为 volume，完整列表见公式手册。",
  missing_column: "当前数据缺少公式所需字段。请更换数据，或改用已有字段。",
  unknown_operator: "算子名称无法识别，请检查拼写。可用算子见公式手册。",
  unsupported_operator: "当前引擎尚未实现该算子。请选用公式手册中列出的算子。",
  signature: "参数数量或顺序不正确。参数按位置填写，不写参数名，例如 ts_delay(close, 5)。",
  no_field: "公式未包含任何行情字段，无法区分不同标的。请至少使用一个字段，例如 close。",
  argument_type: "参数类型不正确。例如，窗口参数须为整数，不能使用成交量等字段。",
  too_complex: "公式超出复杂度上限。请拆分假设，先检验主要条件，再逐项增加。",
  syntax: "公式语法有误，请检查括号与逗号是否为英文字符并正确配对。此处仅支持公式，不支持 Python 代码。",
  empty: "公式未得到有效数值。请检查缺失值、除数是否为零，以及窗口是否超出数据长度。",
  coverage: "有效因子值的比例过低。请检查缺失值、停牌和窗口长度。",
  neutral: "中性化需要行业或市值字段，且每日标的数量应明显多于行业数量。请更换数据，或在方案中将中性化设为“不处理”。",
  constant: "同一交易日所有标的的因子值相同，无法排序。请检查公式是否将差异项抵消。",
};

export function formulaHelp(errorKind) {
  return Object.hasOwn(FIX, errorKind) ? FIX[errorKind] : "请对照公式手册检查字段、括号与参数顺序。";
}

function primary(record, selectedName) {
  const rows = record.results ?? [];
  const candidates = rows.filter((r) => r.role !== "control");
  return (selectedName && rows.find((r) => r.name === selectedName))
    || candidates.find((r) => r.status === "passed")
    || candidates.find((r) => r.status === "insufficient")
    || candidates.find((r) => r.in_sample) || candidates[0];
}

function describe(record, r) {
  if (!r || r.status === "pending") return "本次检验尚无结果。";
  if (r.status === "control") return "该公式为对照项，用于判断组合条件是否提供了额外信息。";
  if (r.status === "illegal") return formulaHelp(r.validation?.error_type);
  if (r.status === "compute_failed") return formulaHelp(r.error_kind);
  if (r.status === "error") return "该公式未完成计算。请根据报错信息修正后重新检验。";
  const expected = (r.direction === -1 || (!r.direction && record.answers?.outcome === "lower")) ? "跑输" : "跑赢";
  const title = r.title ? `“${r.title}”` : "这条";
  if (r.status === "passed") {
    const note = record.dataset?.kind === "synthetic"
      ? "检验使用合成数据，结论不适用于真实市场。"
      : r.after_cost?.out_sample?.net <= 0
        ? "按估算的交易成本扣除后，样本外超额收益不为正，说明排序能力未能转化为可实现的收益。"
        : "交易成本为估算值，历史结果不代表未来表现。";
    return `${title}因子值较高的标的，在样本内和样本外均倾向于${expected}同期平均，与假设一致。${note}`;
  }
  const failed = (id) => r.checks?.find((c) => c.id === id && !c.passed);
  if (r.status === "insufficient") {
    if (failed("sample")) {
      const size = failed("sample");
      return `数据量未达到最低标准，无法得出结论。实际为${size.value}，要求${size.need}。`;
    }
    return "样本外交易日数未达到最低标准，无法得出结论。请使用时间跨度更长的数据。";
  }
  if (failed("direction")) {
    const ic = r.in_sample?.rank_ic;
    const why = Number.isFinite(ic) && ic !== 0
      ? `样本内 RankIC 为 ${signed(ic)}，方向与假设相反` : "样本内未显示出该方向";
    return `假设预期${title}因子值较高的标的${expected}同期平均，但${why}。如需检验相反方向，应作为新假设另行登记。`;
  }
  if (failed("strength")) return `${title}公式的方向与假设一致，但 RankIC 未达到最低强度，对收益排名的区分不够明显，因此未进行样本外检验。`;
  if (failed("significance")) {
    const check = failed("significance");
    const trials = r.trials ?? record.trials;
    const reason = trials > 1
      ? `该数据在同一预测期下已检验 ${trials} 个公式，p 值门槛相应收紧。`
      : "该结果不能排除偶然因素。";
    return reason + `${title}公式的显著性未达到标准（${String(check.value).split("（")[0]}，要求 ${String(check.need).split("，")[0]}）。`;
  }
  if (failed("increment")) return "剔除单个条件已解释的部分后，组合条件的剩余信息不显著，不足以支持该组合。";
  if (failed("redundancy")) return "该公式的排名与已通过的因子高度相关，不视为新的因子。";
  if (failed("complexity")) return "公式复杂度超过上限，过拟合风险较高。建议拆分为更简单的条件分别检验。";
  if (failed("out_sample")) return `${title}公式通过了样本内检查，但样本外检验未达到标准，假设未能得到独立验证。`;
  return "现有数据不足以支持该假设，同时也不能证明相反的假设成立。";
}

export function explain(record) {
  if (!record || record.status === "running") return "检验正在进行，全部公式计算完成后将显示结论。";
  return describe(record, primary(record));
}

export const TERMS = {
  假设: "检验前提出的可验证判断，包括观察条件、预测期和预期方向。例如：“过去 5 日跌幅较大的股票，未来 5 日跑赢同期平均。”",
  因子: "用于对股票排序的量化特征，例如过去 5 日收益率、20 日波动率。每个交易日，每只股票对应一个因子值。",
  公式: "因子的计算规则。系统在每个交易日收盘后，按同一公式计算全部股票的因子值。",
  样本内: "按时间排序较早的 60% 交易日，用于筛选公式。只有样本内各项检查全部通过，才进行样本外检验。",
  样本外: "按时间排序较晚的 40% 交易日，在筛选阶段不使用，用于独立复核。与样本内之间留有间隔，避免收益区间重叠。",
  RankIC: "排名信息系数，即同一交易日因子值排名与后续收益率排名的斯皮尔曼相关系数，取值为 −1 至 1。正值表示因子值较高的股票后续收益排名倾向于靠前，负值则相反。RankIC 不是收益率。",
  ICIR: "信息系数的稳定性指标，等于每日 RankIC 的均值除以标准差。绝对值越大，说明因子的排序能力越稳定。",
  "p 值": "在因子无效的前提下，得到当前结果或更极端结果的概率。p 值越小，结果由偶然因素造成的可能性越低。它不表示假设为真的概率，也不表示盈利概率。",
  多重检验: "在同一份数据上检验多个公式。尝试次数越多，至少出现一次偶然显著的概率越高，因此需要相应收紧 p 值门槛。",
  过拟合: "公式过度贴合历史数据中的随机波动，在新数据上表现明显下降。常见原因是反复调整参数或条件过多。",
  幸存者偏差: "样本仅包含至今仍在交易的股票，遗漏了已退市的股票，导致历史表现被高估。",
  前复权: "以最新价格为基准，按分红、送股等事件的影响调整历史价格，使价格序列连续可比。",
  停牌: "股票在一段时间内暂停交易。停牌期间不产生成交，行情软件显示的通常为停牌前价格。",
  标的: "参与检验的交易品种，例如一只股票或一种加密货币。",
  增量: "组合条件相对于单个条件的额外信息。剔除单个条件已解释的部分后，若剩余部分仍然显著，则认为组合有增量。",
  泄漏: "计算因子时使用了当时尚未公开的数据，例如用次日收盘价计算当日因子值。存在泄漏的检验结果无效。",
  预热: "计算滚动指标所需的初始区间。例如，计算 20 日均值时，前期数据不足，相应交易日不产生因子值。",
  覆盖率: "实际得到有效因子值的比例。覆盖率过低时，结果不具有代表性。",
  中性化: "剔除因子中可由行业或市值解释的部分。每日用因子排名对行业和对数市值作横截面回归，以残差作为新的因子值。",
  等权基准: "同期全部可排序标的按相同权重构成的组合，用于判断所选组的收益是否来自市场整体涨跌。",
  夏普比率: "平均收益除以收益波动，按年计算，此处无风险利率取零。数值越高，承担单位波动所获得的收益越高。",
  最大回撤: "净值从历史最高点下跌至其后最低点的最大幅度，反映持有期间可能承受的最大亏损。",
  年化超额: "所选组年化收益与等权基准年化收益之差。",
  "Fama-MacBeth": "两步回归方法：先在每个交易日对全部标的作横截面回归，再检验各日系数的均值是否显著不为零。",
  交易成本: "买卖过程中产生的费用，包括佣金、税费和滑点（成交价与参考价之间的偏差）。换手率越高，累计成本越大。",
};

const termPattern = new RegExp(
  Object.keys(TERMS).filter((word) => word !== "p 值").join("|") + "|p\\s*值|\\bp(?=\\s*[=≤<>])", "g",
);
let openTip;

function showTip(button, help) {
  if (openTip?.button === button) return;
  openTip?.close();
  const tip = el("div", { class: "explain-tip", role: "tooltip", id: "explain-tooltip" },
    el("strong", {}, button.textContent === "p" ? "p 值" : button.textContent), help);
  const controller = new AbortController();
  const { signal } = controller;
  function close() {
    controller.abort();
    observer.disconnect();
    button.removeAttribute("aria-describedby");
    tip.remove();
    openTip = undefined;
  }
  function place() {
    const rect = button.getBoundingClientRect();
    const width = document.documentElement.clientWidth;
    const height = document.documentElement.clientHeight;
    const w = tip.offsetWidth, h = tip.offsetHeight;
    const clamp = (v, max) => Math.max(10, Math.min(max - 10, v));
    const x = clamp(rect.left + (rect.width - w) / 2, width - w);
    const y = clamp(rect.top + (rect.height - h) / 2, height - h);
    const positions = [[x, rect.bottom + 10], [x, rect.top - h - 10],
      [rect.right + 10, y], [rect.left - w - 10, y]].filter(([l, t]) =>
      l >= 10 && t >= 10 && l + w <= width - 10 && t + h <= height - 10);
    // Prefer a clear area. The noninteractive tooltip also lets pointer events through.
    const controls = [...(modal || document).querySelectorAll("button:not(.explain-term), input, select, textarea, a[href], summary, [role=button]")]
      .map((item) => item.getBoundingClientRect()).filter((r) => r.width && r.height);
    const clear = ([l, t]) => !controls.some((r) => r.top < t + h && r.bottom > t && r.left < l + w && r.right > l);
    const [left, top] = positions.find(clear) || positions[0] || [x, clamp(rect.bottom + 10, height - h)];
    tip.style.left = left + "px";
    tip.style.top = top + "px";
  }
  const observer = new MutationObserver(() => {
    if (!button.isConnected) close();
  });
  const modal = button.closest("dialog[open]");
  (modal || document.body).append(tip);
  openTip = { button, close, pinned: false };
  button.setAttribute("aria-describedby", tip.id);
  place();
  observer.observe(document.body, { childList: true, subtree: true });
  modal?.addEventListener("close", close, { signal });
  window.addEventListener("resize", place, { signal });
  window.addEventListener("scroll", close, { signal, capture: true });
  document.addEventListener("pointerdown", (event) => {
    if (!button.contains(event.target) && !tip.contains(event.target)) close();
  }, { signal, capture: true });
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") {
      event.preventDefault();
      event.stopPropagation();
      close();
    }
  }, { signal, capture: true });
}

function termButton(word) {
  const help = TERMS[word.startsWith("p") ? "p 值" : word];
  const button = el("button", {
    type: "button", class: "explain-term",
    onpointerenter(event) {
      if (event.pointerType === "mouse" && !openTip?.pinned) showTip(button, help);
    },
    onpointerleave() {
      if (openTip?.button === button && !openTip.pinned && !button.matches(":focus-visible")) openTip.close();
    },
    onfocus() { showTip(button, help); },
    onblur() { if (openTip?.button === button) openTip.close(); },
    onclick(event) {
      event.stopPropagation();
      showTip(button, help);
      if (openTip.pinned) openTip.close();
      else openTip.pinned = true;
    },
  }, word);
  return button;
}

// Preserve listeners, form values and SVGs. A second pass only touches newly rendered text.
export function annotate(root) {
  if (!root) return;
  const skip = "a, button, label, summary, input, select, textarea, option, code, pre, kbd, svg, script, style, .mono, .sr, .explain-tip, [data-no-gloss], [contenteditable], [role=button], [aria-hidden=true]";
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
  const nodes = [];
  while (walker.nextNode()) {
    const node = walker.currentNode;
    if (node.data.trim() && !node.parentElement?.closest(skip)) nodes.push(node);
  }
  for (const node of nodes) {
    const parts = [];
    let end = 0;
    for (const match of node.data.matchAll(termPattern)) {
      parts.push(node.data.slice(end, match.index), termButton(match[0]));
      end = match.index + match[0].length;
    }
    if (parts.length) node.replaceWith(...parts, node.data.slice(end));
  }
}

const SITE = "https://biyihan2005.github.io/AlphaLens/";
const NOTICE = "仅供研究学习，历史结果不代表未来表现，不构成投资建议。";
const STATUS = {
  passed: "通过检验", failed: "未通过", insufficient: "样本不足", illegal: "公式不合法",
  compute_failed: "无法计算", pending: "等待检验", error: "检验未完成", control: "对照项",
};

function sourceLine(record) {
  const data = record.dataset ?? {};
  const kind = { synthetic: "合成数据练习", user: "自带数据", public: "历史行情", api: "历史行情" };
  const stored = record.stored || /^(demo-|real-|cn-)/.test(record.run_id) || record.runtime?.includes("预计算");
  return [
    stored && "预计算示例", data.kind === "public" && data.name || kind[data.kind] || "历史数据",
    data.start && data.end && `${data.start} 至 ${data.end}`,
    record.spec?.horizon && `预测期 ${span(record.spec)}`,
  ].filter(Boolean).join("  ·  ");
}

function sourceNote(record) {
  return record.dataset?.id?.startsWith("cn30") ? "数据节选自 zcxi/suju（CC BY 4.0）。样本为事后选取，复权口径未说明。" : "";
}

function measurements(row) {
  const value = (sample) => Number.isFinite(sample?.rank_ic) ? signed(sample.rank_ic) : "无有效值";
  return [
    ["样本内 RankIC", row.in_sample ? value(row.in_sample) : "未计算"],
    ["样本外 RankIC", row.out_sample ? value(row.out_sample) : "未进行"],
  ];
}

// Build a clean print document from the saved experiment, never from live form controls.
function reportPage(record) {
  return el("article", { class: "explain-print", "data-no-gloss": true },
    el("div", { class: "explain-mast" },
      el("strong", {}, "Alpha", el("span", {}, "Lens")), " /   检验报告"),
    el("h1", {}, record.question),
    el("p", {}, sourceLine(record)),
    sourceNote(record) && el("p", {}, sourceNote(record)),
    el("p", { class: "explain-lead" }, explain(record)),
    record.results.map((row) => el("section", {},
      el("h2", {}, row.title, "  ·  ", STATUS[row.status]),
      el("code", {}, row.formula),
      el("p", {}, describe(record, row)),
      el("p", { class: "explain-metrics" }, measurements(row).map(([label, value]) =>
        el("span", {}, label, "   ", el("b", {}, value)))),
      row.checks?.length ? el("table", {},
        el("thead", {}, el("tr", {}, ["检查", "结果", "实际", "要求"].map((label) => el("th", {}, label)))),
        el("tbody", {}, row.checks.map((c) => el("tr", {},
          el("td", {}, c.label), el("td", {}, c.passed ? "通过" : "未通过"),
          el("td", {}, c.value), el("td", {}, c.need))))) : null)),
    el("p", {}, "RankIC 衡量因子值与后续收益的排名相关性，正负号表示方向，不是收益率。"),
    el("p", {}, NOTICE, "  ", el("span", { class: "explain-site" }, SITE)));
}

function printReport(record) {
  const page = reportPage(record);
  function clear() {
    page.remove();
    document.body.classList.remove("explain-printing");
    window.removeEventListener("afterprint", clear);
  }
  document.body.append(page);
  document.body.classList.add("explain-printing");
  window.addEventListener("afterprint", clear);
  try {
    window.print();
  } catch (error) {
    clear();
    throw error;
  }
}

// Measure each line before allocating the canvas so long questions and formulas expand vertically.
function shareCard(record, row) {
  const canvas = el("canvas");
  const ctx = canvas.getContext("2d");
  const ink = "#111111", muted = "#626262", blue = "#4361ee", line = "#d7d7d7";
  const font = (size, weight = 400) => `${weight} ${size}px Inter, "PingFang SC", "Microsoft YaHei", sans-serif`;
  const formula = '30px ui-monospace, "SF Mono", monospace';
  const width = 1080, margin = 72;
  const commands = [];
  let y = 56;
  function text(value, color, face, lineHeight) {
    ctx.font = face;
    let line = "";
    function add() {
      commands.push({ line, color, face, x: margin, y });
      line = "";
      y += lineHeight;
    }
    for (const char of String(value ?? "")) {
      if (char === "\n") { add(); continue; }
      if (line && ctx.measureText(line + char).width > width - 2 * margin) add();
      line += char;
    }
    if (line) add();
  }
  const face = font(48, 700);
  ctx.font = face;
  const split = margin + ctx.measureText("Alpha").width;
  commands.push({ line: "Alpha", color: ink, face, x: margin, y });
  commands.push({ line: "Lens", color: blue, face, x: split, y });
  const caption = "/    检验记录";
  ctx.font = font(28);
  commands.push({ line: caption, color: muted, face: ctx.font, x: width - margin - ctx.measureText(caption).width, y: y + 18 });
  const rules = [y + 90];
  y += 132;
  text(record.question, ink, font(64, 700), 88);
  y += 18;
  text(sourceLine(record), muted, font(26), 40);
  y += 24;
  rules.push(y);
  y += 40;
  text(STATUS[row.status] || "检验结果", ink, font(42, 700), 74);
  text(describe(record, row), ink, font(35), 57);
  y += 32;
  text(`检验公式   /   ${row.title}`, muted, font(28, 500), 48);
  text(row.formula, ink, formula, 46);
  y += 30;
  rules.push(y);
  y += 36;
  const metricsY = y;
  y += 144;
  rules.push(y);
  y += 36;
  text("RankIC 表示排名关系，不是收益率。", muted, font(26), 44);
  text(sourceNote(record), muted, font(26), 44);
  text(NOTICE, muted, font(26), 44);
  y += 10;
  text(SITE, blue, font(27, 500), 44);
  canvas.width = width;
  canvas.height = y + 38;
  function rect(x, top, w, h, color) {
    ctx.fillStyle = color;
    ctx.fillRect(x, top, w, h);
  }
  rect(0, 0, width, canvas.height, "#ffffff");
  for (const top of rules) rect(margin, top, width - margin * 2, 2, line);
  rect(width / 2, metricsY, 2, 108, line);
  measurements(row).forEach(([label, value], index) => {
    const x = index ? width / 2 + 44 : margin;
    commands.push({ line: label, color: muted, face: font(28), x, y: metricsY });
    commands.push({ line: value, color: ink, face: font(50, 700), x, y: metricsY + 48 });
  });
  ctx.textBaseline = "top";
  for (const cmd of commands) {
    ctx.fillStyle = cmd.color;
    ctx.font = cmd.face;
    ctx.fillText(cmd.line, cmd.x, cmd.y);
  }
  return new Promise((resolve, reject) => canvas.toBlob((blob) => {
    if (!blob) return reject(new Error("PNG"));
    resolve(blob);
  }, "image/png"));
}

export function exportTools(record, selectedName) {
  const row = primary(record, selectedName);
  const status = el("span", { class: "explain-feedback", role: "status" });
  const tools = el("div", { class: "explain-tools", "data-no-gloss": true });
  function notify(format) {
    tools.dispatchEvent(new CustomEvent("alphalens:export", { bubbles: true, detail: { format } }));
  }
  const print = el("button", {
    type: "button",
    onclick() {
      try {
        printReport(record);
        notify("print");
      } catch {
        status.textContent = "无法打开打印窗口，请允许浏览器打印后重试。";
      }
    },
  }, "打印 / 存为 PDF");
  const image = el("button", {
    type: "button", disabled: !row,
    async onclick() {
      image.disabled = true;
      status.textContent = "正在生成分享卡…";
      try {
        const url = URL.createObjectURL(await shareCard(record, row));
        const link = el("a", { href: url, download: "AlphaLens.png" });
        setTimeout(() => URL.revokeObjectURL(url), 30000);
        link.click();
        status.textContent = "已生成分享卡，分享前请确认假设与公式可以公开。";
        notify("png");
      } catch {
        status.textContent = "生成分享卡失败，请尝试打印或下载 Markdown。";
      } finally {
        image.disabled = false;
      }
    },
  }, "下载 PNG 分享卡");
  tools.append(print, image, status);
  return tools;
}
