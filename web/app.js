import { groupChart, lineChart } from "./charts.js";
import { $, el, percent, signed, tag } from "./dom.js";
import { transport } from "./transport.js";

const STATUS = {
  passed: ["ok", "通过"], failed: ["bad", "未通过"], insufficient: ["warn", "证据不足"], illegal: ["bad", "公式不合法"],
  compute_failed: ["bad", "无法计算"], control: ["none", "对照"], pending: ["wait", "等待"],
};
const GATE = { ok: ["ok", "通过"], bad: ["bad", "未通过"], open: ["none", "只测量"], none: ["none", "未到"] };
const OUTCOME = { higher: "跑赢", lower: "跑输" };
const state = { status: null, plan: null, request: null, run: null, selected: null, marked: new Set(), runs: [], busy: false };

// ---------- shared ----------
async function call(method, params) {
  try {
    return await transport.call(method, params);
  } catch (error) {
    console.error(error);
    return { error: "没有连上计算引擎。请确认本机服务仍在运行，然后重试。" };
  }
}

function complain(message) {
  $("ask-error").textContent = message || "";
  $("ask-error").hidden = !message;
  if (message) $("ask-error").scrollIntoView({ block: "nearest" });
}

async function busy(button, label, work) {
  if (state.busy) return;
  state.busy = true;
  const before = button.textContent;
  button.textContent = label;
  button.disabled = true;
  try { await work(); } finally {
    state.busy = false;
    button.textContent = before;
    button.disabled = false;
  }
}

function table(head, rows, attributes = {}) {
  return el("div", { class: "scroll" }, el("table", attributes,
    el("thead", {}, el("tr", {}, head.map((h) => el("th", { scope: "col", class: h.num && "num" }, h.text ?? h)))),
    el("tbody", {}, rows)));
}

function openDialog(title, ...content) {
  $("dialog").replaceChildren(
    el("div", { class: "section-head" }, el("h2", { id: "dialog-title" }, title), el("button", { onclick: () => $("dialog").close() }, "关闭")), ...content);
  $("dialog").showModal();
}

// ---------- 1. question ----------
function setupAsk() {
  const { examples, datasets, sources } = state.status;
  $("examples").replaceChildren(...examples.map((e) => el("button", {
    type: "button", onclick: () => { $("question").value = e.question; $("dataset").value = e.dataset; describeChoice(); },
  }, e.question)));
  $("dataset").replaceChildren(...datasets.map((d) => el("option", { value: d.id }, d.name)));
  $("source").replaceChildren(...sources.map((s) => el("option", { value: s.id }, s.label)));
  $("dataset").onchange = $("source").onchange = describeChoice;
  if (!$("question").value) $("question").value = examples[0].question;
  describeChoice();
  $("ask-form").onsubmit = (event) => { event.preventDefault(); submitQuestion(event.submitter || event.target.querySelector(".primary")); };
  setupVoice();
  drawModel();
  $("from-chart").ontoggle = () => { if ($("from-chart").open) drawPicker(); };
  $("csv").onchange = importCsv;
}

function describeChoice() {
  const data = state.status.datasets.find((d) => d.id === $("dataset").value);
  const source = state.status.sources.find((s) => s.id === $("source").value);
  $("ask-note").textContent = `${data.about}${data.caution} 候选来源：${source.about}`;
  if ($("from-chart").open) drawPicker();
}

// The key goes to the engine's memory and nowhere else. The field is cleared as soon as it is read.
function drawModel() {
  const box = $("model-box"), linked = state.status.sources.find((s) => s.id === "llm");
  const update = (reply) => {
    if (reply.error) return complain(reply.error);
    complain("");
    state.status = reply;
    const dataset = $("dataset").value;
    setupAsk();
    if ([...$("dataset").options].some((o) => o.value === dataset)) $("dataset").value = dataset;
    if (reply.sources.some((s) => s.id === "llm")) $("source").value = "llm";
    describeChoice();
  };
  if (linked) {
    return box.replaceChildren(el("p", {}, `已连接${linked.label}。`), el("p", { class: "note" }, "Key 只在内存里，刷新页面或关闭本机服务后需要重新填写。"),
      el("button", { type: "button", onclick: async () => update(await call("disconnect_model")) }, "断开并清除 Key"));
  }
  const provider = el("select", { onchange: () => { model.value = state.status.providers.find((p) => p.id === provider.value).model; } }, state.status.providers.map((p) => el("option", { value: p.id }, p.label)));
  const model = el("input", { type: "text", value: state.status.providers[0].model, placeholder: "服务商文档中的模型名称", autocomplete: "off", spellcheck: "false" });
  const key = el("input", { type: "password", autocomplete: "off", placeholder: "只发给所选服务商" });
  const go = el("button", { type: "button", onclick: () => busy(go, "连接中…", async () => {
    const api_key = key.value.trim();
    if (!api_key || !model.value.trim()) return complain("请填写模型名称和你自己的 API Key。");
    key.value = "";
    update(await call("connect_model", { provider: provider.value, model: model.value.trim(), api_key }));
  }) }, "连接");
  box.replaceChildren(el("p", { class: "note" }, "本站不提供公用 Key。费用由你的账户承担；问题、假设、公式和失败原因会发给所选服务商，行情数据不会。"),
    el("div", { class: "picker-row model-row" }, el("label", {}, "服务商", provider), el("label", {}, "模型", model), el("label", {}, "API Key", key), go));
}

function setupVoice() {
  const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!Recognition) return;
  const button = $("voice");
  button.hidden = false;
  button.title = "由浏览器自带的语音识别完成。部分浏览器会把录音发送给其厂商处理。";
  let active = null;
  button.onclick = () => {
    if (active) return active.stop();
    active = new Recognition();
    active.lang = "zh-CN";
    active.onresult = (event) => { $("question").value = event.results[0][0].transcript; };
    active.onerror = (event) => complain(event.error === "not-allowed" ? "没有麦克风权限。可以在浏览器设置中允许，或直接打字。" : "没有识别到语音，请重试或直接打字。");
    active.onend = () => { active = null; button.textContent = "语音输入"; };
    button.textContent = "停止录音";
    complain("");
    active.start();
  };
}

async function importCsv(event) {
  const file = event.target.files[0];
  if (!file) return;
  complain("");
  const reply = await call("upload", { csv: await file.text(), name: file.name.slice(0, 80) });
  event.target.value = "";
  if (reply.error) return complain(reply.error);
  state.status = await call("status");
  if (!state.status.datasets.some((d) => d.id === "user")) state.status.datasets.unshift(reply);
  setupAsk();
  $("dataset").value = "user";
  describeChoice();
}

async function drawPicker(asset) {
  const box = $("chart-picker"), dataset = $("dataset").value;
  const info = await call("dataset", { dataset });
  const bars = info.error ? info : await call("bars", { dataset, asset });
  if (bars.error) return box.replaceChildren(el("p", { class: "note" }, bars.error));
  if (dataset !== $("dataset").value) return;
  const output = el("div");
  const start = el("input", { type: "date", min: bars.dates[0], max: bars.dates.at(-1) }), end = el("input", { type: "date", min: bars.dates[0], max: bars.dates.at(-1) });
  const read = async (a, b) => {
    start.value = a; end.value = b;
    const reply = await call("selection", { dataset, asset: bars.asset, start: a, end: b });
    output.replaceChildren(reply.error ? el("p", { class: "note" }, reply.error) : el("div", { class: "facts" },
      el("ul", {}, reply.facts.map((f) => el("li", {}, f))), el("p", {}, el("strong", {}, reply.question)), el("p", { class: "note" }, reply.note),
      el("button", { type: "button", onclick: () => { $("question").value = reply.question; $("question").focus(); } }, "用作研究问题")));
  };
  const typed = () => { if (start.value && end.value) read(start.value, end.value); };
  start.onchange = end.onchange = typed;
  const picker = el("select", { onchange: (e) => drawPicker(e.target.value) }, info.asset_names.map((name) => el("option", { value: name, selected: name === bars.asset }, name)));
  const chart = (key, height, format, caption) => el("figure", {}, el("figcaption", {}, caption), lineChart({
    dates: bars.dates, values: bars[key], height, format, zero: key === "volume", label: `${bars.asset} ${caption}`, onSelect: read,
    tip: (i) => [bars.dates[i], `收盘 ${bars.close[i]?.toFixed(2) ?? "—"}`, `成交量 ${compact(bars.volume[i])}`],
  }));
  box.replaceChildren(
    el("p", { class: "note" }, "在图上按住拖动，或直接填写起止日期。"),
    el("div", { class: "picker-row" }, el("label", {}, "标的", picker), el("label", {}, "开始", start), el("label", {}, "结束", end)),
    chart("close", 180, (v) => v.toFixed(0), "收盘价"), chart("volume", 110, compact, "成交量"), output);
}

const compact = (v) => (v === null || v === undefined ? "—" : v >= 1e8 ? `${(v / 1e8).toFixed(1)}亿` : v >= 1e4 ? `${Math.round(v / 1e4)}万` : String(Math.round(v)));

async function submitQuestion(button) {
  await busy(button, transport.mode === "snapshot" ? "正在启动引擎…" : "正在理解…", () => requestPlan({
    question: $("question").value.trim(), dataset: $("dataset").value, mode: $("source").value, answers: {},
  }));
}

// ---------- 2. plan ----------
async function requestPlan(request, { scroll = true } = {}) {
  complain("");
  if (!request.question) return complain("请先写下一个研究问题。");
  const plan = await call("plan", request);
  if (plan.error) return complain(plan.error);
  Object.assign(state, { plan, request });
  drawPlan();
  if (scroll) $("plan").scrollIntoView({ behavior: "smooth", block: "start" });
}

function drawPlan() {
  const { plan, request } = state;
  const ready = plan.status === "ready";
  const data = state.status.datasets.find((d) => d.id === plan.dataset);
  const answer = (key, value) => requestPlan({ ...request, answers: { ...Object.fromEntries(plan.choices.filter((c) => c.selected !== null).map((c) => [c.key, c.selected])), [key]: value } }, { scroll: false });

  const choices = plan.choices.map((c) => el("fieldset", { class: c.selected === null && "missing" }, el("legend", {}, c.question),
    el("div", { class: "segments" }, c.options.map((o) => el("label", {},
      el("input", { type: "radio", name: c.key, value: o.value, checked: String(o.value) === String(c.selected), onchange: () => answer(c.key, o.value) }), el("span", {}, o.label)))),
    el("p", { class: "note" }, c.why)));

  const formulas = plan.candidates.map((c, i) => el("div", { class: "formula" },
    el("div", {}, el("strong", {}, c.title), el("p", {}, c.logic)),
    el("div", {}, c.role === "control" ? tag("none", "对照") : c.validation.ok ? tag("ok", "公式合法") : tag("bad", "不合法"),
      c.role !== "control" && plan.candidates.length > 1 ? el("div", {}, el("button", { class: "link note", onclick: () => { plan.candidates.splice(i, 1); drawPlan(); } }, "移除")) : null),
    el("code", { class: "mono" }, c.formula),
    c.validation.ok ? null : el("p", { class: "why bad" }, c.validation.error)));

  const own = el("input", { type: "text", class: "mono", placeholder: "rank(ts_mean(volume, 5) / ts_mean(volume, 20))", "aria-label": "自定义公式" });
  const verdict = el("div", { class: "note", role: "status" });
  const addOwn = async () => {
    if (!own.value.trim()) return;
    const check = await call("validate", { formula: own.value });
    if (check.error && check.ok === undefined || !check.ok) return verdict.replaceChildren(tag("bad", check.error));
    plan.candidates.push({ name: `own_${plan.candidates.length + 1}`, title: "自定义公式", formula: own.value.trim(), logic: "由你添加。", role: "candidate", controls: {}, source: "用户填写", validation: check });
    drawPlan();
  };
  const operators = el("details", {}, el("summary", {}, `可用的字段和算子（${state.status.operators.length} 个算子）`),
    table(["算子", "作用"], state.status.operators.map((o) => el("tr", {}, el("td", {}, el("code", {}, o.signature)), el("td", {}, o.about)))));

  const go = el("button", { class: "primary", disabled: !ready || !plan.candidates.some((c) => c.role !== "control"), onclick: () => busy(go, "正在检验…", startRun) }, "确认方案，开始检验");
  $("plan").replaceChildren(...[
    el("div", { class: "section-head" }, el("h2", { id: "plan-title" }, "确认研究方案"), el("span", { class: "note" }, `${data?.name ?? plan.dataset} · ${plan.source}`)),
    ready ? el("div", {}, el("p", { class: "statement" }, plan.hypothesis.statement),
      el("dl", { class: "pairs" }, el("dt", {}, "可能的机制"), el("dd", {}, plan.hypothesis.mechanism), el("dt", {}, "怎样算不支持"), el("dd", {}, plan.hypothesis.falsify)))
      : el("p", { class: "statement" }, "问题里没有说清预期方向。请先选定，再看公式。"),
    ...plan.notes.map((n) => el("p", { class: "hint" }, n)),
    el("div", { class: "block choices" }, choices),
    ready ? el("div", { class: "block" }, el("h3", {}, "将要检验的公式"), formulas,
      el("div", { class: "add" }, own, el("button", { type: "button", onclick: addOwn }, "加入公式")), verdict, operators) : null,
    ready && plan.related.length ? el("div", { class: "block" }, el("h3", {}, "以前做过的类似实验"), el("ul", { class: "next" }, plan.related.map((r) => el("li", {},
      el("p", {}, el("code", {}, r.formula), el("br"), r.reason), el("button", { class: "link", onclick: () => openRun(r.run_id) }, STATUS[r.status][1]))))) : null,
    ready ? el("div", { class: "actions" }, go, el("span", { class: "note" }, plan.tried ? `这份数据上已试过 ${plan.tried} 个公式。试得越多，显著性门槛越严。` : "方向和参数确认后写入记录，看到结果后不能再改。")) : null,
  ].filter(Boolean));
  $("plan").hidden = false;
}

// ---------- 3. run ----------
async function startRun() {
  let record = await call("start", { plan: state.plan });
  if (record.error) return complain(record.error);
  state.selected = null;
  state.run = record;
  drawRun();
  $("result").scrollIntoView({ behavior: "smooth", block: "start" });
  while (record.status === "running") {
    record = await call("step", { run_id: record.run_id });
    if (record.error) return complain(record.error);
    state.run = record;
    drawRun();
    await new Promise(requestAnimationFrame);
  }
  location.hash = record.run_id;
  await loadHistory();
}

async function openRun(id) {
  const record = await call("get", { run_id: id });
  if (record.error) return complain(record.error);
  state.run = record;
  state.selected = null;
  if (location.hash.slice(1) !== id) history.replaceState(null, "", `#${id}`);
  drawRun();
  drawHistory();
  $("result").scrollIntoView({ behavior: "smooth", block: "start" });
}

function drawRun() {
  const run = state.run, done = run.status === "done";
  const measured = run.results.filter((r) => r.in_sample);
  state.selected ??= (measured.find((r) => r.status === "passed") || measured.find((r) => r.role === "candidate") || run.results[0]).name;
  const finished = run.results.filter((r) => r.status !== "pending").length;
  const banner = done
    ? el("div", { class: `verdict ${run.conclusion.level}` }, el("h2", { id: "result-title" }, run.conclusion.title), el("p", {}, run.conclusion.text))
    : el("div", { class: "verdict", role: "status" }, el("h2", { id: "result-title" }, `正在检验 ${finished} / ${run.results.length}`), el("p", {}, run.status === "running" ? "逐个公式执行，结果会依次出现。" : "这轮实验没有完成。"));

  const rows = run.results.map((r) => el("tr", { "aria-selected": String(r.name === state.selected), onclick: () => { state.selected = r.name; drawRun(); } },
    el("td", {}, el("button", { class: "link" }, r.title), r.reused_from ? el("span", { class: "because" }, `直接取自实验 #${r.reused_from}`) : null),
    ...(r.stages || ["", "", "", ""].map(() => ({ state: "wait" }))).map((s, i) => el("td", { "data-label": ["合法", "可计算、无泄漏", "样本内", "样本外"][i] }, s.state === "wait" ? tag("wait", "等待") : tag(...GATE[s.state]))),
    el("td", {}, tag(...STATUS[r.status]), r.reason && r.role !== "control" ? el("span", { class: "because" }, r.reason) : null)));

  const pick = run.results.find((r) => r.name === state.selected);
  $("result").replaceChildren(...[
    banner,
    el("p", { class: "meta" }, el("span", {}, run.question), el("span", {}, run.dataset.name), el("span", {}, `预期${OUTCOME[run.answers.outcome]}，${run.spec.horizon} 日`),
      el("span", {}, `累计尝试 ${run.trials} 个公式`), el("span", {}, `候选来源：${run.source}`), run.stored ? el("span", {}, "预计算示例，构建网站时由同一引擎生成") : null),
    el("div", { class: "block" }, el("h3", {}, "每个公式停在哪一步"),
      table(["公式", "合法", "可计算、无泄漏", "样本内", "样本外", "结果与原因"], rows, { class: "gates" })),
    pick?.in_sample ? drawDetail(run, pick) : pick?.status === "illegal" || pick?.status === "compute_failed"
      ? el("div", { class: "block" }, el("h3", {}, pick.title), el("p", { class: "mono" }, pick.formula), el("p", { class: "bad" }, pick.reason)) : null,
    done && run.suggestions.length ? el("div", { class: "block" }, el("h3", {}, "下一步可以试什么"), el("ul", { class: "next" }, run.suggestions.map(drawSuggestion)), askModel(run)) : null,
    done ? el("div", { class: "actions" },
      el("button", { onclick: () => showReport(run.run_id) }, "查看并导出报告"),
      el("button", { onclick: () => reuse(run) }, "修改后重新检验")) : null,
    el("details", {}, el("summary", {}, "数据检查与运行信息"), drawProvenance(run)),
  ].filter(Boolean));
  $("result").hidden = false;
}

function drawDetail(run, r) {
  const inside = r.in_sample, outside = r.out_sample, spec = run.spec;
  const both = (key, format) => el("dd", {}, format(inside[key]), el("small", {}, outside ? `样本外 ${format(outside[key])}` : "样本外未打开"));
  let sum = 0;
  const daily = run.dates.map((_, i) => r.daily_rank_ic[i] ?? null);
  const last = daily.reduce((found, v, i) => (v === null ? found : i), 0);
  const cumulative = daily.map((v, i) => (i > last ? null : (sum += v ?? 0)));
  const answer = el("div");
  const boundary = Math.floor(run.dates.length * spec.in_sample);
  const expected = r.direction > 0 ? "上升" : "下降";
  const chart = lineChart({
    dates: run.dates, values: cumulative, zero: true, format: (v) => v.toFixed(Math.abs(v) >= 10 || v === 0 ? 0 : 1), label: `${r.title} 累计 RankIC`,
    split: { index: boundary, text: outside ? "此后为样本外" : "样本外未打开" },
    tip: (i) => [run.dates[i], `累计 ${signed(cumulative[i], 2)}`, `当日 RankIC ${signed(daily[i], 3)}`],
    onSelect: async (start, end) => {
      const reply = await call("window", { run_id: run.run_id, name: r.name, start, end });
      answer.replaceChildren(el("div", { class: "facts" }, reply.error ? el("p", {}, reply.error) : [el("ul", {}, reply.facts.map((f) => el("li", {}, f))), el("p", { class: "note" }, reply.note)]));
    },
  });
  const series = [{ name: "样本内", mark: "b1", values: inside.group_excess }, ...(outside ? [{ name: "样本外", mark: "b2", values: outside.group_excess }] : [])];
  return el("div", { class: "block" },
    el("div", { class: "section-head" }, el("div", {}, el("h3", {}, r.title), el("p", { class: "note" }, r.logic)), tag(...STATUS[r.status])),
    el("p", { class: "mono" }, r.formula),
    el("dl", { class: "stats block" },
      el("div", {}, el("dt", {}, "RankIC"), both("rank_ic", (v) => signed(v, 3))),
      el("div", {}, el("dt", {}, "IC"), both("ic", (v) => signed(v, 3))),
      el("div", {}, el("dt", {}, "ICIR"), both("icir", (v) => signed(v, 2))),
      el("div", {}, el("dt", {}, "t 值（已调整重叠）"), both("t", (v) => signed(v, 2))),
      el("div", {}, el("dt", {}, "方向正确的天数"), both("hit_rate", (v) => percent(v))),
      el("div", {}, el("dt", {}, "覆盖率"), el("dd", {}, percent(r.coverage), el("small", {}, `最高组每日更换 ${percent(r.turnover)}`)))),
    el("div", { class: "charts block" },
      el("figure", {}, el("figcaption", {}, "累计 RankIC", el("small", {}, `假设成立时应持续${expected}。拖选一段可查看当时的情况。`)), chart, answer),
      el("figure", {}, el("figcaption", {}, "按因子值分组后的平均涨跌", el("small", {}, `${spec.horizon} 日，相对全体平均。不是策略收益。`)), groupChart({ series, label: `${r.title} 分组结果` }),
        series.length > 1 ? el("div", { class: "legend" }, el("span", {}, el("i", { class: "k1" }), "样本内"), el("span", {}, el("i", { class: "k2" }), "样本外")) : el("p", { class: "note" }, "仅样本内"))),
    r.checks?.length ? el("div", { class: "block" }, el("h3", {}, "逐项检查"), table(["检查", "结果", "实际", "要求"], r.checks.map((c) => el("tr", {},
      el("td", {}, c.label), el("td", {}, tag(c.passed ? "ok" : "bad", c.passed ? "通过" : "不通过")), el("td", {}, c.value), el("td", {}, c.need))))) : null,
    el("details", {}, el("summary", {}, "字段、算子与分组数字"),
      el("dl", { class: "pairs" }, el("dt", {}, "使用字段"), el("dd", {}, r.validation.used_variables.join("、")), el("dt", {}, "使用算子"), el("dd", {}, r.validation.used_operators.join("、") || "无"),
        el("dt", {}, "防泄漏测试"), el("dd", {}, `改动 ${r.leakage_cut} 之后的全部数据，之前的因子值没有变化。`), el("dt", {}, "预热"), el("dd", {}, `前 ${r.warmup_days} 日没有因子值`)),
      table(["区间", ...inside.group_excess.map((_, i) => ({ text: `第 ${i + 1} 组`, num: true }))], series.map((s) => el("tr", {}, el("td", {}, s.name), s.values.map((v) => el("td", { class: "num" }, `${signed(v * 100, 2)}%`)))))));
}

function drawProvenance(run) {
  const marks = { pass: ["ok", "通过"], warn: ["warn", "提醒"], fail: ["bad", "不通过"] };
  return el("div", {},
    el("p", { class: "note" }, `${run.dataset.about} ${run.dataset.caution}`),
    table(["数据检查", "结果", "说明"], run.dataset.checks.map((c) => el("tr", {}, el("td", {}, c.label), el("td", {}, tag(...marks[c.status])), el("td", {}, c.detail)))),
    el("dl", { class: "pairs" }, ...[["实验编号", run.run_id], ["时间（UTC）", run.created_at.slice(0, 16).replace("T", " ")], ["数据指纹", run.dataset.fingerprint], ["引擎版本", run.engine], ["计算位置", run.runtime],
      ["上一轮", run.parent_run_id], ["来源", run.dataset.source]].filter(([, v]) => v).flatMap(([k, v]) => [el("dt", {}, k), el("dd", {}, v)])));
}

function askModel(run) {
  if (run.stored || !state.status.sources.some((s) => s.id === "llm")) return null;
  const button = el("button", { onclick: () => busy(button, "模型正在看失败原因…", async () => {
    const reply = await call("next", { run_id: run.run_id, ask_model: true });
    if (reply.error) return complain(reply.error);
    state.run = { ...run, suggestions: reply.suggestions };
    drawRun();
  }) }, "让模型再提几条建议");
  return button;
}

function drawSuggestion(s) {
  const action = s.patch && el("button", { onclick: () => busy(action, "准备中…", () => requestPlan({
    question: state.run.question, dataset: state.run.dataset.id, mode: "rules", answers: state.run.answers, ...s.patch, parent_run_id: state.run.run_id,
  })) }, "按此准备下一轮");
  return el("li", {}, el("div", {}, el("strong", {}, s.title), el("p", {}, s.why)), action || el("span"));
}

function reuse(run) {
  $("question").value = run.question;
  if ([...$("dataset").options].some((o) => o.value === run.dataset.id)) $("dataset").value = run.dataset.id;
  if ([...$("source").options].some((o) => o.value === run.mode)) $("source").value = run.mode;
  describeChoice();
  $("ask").scrollIntoView({ behavior: "smooth" });
  $("question").focus({ preventScroll: true });
}

async function showReport(id) {
  const reply = await call("report", { run_id: id });
  if (reply.error) return complain(reply.error);
  const copy = el("button", { onclick: async () => {
    try { await navigator.clipboard.writeText(reply.markdown); copy.textContent = "已复制"; } catch { copy.textContent = "复制失败，请手动选择"; }
  } }, "复制全文");
  const save = () => {
    const link = el("a", { href: URL.createObjectURL(new Blob([reply.markdown], { type: "text/markdown" })), download: `${id}.md` });
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 1000);
  };
  openDialog("研究报告", el("p", { class: "note" }, "由实验记录直接生成，没有经过模型改写。"), el("pre", { class: "report", tabindex: 0 }, reply.markdown),
    el("div", { class: "actions" }, el("button", { class: "primary", onclick: save }, "下载 Markdown"), copy));
}

// ---------- history ----------
async function loadHistory() {
  const reply = await call("history");
  state.runs = reply.runs || [];
  drawHistory();
}

const LEVEL = { passed: ["ok", "有候选通过"], failed: ["bad", "不支持"], insufficient: ["warn", "证据不足"], none: ["none", "未评估"] };

function drawHistory() {
  $("history").replaceChildren(...(state.runs.length ? state.runs.map((r) => el("li", { class: state.run?.run_id === r.run_id && "current" },
    el("input", { type: "checkbox", "aria-label": `选择实验 ${r.run_id} 用于对比`, checked: state.marked.has(r.run_id), onchange: (e) => {
      e.target.checked ? state.marked.add(r.run_id) : state.marked.delete(r.run_id);
      if (state.marked.size > 2) state.marked.delete([...state.marked][0]);
      drawHistory();
    } }),
    el("div", {}, el("button", { class: "link", onclick: () => openRun(r.run_id) }, r.question), el("small", {}, `${r.dataset} · 预期${OUTCOME[r.answers.outcome]} · ${r.horizon} 日`),
      tag(...LEVEL[r.level]), el("small", {}, `${r.created_at.slice(5, 16).replace("T", " ")} UTC${r.parent_run_id ? " · 接续上一轮" : ""}${r.stored ? " · 预计算示例" : ""}`))))
    : [el("li", {}, el("span"), el("p", { class: "note" }, "还没有实验。用左侧的示例问题开始第一次检验。"))]));
  $("compare").disabled = state.marked.size !== 2;
}

function compareRuns() {
  const [a, b] = [...state.marked].map((id) => state.runs.find((r) => r.run_id === id));
  const lead = (r, f) => (r.lead ? f(r.lead) : "—");
  const lines = [
    ["问题", (r) => r.question], ["数据", (r) => r.dataset], ["预期方向", (r) => OUTCOME[r.answers.outcome]], ["预测期", (r) => `${r.horizon} 日`], ["回看期", (r) => (r.answers.lookback ? `${r.answers.lookback} 日` : "—")],
    ["当时累计尝试", (r) => `${r.trials} 个公式`], ["首个候选", (r) => lead(r, (l) => l.title)], ["公式", (r) => lead(r, (l) => l.formula)], ["状态", (r) => lead(r, (l) => STATUS[l.status][1])],
    ["样本内 RankIC", (r) => lead(r, (l) => signed(l.rank_ic, 3))], ["t 值", (r) => lead(r, (l) => signed(l.t, 2))], ["样本外 RankIC", (r) => lead(r, (l) => (l.out === null ? "未打开" : signed(l.out, 3)))], ["结论", (r) => r.title],
  ];
  openDialog("对比两次实验", el("p", { class: "note" }, "加粗的行有差别。两次实验的数据或预测期不同时，RankIC 不能直接比大小。"),
    table(["", a.run_id, b.run_id], lines.map(([name, read]) => el("tr", { class: read(a) !== read(b) && "differs" }, el("td", {}, name), el("td", {}, read(a)), el("td", {}, read(b))))));
}

// ---------- start ----------
await transport.connect(({ text }) => { $("runtime").textContent = text; });
state.status = await call("status");
setupAsk();
$("compare").onclick = compareRuns;
await loadHistory();
const wanted = location.hash.slice(1) || (transport.mode === "snapshot" ? state.runs[0]?.run_id : null);
if (wanted && state.runs.some((r) => r.run_id === wanted)) {
  state.run = await call("get", { run_id: wanted });
  if (!state.run.error) { drawRun(); drawHistory(); }
}
