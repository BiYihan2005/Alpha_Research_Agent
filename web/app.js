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
    type: "button", onclick: () => { $("question").value = e.question; },
  }, e.question)));
  const real = datasets.filter((d) => d.kind !== "synthetic"), made = datasets.filter((d) => d.kind === "synthetic");
  const option = (d) => el("option", { value: d.id }, d.name);
  // Real prices come first. The free source can be fetched on demand, without opening a window.
  $("dataset").replaceChildren(
    el("optgroup", { label: "真实行情" }, real.filter((d) => d.kind !== "public").map(option), datasets.some((d) => d.id === "api-binance") ? null : el("option", { value: "api-binance" }, "真实行情：30 个加密货币（免 Key，自动获取）"), real.filter((d) => d.kind === "public").map(option)),
    el("optgroup", { label: "自测用的合成市场（有标准答案）" }, made.map(option)));
  $("source").replaceChildren(...sources.map((s) => el("option", { value: s.id }, s.label)));
  $("dataset").onchange = $("source").onchange = describeChoice;
  if (!$("question").value) $("question").value = examples[0].question;
  describeChoice();
  $("ask-form").onsubmit = (event) => { event.preventDefault(); submitQuestion(event.submitter || event.target.querySelector(".primary")); };
  setupVoice();
  drawConnections();
  $("from-chart").ontoggle = () => { if ($("from-chart").open) drawPicker(); };
  $("csv").onchange = importCsv;
}

function describeChoice() {
  const data = state.status.datasets.find((d) => d.id === $("dataset").value);
  const source = state.status.sources.find((s) => s.id === $("source").value);
  $("ask-note").textContent = `${data ? `${data.about}${data.caution}` : "开始时从 Binance 公开行情获取最近 1000 天的日线，约需 1 分钟。"} 候选来源：${source.about}`;
  if ($("from-chart").open) drawPicker();
}

// ---------- connections: the user's own keys ----------
// A key goes to the engine's memory and to the chosen service, nowhere else. Fields are cleared once read.
const outside = (href, text) => el("a", { href, target: "_blank", rel: "noopener noreferrer" }, text);
const failure = () => el("p", { class: "alert", role: "alert", hidden: true });
const show = (box, message) => { box.textContent = message || ""; box.hidden = !message; };

function drawConnections() {
  const model = state.status.sources.find((s) => s.id === "llm");
  const loaded = state.status.datasets.filter((d) => d.kind === "api");
  const card = (title, on, text, label, open) => el("div", { class: "connection" },
    el("div", {}, el("h2", {}, title, on ? tag("ok", "已连接") : tag("none", "未连接")), el("p", {}, text)), el("button", { type: "button", onclick: open }, label));
  $("connections").replaceChildren(
    card("行情接口", loaded.length, loaded.length ? loaded.map((d) => `${d.name.replace("真实行情：", "")}，${d.start} 至 ${d.end}`).join("；")
      : "用你自己的 Key 取真实行情：美股、A 股、加密货币。Binance 不需要 Key。", loaded.length ? "更换或重新获取" : "填写行情接口", marketDialog),
    card("模型接口", model, model ? `${model.label}。由它提出假设和公式。` : "用你自己的 Key 接入 DeepSeek、Kimi、通义千问、OpenAI 等。不接也能用规则模板。", model ? "更换或断开" : "填写模型接口", modelDialog));
}

async function refresh(prefer = {}) {
  const status = await call("status");
  if (status.error) return complain(status.error);
  const keep = { dataset: $("dataset").value, source: $("source").value, ...prefer };
  state.status = status;
  setupAsk();
  for (const [id, value] of Object.entries(keep)) if ([...$(id).options].some((o) => o.value === value)) $(id).value = value;
  describeChoice();
}

// Fetch code by code, so progress is real and free plans' limits are respected.
async function download(request, box) {
  let stopped = false;
  // Closing the window, or switching to another service in it, also ends the download.
  const ended = () => stopped || !box.isConnected || (box.closest("dialog") && !box.closest("dialog").open);
  const line = el("p"), bar = el("progress", { max: 1, value: 0 });
  const stop = el("button", { type: "button", onclick: () => { stopped = true; stop.disabled = true; } }, "停止");
  box.replaceChildren(bar, el("div", {}, line, stop));
  box.hidden = false;
  try {
    let reply = await call("market_start", request);
    while (!reply.error && reply.status === "running" && !ended()) {
      bar.max = reply.total;
      bar.value = reply.done;
      const missed = reply.failed.length ? `，${reply.failed.length} 个没有取到` : "";
      for (let left = reply.wait; left > 0 && !ended(); left -= 1) {
        line.textContent = `已完成 ${reply.done} / ${reply.total}${missed}。为遵守接口的次数限制，${left} 秒后继续。`;
        await new Promise((next) => setTimeout(next, 1000));
      }
      line.textContent = `正在获取 ${reply.symbol}，已完成 ${reply.done} / ${reply.total}${missed}。`;
      if (!ended()) reply = await call("market_step");
    }
    if (!reply.error && reply.status !== "done") return { error: "已停止，没有保存这次获取的行情。" };
    return reply;
  } finally { box.hidden = true; }
}

function marketDialog() {
  const markets = state.status.markets, online = transport.mode !== "server";
  const body = el("div", { class: "form" });
  const pick = el("select", { onchange: () => draw(pick.value) }, markets.map((m) => el("option", { value: m.id }, `${m.label} · ${m.market}${m.key ? "" : " · 免 Key"}`)));
  const draw = (id) => {
    const m = markets.find((x) => x.id === id);
    const problem = failure(), progress = el("div", { class: "progress", role: "status", hidden: true });
    if (online && !m.browser) {
      return body.replaceChildren(el("p", { class: "hint" }, `${m.label} 不允许网页直接访问，所以在线版用不了。把项目下载到电脑运行，就可以在这里填写 Token。`),
        el("p", {}, outside("https://github.com/BiYihan2005/Alpha_Research_Agent#三分钟跑起来", "本机运行方法"), "　", outside(m.docs, "接口文档")));
    }
    const key = el("input", { type: "password", autocomplete: "off", spellcheck: "false", placeholder: m.connected ? "已保存在内存中，留空则继续使用" : m.id === "tushare" ? "粘贴你的 Token" : "粘贴你的 API Key" });
    const symbols = el("textarea", { rows: 4, class: "mono", spellcheck: "false" }, m.symbols.join(" "));
    const start = el("input", { type: "date", value: m.start, max: m.end }), end = el("input", { type: "date", value: m.end, max: m.end });
    const go = el("button", { type: "submit", class: "primary" }, "获取行情");
    const submit = (event) => {
      event.preventDefault();
      busy(go, "获取中…", async () => {
        show(problem, "");
        const request = { provider: m.id, api_key: key.value.trim(), symbols: symbols.value, start: start.value, end: end.value };
        key.value = "";
        const reply = await download(request, progress);
        if (reply.error) return show(problem, reply.error);
        await refresh({ dataset: reply.dataset.id });
        complain("");
        finished(reply);
      });
    };
    body.replaceChildren(el("p", { class: "note" }, `${m.about}${m.adjusted}。`),
      el("form", { class: "form", onsubmit: submit },
        m.key ? el("label", {}, m.id === "tushare" ? "Token" : "API Key", key) : null,
        m.key ? el("p", { class: "note" }, "Key 只发给这家服务，只留在内存里，刷新后需要重新填写。", outside(m.signup, "申请 Key"), "　", outside(m.docs, "接口文档"))
          : el("p", { class: "note" }, "部分地区的网络可能连不上。", outside(m.docs, "接口文档")),
        el("label", {}, `代码（写法如 ${m.example}，用空格或逗号分开，至少 20 个才能得到正式结论）`, symbols),
        el("div", { class: "picker-row" }, el("label", {}, "开始日期", start), el("label", {}, "结束日期", end)),
        progress, problem, el("div", { class: "actions" }, go,
          m.key && m.connected ? el("button", { type: "button", onclick: async () => { await call("market_forget", { provider: m.id }); await refresh(); marketDialog(); } }, "清除 Key") : null)));
  };
  const finished = (reply) => body.replaceChildren(
    el("p", { class: "statement" }, `已载入 ${reply.dataset.assets} 个${reply.dataset.noun}、${reply.dataset.days} 个交易日的真实行情。`),
    el("ul", { class: "checks" }, reply.dataset.checks.filter((c) => c.status !== "pass").map((c) => el("li", {}, tag("warn", c.label), " ", c.detail)),
      reply.failed.map((f) => el("li", {}, tag("warn", f.symbol), " ", f.why))),
    el("div", { class: "actions" }, el("button", { type: "button", class: "primary", onclick: () => { $("dialog").close(); $("question").focus(); } }, "去提问"),
      el("button", { type: "button", onclick: () => exportCsv(reply.dataset.id) }, "保存为 CSV，下次直接载入")));
  openDialog("行情接口", el("div", { class: "form" }, el("label", {}, "服务商", pick)), body);
  draw(pick.value);
}

async function exportCsv(dataset) {
  const reply = await call("export", { dataset });
  if (!reply.error) save(reply.name, reply.csv, "text/csv");
}

function save(name, text, type) {
  const link = el("a", { href: URL.createObjectURL(new Blob([text], { type })), download: name });
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
}

function modelDialog() {
  const providers = state.status.providers, linked = state.status.sources.find((s) => s.id === "llm");
  const problem = failure(), names = el("datalist", { id: "model-names" });
  const provider = el("select", { onchange: () => change() }, providers.map((p) => el("option", { value: p.id }, p.label)));
  const address = el("input", { type: "text", placeholder: "https://…/v1", autocomplete: "off", spellcheck: "false" });
  const addressRow = el("label", {}, "接口地址（Base URL）", address);
  const key = el("input", { type: "password", autocomplete: "off", spellcheck: "false", placeholder: "粘贴你的 API Key" });
  const model = el("input", { type: "text", list: "model-names", placeholder: "可以点右侧按钮读取", autocomplete: "off", spellcheck: "false" });
  const help = el("p", { class: "note" });
  const request = () => ({ provider: provider.value, base_url: address.value.trim(), api_key: key.value.trim(), model: model.value.trim() });
  const change = () => {
    const p = providers.find((x) => x.id === provider.value);
    model.value = p.model;
    names.replaceChildren();
    addressRow.hidden = p.id !== "custom";
    help.replaceChildren("本站不提供公用 Key，费用由你的账户承担。Key 只发给这家服务，只留在内存里，刷新后需要重新填写。", p.keys ? outside(p.keys, "申请 Key") : "");
    show(problem, "");
  };
  const list = el("button", { type: "button", onclick: () => busy(list, "读取中…", async () => {
    show(problem, "");
    if (!key.value.trim()) return show(problem, "请先填写 API Key。");
    const reply = await call("list_models", request());
    if (reply.error) return show(problem, reply.error);
    names.replaceChildren(...reply.models.map((name) => el("option", { value: name })));
    if (!reply.models.includes(model.value)) model.value = "";
    model.placeholder = `读到 ${reply.models.length} 个，点这里选择`;
    model.focus();
  }) }, "读取可用模型");
  const go = el("button", { type: "submit", class: "primary" }, "测试并连接");
  const submit = (event) => {
    event.preventDefault();
    busy(go, "正在发一条测试消息…", async () => {
      show(problem, "");
      if (!key.value.trim() || !model.value.trim()) return show(problem, "请填写 API Key 和模型名称。");
      const reply = await call("connect_model", request());
      if (reply.error) return show(problem, reply.error);
      key.value = "";
      await refresh({ source: "llm" });
      complain("");
      $("dialog").close();
    });
  };
  openDialog("模型接口",
    linked ? el("div", { class: "facts" }, el("p", {}, `当前已连接${linked.label}。`), el("button", { type: "button", onclick: async () => { await call("disconnect_model"); await refresh(); $("dialog").close(); } }, "断开并清除 Key")) : "",
    el("form", { class: "form", onsubmit: submit }, el("label", {}, "服务商", provider), addressRow, el("label", {}, "API Key", key), help,
      el("div", { class: "add" }, el("label", {}, "模型", model, names), list),
      el("p", { class: "note" }, "发给模型的是问题、假设、公式和失败原因，不包含行情数据。公式仍由固定规则校验，模型不能决定结论。"),
      problem, el("div", { class: "actions" }, go)));
  change();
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
  await refresh({ dataset: "user" });
}

async function drawPicker(asset) {
  const box = $("chart-picker"), dataset = $("dataset").value;
  if (!state.status.datasets.some((d) => d.id === dataset)) {
    const fetchNow = el("button", { type: "button", onclick: () => busy(fetchNow, "获取中…", () => ensureDataset(dataset)) }, "先获取行情");
    return box.replaceChildren(el("p", { class: "note" }, "这份行情还没有获取。"), fetchNow);
  }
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
  await busy(button, "处理中…", () => requestPlan({
    question: $("question").value.trim(), dataset: $("dataset").value, mode: $("source").value, answers: {},
  }));
}

async function ensureDataset(id) {
  if (state.status.datasets.some((d) => d.id === id)) return true;
  if (id !== "api-binance") { complain("这份行情只保存在当时的页面里。请点上方的“行情接口”重新获取。"); return false; }
  const m = state.status.markets.find((x) => x.id === "binance");
  const reply = await download({ provider: m.id, symbols: m.symbols.join(" "), start: m.start, end: m.end }, $("ask-progress"));
  if (reply.error) { complain(`${reply.error} 你也可以在“行情接口”里换一家，或先选内置的 8 只美股。`); return false; }
  await refresh({ dataset: id });
  return true;
}

// ---------- 2. plan ----------
async function requestPlan(request, { scroll = true } = {}) {
  complain("");
  if (!request.question) return complain("请先写下一个研究问题。");
  if (!await ensureDataset(request.dataset)) return;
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
  openDialog("研究报告", el("p", { class: "note" }, "由实验记录直接生成，没有经过模型改写。"), el("pre", { class: "report", tabindex: 0 }, reply.markdown),
    el("div", { class: "actions" }, el("button", { class: "primary", onclick: () => save(`${id}.md`, reply.markdown, "text/markdown") }, "下载 Markdown"), copy));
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
