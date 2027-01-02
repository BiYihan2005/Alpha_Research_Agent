import { groupChart, lineChart, cumulativeTrace } from "./charts.js";
import { portfolioBlock, regressionBlock } from "./portfolio.js";
import { $, el, percent, signed, span, tag, table } from "./dom.js";
import { transport } from "./transport.js";

import { renderLearn } from "./learn.js";
import { explain, annotate, checkHelp, formulaHelp, exportTools } from "./explain.js";
import { homePage, ideaPage, guidePage, bookPage, aboutPage, saveButton, initTheme, progress, toast, read, put } from "./studio.js";
import { askAi, resultPrompt, errorPrompt } from "./ask.js";
import { confirmPair, pairView, isPair } from "./pair.js";
import { blank } from "./blank.js";
import { importer } from "./importer.js";

const STATUS = {
  passed: ["ok", "通过"], failed: ["bad", "未通过"], insufficient: ["warn", "证据不足"], illegal: ["bad", "公式不合法"],
  compute_failed: ["bad", "无法计算"], control: ["none", "对照"], pending: ["wait", "等待"],
};
const GATE = { ok: ["ok", "通过"], bad: ["bad", "未通过"], open: ["none", "仅度量"], none: ["none", "未进行"] };
const VERDICT = { passed: "通过检验", failed: "未通过检验", insufficient: "证据不足" };
const OUTCOME = { higher: "跑赢", lower: "跑输" };
const state = { status: null, plan: null, request: null, run: null, selected: null, runs: [], busy: false };

// ---------- shared ----------
async function call(method, params) {
  try {
    return await transport.call(method, params);
  } catch (error) {
    console.error(error);
    return { error: "无法连接计算引擎。请确认本机服务正在运行，然后重试。" };
  }
}

// The message shows on whichever page the reader is looking at.
function complain(message) {
  const lab = !$("lab-view").hidden;
  $("ask-error").hidden = $("data-error").hidden = true;
  if (!message) return;
  const box = $(lab ? "ask-error" : "data-error");
  box.replaceChildren(el("span", {}, message), " ", el("button", { type: "button", class: "plain", onclick: () => askAi(openDialog, errorPrompt(message), "生成报错提问") }, "生成 AI 提问"));
  box.hidden = false;
  box.scrollIntoView({ block: "nearest" });
}

// One step at a time: 1 the idea, 2 the rules, 3 the answer.
function step(number) {
  ["ask", "plan", "result"].forEach((id, i) => { $(id).hidden = i !== number - 1; });
  [...$("stepper").children].forEach((item, i) => {
    item.className = i < number - 1 ? "done" : i === number - 1 ? "now" : "";
    i === number - 1 ? item.setAttribute("aria-current", "step") : item.removeAttribute("aria-current");
  });
}

async function busy(button, label, work) {
  if (state.busy) return toast("请等当前操作完成。");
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

function openDialog(title, ...content) {
  $("dialog").replaceChildren(
    el("div", { class: "section-head" }, el("h2", { id: "dialog-title" }, title), el("button", { onclick: () => $("dialog").close() }, "关闭")), ...content);
  $("dialog").showModal();
}

// ---------- 1. question ----------
function setupAsk() {
  const { examples, datasets, sources } = state.status;
  const real = datasets.filter((d) => d.kind !== "synthetic"), made = datasets.filter((d) => d.kind === "synthetic");
  const option = (d) => el("option", { value: d.id }, d.name);
  // Real prices come first. The free source can be fetched on demand, without opening a window.
  $("dataset").replaceChildren(
    el("optgroup", { label: "真实行情" }, real.filter((d) => d.kind !== "public").map(option), real.filter((d) => d.kind === "public").map(option),
      state.status.offline || datasets.some((d) => d.id === "api-binance") ? null : el("option", { value: "api-binance" }, "真实行情：30 个加密货币（免 Key，自动获取）")),
    el("optgroup", { label: "合成市场（用于练习，结论已知）" }, made.map(option)));
  $("source").replaceChildren(...sources.map((s) => el("option", { value: s.id }, s.label)));
  $("dataset").value = "cn30";
  $("dataset").onchange = $("source").onchange = () => { invalidate(); describeChoice(); };
  $("question").oninput = invalidate;
  drawBlank();
  if (!$("question").value) fillMode("blank");
  $("by-blank").onclick = () => { invalidate(); fillMode("blank"); };
  $("by-formula").onclick = () => { invalidate(); fillMode("formula"); $("own-formula").focus(); };
  $("own-title").oninput = $("own-formula").oninput = $("own-controls").oninput = invalidate;
  $("by-hand").onclick = () => { invalidate(); fillMode("hand"); $("question").focus(); };
  describeChoice();
  drawData();
  $("ask-form").onsubmit = (event) => { event.preventDefault(); submitQuestion(event.target.querySelector(".primary")); };
  if (!state.status.offline) setupVoice();
  else $("runtime").textContent = "离线模式，只在本机计算";
  $("from-chart").ontoggle = () => { if ($("from-chart").open) drawPicker(); };
}

// The sentence is written into the same text box the free form uses.
let sentence = () => "", line = null, called = null;
const noun = () => state.status.datasets.find((d) => d.id === $("dataset").value)?.noun ?? ($("dataset").value === "api-binance" ? "币种" : "股票");
function drawBlank() {
  if (called === noun()) return;
  const kept = line?.values();
  called = noun();
  line = blank(() => { invalidate(); $("question").value = sentence(); }, noun());
  if (kept) line.fill(kept);
  sentence = line.text;
  if ($("by-blank").getAttribute("aria-pressed") === "true") $("question").value = sentence();
  $("blank").replaceChildren(line.node, el("p", { class: "note" }, `“跑赢”指收益高于同期全部样本${noun()}的平均水平。市场整体下跌时，跌幅较小同样属于跑赢。`));
}

function fillMode(mode) {
  for (const [id, box, name] of [["by-blank", "blank", "blank"], ["by-hand", "free", "hand"], ["by-formula", "own", "formula"]]) {
    $(box).hidden = mode !== name;
    $(id).setAttribute("aria-pressed", String(mode === name));
  }
  $("source").disabled = mode === "formula"; // The formula is the user's own, so no source is needed.
  if (mode === "blank") $("question").value = sentence();
}

// A formula written by hand skips the planner. Direction and window are asked for in the next step.
function ownRequest() {
  const formula = $("own-formula").value.trim(), title = $("own-title").value.trim() || "自定义因子";
  const lines = $("own-controls").value.split("\n").map((l) => l.trim()).filter(Boolean).map((l) => l.split(/[=＝]/).map((s) => s.trim()));
  if (!formula) return { error: "请填写因子公式。" };
  if (lines.some((l) => l.length !== 2 || !l[0] || !l[1])) return { error: "控制因子每行一个，写作“名称 = 公式”。" };
  return { question: `“${title}”能否预测${noun()}的后续相对收益？`, formula, title, controls: Object.fromEntries(lines) };
}

function describeChoice() {
  drawBlank();
  const data = state.status.datasets.find((d) => d.id === $("dataset").value);
  const source = state.status.sources.find((s) => s.id === $("source").value);
  drawQuick();
  $("ask-note").textContent = `${data ? `${data.about}${data.caution}` : "检验开始时从 Binance 公开接口获取最近 1000 天的日线，约需 1 分钟。"}${source.about}`;
  annotate($("ask-note"));
  const extra = Object.entries(data?.extra ?? {});
  $("own-fields").replaceChildren("可用字段：", state.status.handbook.fields.map((f) => f.name).join("、"), extra.length ? [`；附加字段：`, extra.map(([name, label]) => name === label ? name : `${name}（${label}）`).join("、")].join("") : "", "。写法见", el("a", { href: "#learn/formulas" }, "公式手册"), "。");
  if ($("from-chart").open) drawPicker();
}

// Next to the two choices on the check page, so nobody has to look for the settings.
function drawQuick() {
  const { offline, sources } = state.status, model = sources.find((s) => s.id === "llm");
  $("quick").replaceChildren(
    el("button", { type: "button", onclick: () => offline ? location.hash = "data" : modelDialog() }, model ? `AI ${model.label}` : "接入 AI 模型"),
    el("button", { type: "button", onclick: () => offline ? location.hash = "data" : marketDialog() }, "接入行情接口"),
    el("label", { class: "file act outline" }, "导入 CSV", el("input", { type: "file", accept: ".csv,.txt,.tsv,.xlsx,.xls,text/csv", onchange: importCsv })));
}

function drawData() {
  const kinds = { public: "真实行情", api: "接口数据", user: "导入文件", synthetic: "合成数据" };
  const hidden = new Set(["cn30-2024", "cn30-2025"]);
  const shown = state.status.datasets.filter((d) => !hidden.has(d.id));
  const cards = (list) => list.map((d) => el("article", { class: "data-card" },
    el("span", { class: `level ${d.kind}` }, kinds[d.kind] ?? "行情"), el("h3", {}, d.name.replace(/^(真实行情|自带数据)：/, "")), el("p", {}, d.about),
    d.caution ? el("p", { class: "note" }, d.caution) : null,
    el("button", { type: "button", class: "act outline", onclick: () => { useData(d.id); } }, "使用该数据")));
  $("data-cards").replaceChildren(...cards(shown.filter((d) => d.kind !== "synthetic")));
  $("practice-cards").replaceChildren(...cards(shown.filter((d) => d.kind === "synthetic")));
  annotate($("practice-cards"));
  annotate($("data-cards"));
  drawConnections();
}

function useData(id) {
  if (state.busy) return toast("请等当前操作完成。");
  invalidate();
  $("dataset").value = id;
  describeChoice();
  location.hash = "lab";
  toast("已切换检验数据。");
}

// ---------- connections: the user's own keys ----------
// A key goes to the engine's memory and to the chosen service, nowhere else. Fields are cleared once read.
const outside = (href, text) => el("a", { href, target: "_blank", rel: "noopener noreferrer" }, text);
const failure = () => el("p", { class: "alert", role: "alert", hidden: true });
const show = (box, message) => { box.textContent = message || ""; box.hidden = !message; };

function drawConnections() {
  const { sources, providers, markets, datasets, offline } = state.status;
  const model = sources.find((s) => s.id === "llm"), loaded = datasets.filter((d) => d.kind === "api"), own = datasets.filter((d) => d.kind === "user");
  const port = (title, on, about, rows, ...foot) => el("section", { class: "port" }, el("h2", {}, title, on ? tag("ok", "已连接") : offline ? tag("warn", "离线停用") : tag("none", "未连接")),
    el("p", {}, about), el("ul", {}, rows), foot.length ? el("div", { class: "actions" }, foot) : null);
  const row = (name, note, action) => el("li", {}, el("div", {}, name, note ? el("small", {}, note) : null), action);
  const open = (label, act) => el("button", { type: "button", disabled: offline, onclick: act }, label);
  const file = el("input", { type: "file", id: "csv", accept: ".csv,.txt,.tsv,.xlsx,.xls,text/csv", onchange: importCsv });
  // An offline server sends no lists. The names stay on the page, so nobody thinks the feature is gone.
  const names = offline ? [["DeepSeek", "Kimi", "通义千问", "OpenAI", "OpenRouter", "其他兼容 OpenAI 格式的服务"].map((label) => ({ label })),
    [["Tushare Pro", "A 股"], ["Twelve Data", "美股及其他市场"], ["Massive（原 Polygon.io）", "美股"], ["Financial Modeling Prep", "美股"], ["Binance 公开行情", "加密货币"]].map(([label, market]) => ({ label, market, key: market !== "加密货币" }))] : [providers, markets];
  const order = [...names[1]].sort((x, y) => (y.market === "A 股") - (x.market === "A 股"));
  $("connections").replaceChildren(...[
    offline ? el("p", { class: "hint" }, "当前程序以离线模式启动，AI 模型与行情接口已停用。请关闭启动窗口，重新双击“启动本地预览.command”，或运行 ", el("code", {}, "python scripts/serve.py"), "，随后刷新本页。") : null,
    port("AI 模型接口", model, model ? `当前使用${model.label}。模型仅提出假设与公式，结论由固定规则判定。` : "接入后，可由模型将研究想法转换为假设与公式。使用自有 Key，费用由所选服务商收取。",
      names[0].map((p) => row(p.label, null, open("填写 Key", () => modelDialog(p.id)))), model ? open("更换或断开", () => modelDialog()) : null),
    port("行情接口", loaded.length, loaded.length ? loaded.map((d) => `${d.name.replace("真实行情：", "")}，${d.start} 至 ${d.end}`).join("；") : "获取指定标的的日线数据，各接口均按官方文档格式接入。",
      order.map((m) => row(m.label, `${m.market}${m.key ? "" : "，无需 Key"}${m.browser === false && transport.mode !== "server" ? "，仅限本机版" : ""}`, open(m.key ? "填写 Key" : "获取", () => marketDialog(m.id))))),
    el("section", { class: "port" }, el("h2", {}, "导入本地数据", own.length ? tag("ok", "已导入") : null), el("p", {}, own.length ? own.map((d) => d.name.replace("自带数据：", "")).join("；") : "平台自动识别列名、代码与日期格式，导入前可逐列核对。文件仅在本机读取，不会上传。"),
      el("ul", {}, row("行情数据", "日期、代码、开高低收、成交量"), row("附加数据", "日期、代码与任意数值列，与已有行情合并"), row("自定义字段", "如估值、换手率、舆情计数，导入后可直接用于公式")),
      el("div", { class: "actions" }, el("label", { class: "file act primary" }, "选择 CSV 文件", file))),
  ].filter(Boolean));
}

async function refresh(prefer = {}) {
  const status = await call("status");
  if (status.error) return complain(status.error);
  const keep = { dataset: $("dataset").value, source: $("source").value, ...prefer };
  state.status = status;
  invalidate();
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

function marketDialog(first) {
  const markets = state.status.markets, online = transport.mode !== "server";
  const body = el("div", { class: "form" });
  const pick = el("select", { onchange: () => draw(pick.value) }, markets.map((m) => el("option", { value: m.id }, `${m.label} · ${m.market}${m.key ? "" : " · 免 Key"}`)));
  const draw = (id) => {
    const m = markets.find((x) => x.id === id);
    const problem = failure(), progress = el("div", { class: "progress", role: "status", hidden: true });
    if (online && !m.browser) {
      return body.replaceChildren(el("p", { class: "hint" }, `${m.label} 不支持浏览器直接访问，在线版无法使用。请在本机运行 AlphaLens 后，于此处填写 Token。`),
        el("p", {}, outside("https://github.com/BiYihan2005/AlphaLens#在本机运行", "本机运行方法"), "　", outside(m.docs, "接口文档")));
    }
    const key = el("input", { type: "password", autocomplete: "off", spellcheck: "false", placeholder: m.connected ? "已保存在内存中，留空则继续使用" : m.id === "tushare" ? "请输入 Token" : "请输入 API Key" });
    const symbols = el("textarea", { rows: 4, class: "mono", spellcheck: "false" }, m.symbols.join(" "));
    const pool = m.indexes && el("select", { onchange: () => { codes.hidden = Boolean(pool.value); extras.checked = Boolean(pool.value); estimate(); } },
      el("option", { value: "" }, "自选代码"), m.indexes.map((i) => el("option", { value: i.id }, `${i.label} 成分股（约 ${i.size} 只）`)));
    const extras = m.indexes && el("input", { type: "checkbox", onchange: () => estimate() });
    const codes = el("label", {}, `代码（写法如 ${m.example}，以空格或逗号分隔；少于 20 个时只能得出“证据不足”）`, symbols);
    const hint = el("p", { class: "note" });
    const estimate = () => {
      const index = m.indexes?.find((i) => i.id === pool.value);
      const asks = (index?.size ?? 0) * (extras?.checked ? 2 : 1);
      hint.textContent = index ? `股票池取开始日期之前最近一期的成分股，避免使用其后的信息。共约 ${asks} 次请求，按每分钟 200 次的限制至少需要 ${Math.ceil(asks / 200)} 分钟，期间请勿关闭页面。` : "";
    };
    const start = el("input", { type: "date", value: m.start, max: m.end }), end = el("input", { type: "date", value: m.end, max: m.end });
    const go = el("button", { type: "submit", class: "primary" }, "获取行情");
    const submit = (event) => {
      event.preventDefault();
      busy(go, "获取中…", async () => {
        show(problem, "");
        const request = { provider: m.id, api_key: key.value.trim(), symbols: symbols.value, start: start.value, end: end.value, index: pool?.value, extras: extras?.checked };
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
        m.key ? el("p", { class: "note" }, "Key 仅发送至所选服务商，且只保存在内存中，刷新页面后需重新填写。", outside(m.signup, "申请 Key"), "　", outside(m.docs, "接口文档"))
          : el("p", { class: "note" }, "部分地区的网络可能无法访问该服务。", outside(m.docs, "接口文档")),
        pool ? el("label", {}, "股票范围", pool) : null, codes, hint,
        extras ? el("label", { class: "check" }, extras, "同时获取市值和行业，用于中性化（需 2000 积分）") : null,
        el("div", { class: "picker-row" }, el("label", {}, "开始日期", start), el("label", {}, "结束日期", end)),
        progress, problem, el("div", { class: "actions" }, go,
          m.key && m.connected ? el("button", { type: "button", onclick: async () => { await call("market_forget", { provider: m.id }); await refresh(); marketDialog(m.id); } }, "清除 Key") : null)));
  };
  const finished = (reply) => body.replaceChildren(
    el("p", { class: "statement" }, `已载入 ${reply.dataset.assets} 个${reply.dataset.noun}、${reply.dataset.days} 个交易日的真实行情。`),
    el("ul", { class: "checks" }, reply.dataset.checks.filter((c) => c.status !== "pass").map((c) => el("li", {}, tag("warn", c.label), " ", c.detail)),
      reply.failed.map((f) => el("li", {}, tag("warn", f.symbol), " ", f.why))),
    el("div", { class: "actions" }, el("button", { type: "button", class: "primary", onclick: () => { $("dialog").close(); location.hash = "lab"; } }, "开始检验"),
      el("button", { type: "button", onclick: () => exportCsv(reply.dataset.id) }, "导出为 CSV")));
  openDialog("行情接口", el("div", { class: "form" }, el("label", {}, "服务商", pick)), body);
  if (first) pick.value = first;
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

function modelDialog(first) {
  const providers = state.status.providers, linked = state.status.sources.find((s) => s.id === "llm");
  const problem = failure(), names = el("datalist", { id: "model-names" });
  const provider = el("select", { onchange: () => change() }, providers.map((p) => el("option", { value: p.id }, p.label)));
  const address = el("input", { type: "text", placeholder: "https://…/v1", autocomplete: "off", spellcheck: "false" });
  const addressRow = el("label", {}, "接口地址（Base URL）", address);
  const key = el("input", { type: "password", autocomplete: "off", spellcheck: "false", placeholder: "请输入 API Key" });
  const model = el("input", { type: "text", list: "model-names", placeholder: "可通过右侧按钮读取", autocomplete: "off", spellcheck: "false" });
  const help = el("p", { class: "note" });
  const request = () => ({ provider: provider.value, base_url: address.value.trim(), api_key: key.value.trim(), model: model.value.trim() });
  const change = () => {
    const p = providers.find((x) => x.id === provider.value);
    model.value = p.model;
    names.replaceChildren();
    addressRow.hidden = p.id !== "custom";
    help.replaceChildren("本站不提供公用 Key，费用由你的账户承担。Key 仅发送至所选服务商，且只保存在内存中，刷新页面后需重新填写。", p.keys ? outside(p.keys, "申请 Key") : "");
    show(problem, "");
  };
  const list = el("button", { type: "button", onclick: () => busy(list, "读取中…", async () => {
    show(problem, "");
    if (!key.value.trim()) return show(problem, "请先填写 API Key。");
    const reply = await call("list_models", request());
    if (reply.error) return show(problem, reply.error);
    names.replaceChildren(...reply.models.map((name) => el("option", { value: name })));
    if (!reply.models.includes(model.value)) model.value = "";
    model.placeholder = `读到 ${reply.models.length} 个模型，请选择`;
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
      el("p", { class: "note" }, "发送给模型的内容包括问题、假设、公式和未通过的原因，不包含行情数据。公式由固定规则校验，结论不受模型影响。"),
      problem, el("div", { class: "actions" }, go)));
  if (first) provider.value = first;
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
    active.onresult = (event) => { $("question").value = event.results[0][0].transcript; invalidate(); };
    active.onerror = (event) => complain(event.error === "not-allowed" ? "没有麦克风权限。请在浏览器设置中允许访问，或改用文字输入。" : "没有识别到语音，请重试，或改用文字输入。");
    active.onend = () => { active = null; button.textContent = "语音输入"; };
    button.textContent = "停止录音";
    complain("");
    active.start();
  };
}

async function importCsv(event) {
  const file = event.target.files[0], dataset = $("dataset").value;
  event.target.value = "";
  if (!file) return;
  if (state.busy) return toast("请等当前操作完成。");
  complain("");
  const reply = await importer(file, { call, status: state.status, openDialog, busy, dataset, loaded: (id) => refresh({ dataset: id }),
    close: (hash) => { $("dialog").close(); location.hash = hash; } });
  if (reply.error) complain(reply.error);
}

let focusRange = null;
let pickerSequence = 0;
async function drawPicker(asset) {
  const token = ++pickerSequence;
  const range = focusRange;
  focusRange = null;
  if (range) asset = range.asset;
  const box = $("chart-picker"), dataset = $("dataset").value;
  if (!state.status.datasets.some((d) => d.id === dataset)) {
    const fetchNow = el("button", { type: "button", onclick: () => busy(fetchNow, "获取中…", () => ensureDataset(dataset)) }, "先获取行情");
    return box.replaceChildren(el("p", { class: "note" }, "这份行情还没有获取。"), fetchNow);
  }
  const info = await call("dataset", { dataset });
  const bars = info.error ? info : await call("bars", { dataset, asset });
  if (token !== pickerSequence) return;
  if (bars.error) return box.replaceChildren(el("p", { class: "note" }, bars.error));
  if (dataset !== $("dataset").value) return;
  const output = el("div");
  const start = el("input", { type: "date", min: bars.dates[0], max: bars.dates.at(-1) }), end = el("input", { type: "date", min: bars.dates[0], max: bars.dates.at(-1) });
  const read = async (a, b) => {
    start.value = a; end.value = b;
    const reply = await call("selection", { dataset, asset: bars.asset, start: a, end: b });
    output.replaceChildren(reply.error ? el("p", { class: "note" }, reply.error) : el("div", { class: "facts" },
      el("ul", {}, reply.facts.map((f) => el("li", {}, f))), el("p", {}, el("strong", {}, reply.question)), el("p", { class: "note" }, reply.note),
      el("button", { type: "button", onclick: () => { invalidate(); $("question").value = reply.question; fillMode("hand"); $("question").focus(); } }, "使用该假设")));
  };
  const typed = () => { if (start.value && end.value) read(start.value, end.value); };
  start.onchange = end.onchange = typed;
  const picker = el("select", { onchange: (e) => drawPicker(e.target.value) }, info.asset_names.map((name) => el("option", { value: name, selected: name === bars.asset }, name)));
  const chart = (key, height, format, caption) => el("figure", {}, el("figcaption", {}, caption), lineChart({
    dates: bars.dates, values: bars[key], height, format, zero: key === "volume", label: `${bars.asset} ${caption}`, onSelect: read, initial: range,
    tip: (i) => [bars.dates[i], `收盘 ${bars.close[i]?.toFixed(2) ?? "—"}`, `成交量 ${compact(bars.volume[i])}`],
  }));
  box.replaceChildren(
    el("p", { class: "note" }, "在图上拖动选取区间，或填写起止日期。"),
    el("div", { class: "picker-row" }, el("label", {}, "标的", picker), el("label", {}, "开始", start), el("label", {}, "结束", end)),
    output, chart("close", 180, (v) => v.toFixed(0), "收盘价"), chart("volume", 110, compact, "成交量"));
  if (range) {
    await read(range.start,range.end);
    if (token===pickerSequence && !$("lab-view").hidden && $("from-chart").open) {
      $("from-chart").scrollIntoView({block:"start"});
    }
  }
}

const compact = (v) => (v === null || v === undefined ? "—" : v >= 1e8 ? `${(v / 1e8).toFixed(1)}亿` : v >= 1e4 ? `${Math.round(v / 1e4)}万` : String(Math.round(v)));

async function submitQuestion(button) {
  const own = $("own").hidden ? null : ownRequest();
  if (own?.error) return complain(own.error);
  await busy(button, "处理中…", () => requestPlan(own ? { ...own, dataset: $("dataset").value, mode: "rules", answers: {} }
    : { question: $("question").value.trim(), dataset: $("dataset").value, mode: $("source").value, answers: {} }));
}

async function ensureDataset(id) {
  if (state.status.datasets.some((d) => d.id === id)) return true;
  if (id !== "api-binance") { complain("这份行情只保存在当时的页面里。请到“数据与接口”重新获取。"); return false; }
  const m = state.status.markets.find((x) => x.id === "binance");
  const reply = await download({ provider: m.id, symbols: m.symbols.join(" "), start: m.start, end: m.end }, $("ask-progress"));
  if (reply.error) { complain(`${reply.error} 也可以在“数据与接口”页更换服务商，或使用内置的 30 只 A 股数据。`); return false; }
  await refresh({ dataset: id });
  return true;
}

// ---------- 2. plan ----------
let planToken = 0;
function invalidate() {
  planToken++;
  state.plan = null;
  step(1);
  if (!$("lab-view").hidden && location.hash !== "#lab") history.pushState(null,"","#lab");
  complain("");
}

async function requestPlan(request, { scroll = true } = {}) {
  complain("");
  if (!request.question) return complain("请先填写检验假设。");
  if (!await ensureDataset(request.dataset)) return;
  const token = ++planToken;
  const plan = await call("plan", request);
  if (token !== planToken || $("lab-view").hidden) return;
  if (plan.error) {
    step(1);
    complain(plan.error);
    if (request.mode==="rules" && !request.formula) $("ask-error").append(" ",
      el("button",{class:"plain",type:"button",onclick:()=>{ complain(""); fillMode("blank"); }},"改为选择条件"));
    return;
  }
  Object.assign(state, { plan, request });
  if (request.parent_run_id) {
    $("question").value=request.question;
    fillMode("hand");
    $("dataset").value=request.dataset;
    $("source").value=request.mode;
    describeChoice();
  }
  if (location.hash !== "#lab") history.pushState(null, "", "#lab");
  drawPlan();
  step(2);
  if (scroll) window.scrollTo(0, 0);
}

function drawPlan() {
  const { plan, request } = state;
  const editing=$("edit-formulas")?.open, adjusting=$("edit-choices")?.open;
  const ready = plan.status === "ready";
  const data = state.status.datasets.find((d) => d.id === plan.dataset);
  const answer = (key, value) => {
    // Do not allow the old plan to run while the engine is interpreting a change.
    $("plan").querySelectorAll("button").forEach(button=>button.disabled=true);
    return requestPlan({ ...request, answers: { ...Object.fromEntries(plan.choices.filter((c) => c.selected !== null).map((c) => [c.key, c.selected])), [key]: value } }, { scroll: false });
  };

  const neutral = plan.choices.find((c) => c.key === "neutral");
  const choices = plan.choices.map((c) => el("fieldset", { class: c.selected === null && "missing" }, el("legend", {}, c.question),
    el("div", { class: "segments" }, c.options.map((o) => el("label", {},
      el("input", { type: "radio", name: c.key, value: o.value, checked: String(o.value) === String(c.selected), onchange: () => answer(c.key, o.value) }), el("span", {}, o.label)))),
    el("p", { class: "note" }, c.why)));

  const formulas = plan.candidates.map((c, i) => el("div", { class: "formula" },
    el("div", {}, el("strong", {}, c.title), el("p", {}, c.logic)),
    el("div", {}, c.role === "control" ? tag("none", "对照") : c.validation.ok ? tag("ok", "公式合法") : tag("bad", "不合法"),
      c.role !== "control" && plan.candidates.length > 1 ? el("div", {}, el("button", { class: "link note", onclick: () => { plan.candidates.splice(i, 1); drawPlan(); } }, "移除")) : null),
    el("code", { class: "mono" }, c.formula),
    c.validation.ok ? null : el("p", { class: "why bad" }, c.validation.error, " ", formulaHelp(c.validation.error_type))));

  const own = el("input", { type: "text", class: "mono", placeholder: "rank(ts_mean(volume, 5) / ts_mean(volume, 20))", "aria-label": "自定义公式" });
  const verdict = el("div", { class: "note", role: "status" });
  const addOwn = async () => {
    if (!own.value.trim()) return;
    const formula = own.value.trim();
    const check = await call("validate", { formula, dataset: plan.dataset });
    if (plan !== state.plan || own.value.trim() !== formula) return;
    if (check.error && check.ok === undefined || !check.ok) return verdict.replaceChildren(tag("bad", check.error), " ", formulaHelp(check.error_type));
    let n = 1;
    while (plan.candidates.some(c=>c.name==="own_"+n)) n++;
    plan.candidates.push({ name: "own_"+n, title: "自定义公式 "+n, formula, logic: "用户添加。", role: "candidate", controls: {}, source: "用户填写", validation: check });
    drawPlan();
  };
  const operators = el("details", {}, el("summary", {}, `可用的字段和算子（${state.status.operators.length} 个算子）`),
    data?.extra ? el("p", { class: "note" }, "附加字段：", Object.entries(data.extra).map(([name, label], i) => [i ? "、" : "", el("code", {}, name), ` ${label}`])) : null,
    table(["算子", "作用"], state.status.operators.map((o) => el("tr", {}, el("td", {}, el("code", {}, o.signature)), el("td", {}, o.about)))));

  const go = el("button", { class: "primary", disabled: !ready || !plan.candidates.some((c) => c.role !== "control"), onclick: () => busy(go, "正在检验…", startRun) }, "确认方案并开始检验");
  $("plan").replaceChildren(...[
    el("div", { class: "section-head" }, el("h1", { id: "plan-title" }, "确认检验方案"), el("button", { type: "button", class: "plain", onclick: invalidate }, "返回修改假设")),
    ready ? el("div", {}, el("small", { class: "kicker" }, "待检验假设"), el("p", { class: "statement" }, plan.hypothesis.statement),
      el("dl", { class: "pairs" }, el("dt", {}, "检验数据"), el("dd", {}, data?.name ?? plan.dataset), ...(plan.hypothesis.mechanism.startsWith("没有预设机制") ? [] : [el("dt", {}, "可能的机制"), el("dd", {}, plan.hypothesis.mechanism)]),
        ...(neutral && neutral.selected !== "none" ? [el("dt", {}, "中性化"), el("dd", {}, `剔除${neutral.options.find((o) => o.value === neutral.selected).label}的影响后再进行检验`)] : []),
        el("dt", {}, "判定为未通过的情形"), el("dd", {}, "样本内任一检查不合格，或样本外方向不一致、p 值高于 0.05。")))
      : el("p", { class: "statement" }, "请选择预期方向"),
    ...plan.notes.map((n) => el("p", { class: "hint" }, n)),
    // Everything already chosen stays folded; anything still missing is asked for openly.
    choices.length ? ready ? el("details", { id: "edit-choices", open: adjusting }, el("summary", {}, "调整方向、周期与中性化"), el("div", { class: "choices" }, choices)) : el("div", { class: "block choices" }, choices) : null,
    ready ? el("details", {id:"edit-formulas",open:editing || plan.candidates.some(c=>!c.validation.ok)}, el("summary", {}, `查看或添加公式（共 ${plan.candidates.length} 个）`), el("p", { class: "note" }, "判定标准：", plan.hypothesis.falsify), formulas,
      el("div", { class: "add" }, own, el("button", { type: "button", onclick: addOwn }, "加入公式")), verdict, operators) : null,
    ready && plan.related.length ? el("details", {}, el("summary", {}, "相关的历史实验"), el("ul", { class: "next" }, plan.related.map((r) => el("li", {},
      el("p", {}, el("code", {}, r.formula), el("br"), r.reason), el("button", { class: "link", onclick: () => openRun(r.run_id) }, STATUS[r.status][1]))))) : null,
    ready ? el("div", { class: "actions" }, go,
      plan.dataset === "cn30" ? el("button", { disabled: go.disabled, onclick: () => split(plan) }, "按 2024、2025 年分别检验") : null,
      el("span", { class: "note" }, plan.tried ? `该数据在此预测期下已检验 ${plan.tried} 个公式。尝试次数越多，p 值的要求越严格。` : "检验开始后，方向、公式和预测期不可更改。")) : null,
  ].filter(Boolean));
  annotate($("plan"));
}

// ---------- 3. run ----------
async function execute(plan, paint) {
  let record = await call("start", { plan });
  while (record.status === "running") {
    paint(record);
    record = await call("step", { run_id: record.run_id });
    await new Promise(requestAnimationFrame);
  }
  return record;
}

async function startRun() {
  if (!state.plan) return;
  state.selected = null;
  let first = true;
  const record = await execute(state.plan, running => {
    state.run = running;
    drawRun();
    if (first) window.scrollTo(0, 0);
    first = false;
  });
  await loadHistory();
  if (record.error) return complain(record.error);
  progress("run");
  if (location.hash !== "#lab") return toast("检验完成，可在“我的实验”中查看。");
  location.hash = record.run_id;
}

function split(source) {
  if (state.busy) return toast("请等当前检验结束。");
  confirmPair(source, {openDialog, busy, runBoth});
}

async function runBoth(plans) {
  const info = el("p", {role:"status"});
  openDialog("正在进行跨年对照", info, el("p", {class:"note"}, "请勿关闭此页面，完成后将同时显示两年的结果。"));
  const completed = [];
  for (const plan of plans) {
    if (completed.length) plan.parent_run_id = completed[0].run_id;
    const result = await execute(plan, record => {
      info.textContent = `${record.dataset.name}，正在检验第 ${record.results.filter(x => x.status !== "pending").length+1} / ${record.results.length} 个公式…`;
    });
    if (result.error || result.status !== "done") {
      await loadHistory();
      info.textContent = result.error || "检验中断，已完成的记录可在我的实验中查看。";
      if (!$("dialog").open) toast(info.textContent);
      return;
    }
    completed.push(result);
  }
  await loadHistory();
  progress("run");
  progress("pair");
  if (info.isConnected && $("dialog").open) {
    $("dialog").close();
    location.hash = "pair/" + completed.map(r=>r.run_id).join("/");
  } else toast("跨年对照完成，可在“我的实验”中查看。");
}

function openRun(id) {
  if (state.busy) return toast("当前操作还在进行。");
  if (location.hash === "#"+id) route();
  else location.hash = id;
}

async function readRun(id) {
  const record = await call("get", { run_id:id });
  if (location.hash !== "#"+id) return;
  if (record.error) return complain(record.error);
  state.run = record;
  state.selected = null;
  complain("");
  drawRun();
  window.scrollTo(0,0);
}

function drawRun() {
  const run = state.run, done = run.status === "done";
  const measured = run.results.filter((r) => r.in_sample);
  state.selected ??= (measured.find((r) => r.status === "passed") || measured.find((r) => r.role === "candidate") || run.results[0]).name;
  const finished = run.results.filter((r) => r.status !== "pending").length;
  const banner = done
    ? el("div", { class: `verdict ${run.conclusion.level}` }, el("h2", { id: "result-title" }, VERDICT[run.conclusion.level] ?? run.conclusion.title), el("p", {}, explain(run)))
    : el("div", { class: "verdict", role: "status" }, el("h2", { id: "result-title" }, `正在检验 ${finished} / ${run.results.length}`), el("p", {}, run.status === "running" ? "正在依次检验各公式。" : "本次检验未完成。"));

  const rows = run.results.map((r) => el("tr", { "aria-selected": String(r.name === state.selected), onclick: () => { state.selected = r.name; drawRun(); } },
    el("td", {}, el("button", { class: "link" }, r.title), r.reused_from ? el("span", { class: "because" }, `沿用实验 #${r.reused_from}`) : null),
    ...(r.stages || ["", "", "", ""].map(() => ({ state: "wait" }))).map((s, i) => el("td", { "data-label": ["合法", "可计算、无泄漏", "样本内", "样本外"][i] }, s.state === "wait" ? tag("wait", "等待") : tag(...GATE[s.state]))),
    el("td", {}, tag(...STATUS[r.status]), r.reason && r.role !== "control" ? el("span", { class: "because" }, r.reason) : null)));

  const pick = run.results.find((r) => r.name === state.selected);
  const pair = pairLink(run);
  const pro = el("details", { class: "technical", open: !done || read("pro", false), ontoggle: () => { if (done) put("pro", pro.open); } },
    el("summary", {}, "详细统计：全部公式、统计量与逐项检查"),
    el("div", { class: "block" }, el("h3", {}, "各公式的检验进度"), el("p", { class: "note" }, "点击表格中的公式可切换查看。带虚线的术语可点击查看定义。"),
      table(["公式", "合法", "可计算、无泄漏", "样本内", "样本外", "结果与原因"], rows, { class: "gates" })),
    pick?.in_sample ? drawDetail(run, pick) : pick?.status === "illegal" || pick?.status === "compute_failed"
      ? el("div", { class: "block" }, el("h3", {}, pick.title), el("p", { class: "mono" }, pick.formula), el("p", { class: "bad" }, pick.reason, " ",formulaHelp(pick.error_kind ?? pick.validation?.error_type))) : null,
    el("details", {}, el("summary", {}, "数据检查与运行信息"), drawProvenance(run)));
  $("result").replaceChildren(...[
    el("div", {class:"section-head"},el("p",{class:"asked"},run.question),
      el("span",{class:"note"},run.stored ? "预计算示例" : "编号 "+run.run_id)),
    banner,
    done && pick?.in_sample ? scorecard(run, pick) : null,
    done && pick ? portfolioBlock(run, pick) : null,
    el("p", { class: "meta" }, el("span", {}, run.dataset.name), el("span", {}, run.dataset.start+" 至 "+run.dataset.end), el("span", {}, `预期方向：${OUTCOME[run.answers.outcome]}；预测期：${span(run.spec)}`),
      run.spec.neutral ? el("span", {}, `已作${run.spec.neutral.map((k) => NEUTRAL[k]).join("和")}中性化`) : null,
      el("span", {}, `该数据累计检验 ${run.trials} 个公式`)),
    done && (run.dataset.kind==="synthetic" || run.dataset.id.startsWith("cn30")) ? el("p",{class:"note sample-note"},run.dataset.caution) : null,
    done ? el("div", { class: "actions" },
      el("a", {class:"act primary",href:"#lab",onclick:()=>fillMode("blank")}, "检验其他假设"),
      el("button", {onclick:()=>askAi(openDialog, resultPrompt(run, pick, explain(run)), "生成结果解读提问")}, "生成 AI 提问"),
      pair || (run.dataset.id==="cn30" ? el("button",{onclick:()=>split(run)},"按年份分别检验") : null),
      el("button", {onclick:()=>showReport(run)}, "导出报告"), saveButton(run.run_id)) : null,
    done && run.suggestions.length ? el("div", { class: "block" }, el("h2", {}, "后续检验建议"), el("ul", { class: "next" }, run.suggestions.map(drawSuggestion)), askModel(run)) : null,
    pro,
  ].filter(Boolean));
  step(3);
  if (done) annotate($("result"));
}

// Three plain rows before any table: the first part, the held-out part, and what is left after costs.
const NEUTRAL = { industry: "行业", size: "市值" };
const hold = (spec) => spec.horizon - (spec.skip ?? 0); // Days a group is held.
function scorecard(run, r) {
  const { in_sample: inside, out_sample: outside, after_cost: cost, stages } = r;
  const share = (stats) => `${stats.days} 个交易日中，${percent(stats.hit_rate)} 的交易日方向与假设一致；p 值 ${stats.p < 0.001 ? "小于 0.001" : stats.p.toFixed(3)}`;
  const row = (name, note, mark, text, value) => el("li", {}, el("div", { class: "score-name" }, el("b", {}, name), el("small", {}, note)), el("p", {}, text), el("strong", {}, value), mark);
  const money = (v) => `${signed(v * 100, 2)}%`;
  const last = outside ? cost?.out_sample : cost?.in_sample;
  const left = last && (last.gross <= 0 ? "扣除成本前，所选组的收益已低于同期平均。" : `扣除前，每 ${hold(run.spec)} 日超额收益为 ${money(last.gross)}，每期换手率为 ${percent(last.turnover)}。`);
  const trace = cumulativeTrace(run, r), boundary = Math.floor(run.dates.length * run.spec.in_sample);
  return el("div", { class: "scorecard" },
    el("ol", {},
      row("样本内 RankIC", "较早的 60% 交易日", r.role === "control" ? tag("none", "对照") : tag(...GATE[stages[2].state]), share(inside), signed(inside.rank_ic)),
      row("样本外 RankIC", "较晚的 40% 交易日", outside ? tag(...GATE[stages[3].state]) : tag("none", "未进行"), outside ? share(outside) : "样本内未通过，未进行样本外检验。", outside ? signed(outside.rank_ic) : "—"),
      last ? row("扣除成本后的超额收益", `${outside ? "样本外" : "样本内"}，单边成本按 ${(run.spec.cost * 100).toFixed(1)}% 估算`, tag("none", "仅供参考"), left, money(last.net)) : null),
    el("figure", {}, el("figcaption", {}, `“${r.title}”的累计 RankIC`, el("small", {}, `假设成立时，曲线应持续${r.direction > 0 ? "上升" : "下降"}。RankIC 衡量排名相关性，不代表投资收益。`)),
      lineChart({ dates: run.dates, values: trace, height: 220, zero: true, format: (v) => String(+v.toFixed(1)), label: `${r.title} 累计 RankIC`, phases: true,
        split: { index: boundary, text: outside ? "样本外" : "样本外（未检验）" }, tip: (i) => [run.dates[i], `累计 ${signed(trace[i], 2)}`] })));
}

function drawDetail(run, r) {
  const inside = r.in_sample, outside = r.out_sample, spec = run.spec;
  const both = (key, format) => el("dd", {}, format(inside[key]), el("small", {}, outside ? `样本外 ${format(outside[key])}` : "样本外未进行"));
  const daily = r.daily_rank_ic;
  const cumulative = cumulativeTrace(run,r);
  const answer = el("div");
  const boundary = Math.floor(run.dates.length * spec.in_sample);
  const expected = r.direction > 0 ? "上升" : "下降";
  const chart = lineChart({
    dates: run.dates, values: cumulative, zero: true, format: (v) => v.toFixed(Math.abs(v) >= 10 || v === 0 ? 0 : 1), label: `${r.title} 累计 RankIC，可拖选`,
    phases: true, split: { index: boundary, text: outside ? "此后为样本外" : "样本外未进行" },
    tip: (i) => [run.dates[i], `累计 ${signed(cumulative[i], 2)}`, `当日 RankIC ${signed(daily[i], 3)}`],
    onSelect: run.stored ? undefined : async (start, end) => {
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
      el("figure", {}, el("figcaption", {}, "累计 RankIC", el("small", {}, `假设成立时应持续${expected}。${run.stored?"预计算示例，仅供查看。":"拖选一段可查看当时的情况。"}`)), chart, answer),
      el("figure", {}, el("figcaption", {}, "按因子值分组后的平均涨跌", el("small", {}, `${span(spec)}，相对全体平均。不是策略收益。`)), groupChart({ series, label: `${r.title} 分组结果` }),
        series.length > 1 ? el("div", { class: "legend" }, el("span", {}, el("i", { class: "k1" }), "样本内"), el("span", {}, el("i", { class: "k2" }), "样本外")) : el("p", { class: "note" }, "仅样本内"))),
    regressionBlock(run, r),
    r.after_cost ? drawRobust(run, r) : null,
    r.checks?.length ? el("div", { class: "block" }, el("h3", {}, "逐项检查"), table(["检查", "结果", "实际", "要求"], r.checks.map((c) => el("tr", {},
      el("td", {}, el("details",{class:"check-why"},el("summary",{},c.label),el("p",{class:"note"},checkHelp(c.id)))), el("td", {}, tag(c.passed ? "ok" : "bad", c.passed ? "通过" : "不通过")), el("td", {}, c.value), el("td", {}, c.need))))) : null,
    el("details", {}, el("summary", {}, "字段、算子与分组数字"),
      el("dl", { class: "pairs" }, el("dt", {}, "使用字段"), el("dd", {}, r.validation.used_variables.join("、")), el("dt", {}, "使用算子"), el("dd", {}, r.validation.used_operators.join("、") || "无"),
        el("dt", {}, "防泄漏测试"), el("dd", {}, `改动 ${r.leakage_cut} 之后的全部数据，之前的因子值没有变化。`), el("dt", {}, "预热"), el("dd", {}, `前 ${r.warmup_days} 日没有因子值`)),
      table(["区间", ...inside.group_excess.map((_, i) => ({ text: `第 ${i + 1} 组`, num: true }))], series.map((s) => el("tr", {}, el("td", {}, s.name), s.values.map((v) => el("td", { class: "num" }, `${signed(v * 100, 2)}%`)))))));
}

// Descriptions the engine adds next to the verdict. None of them is a condition for passing.
function drawRobust(run, r) {
  const money = (v) => v === null ? "—" : `${signed(v * 100, 2)}%`, { horizon, cost } = run.spec;
  const parts = [["样本内", r.after_cost.in_sample], ["样本外", r.after_cost.out_sample]].filter(([, c]) => c);
  const num = (text) => ({ text, num: true });
  const good = r.quarters.filter((q) => q.rank_ic * r.direction > 0).length;
  return el("div", { class: "block robust" }, el("h3", {}, "稳健性与交易成本"), el("p", { class: "note" }, "以下三项仅供参考，不参与判定。"),
    el("div", { class: "robust-grid" },
      el("div", {}, el("h4", {}, "交易成本估算"), table(["区间", num("超额收益"), num("每期换手率"), num("扣除成本后"), num("盈亏平衡成本")], parts.map(([name, c]) => el("tr", {}, el("td", {}, name),
        ...[money(c.gross), percent(c.turnover), money(c.net), c.break_even === null ? "—" : `${(c.break_even * 100).toFixed(2)}%`].map((v) => el("td", { class: "num" }, v))))),
        el("p", { class: "note" }, `所选组每 ${hold(run.spec)} 日调整一次，买入、卖出成本各按 ${(cost * 100).toFixed(1)}% 估算。单边成本超过“盈亏平衡成本”时，超额收益为负。`)),
      el("div", {}, el("h4", {}, "不同预测期的 RankIC"), table(r.decay.map((d) => num(`${d.horizon} 日`)), [el("tr", {}, r.decay.map((d) => el("td", { class: `num${d.horizon === horizon && !run.spec.skip ? " ok" : ""}` }, signed(d.rank_ic))))]),
        el("p", { class: "note" }, "均为样本内数值。如需采用其他预测期，应作为新假设另行检验。")),
      el("div", {}, el("h4", {}, `分季度 RankIC（${r.quarters.length} 个区间中，${good} 个方向与假设一致）`), el("ul", { class: "quarters" }, r.quarters.map((q) => el("li", { class: q.rank_ic * r.direction > 0 ? "hit" : "", title: `${q.days} 个交易日` },
        el("small", {}, q.quarter, q.outside ? " 样本外" : ""), el("b", {}, signed(q.rank_ic, 3))))), el("p", { class: "note" }, "若结果主要来自个别季度，说明该因子的稳定性不足。"))));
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
    if (!reply.suggestions.some((s) => s.id.startsWith("model_"))) return toast("模型没有提出新的建议。");
    state.run = { ...run, suggestions: reply.suggestions };
    drawRun();
  }) }, "让模型再提几条建议");
  return button;
}

function drawSuggestion(s) {
  const action = s.patch && !(state.status.offline && (s.patch.dataset || state.run.dataset.id).startsWith("api-")) && el("button", { onclick: () => busy(action, "准备中…", () => requestPlan({
    question: state.run.question, dataset: state.run.dataset.id, mode: "rules", answers: state.run.answers, ...s.patch, parent_run_id: state.run.run_id,
  })) }, "按此准备下一轮");
  return el("li", {}, el("div", {}, el("strong", {}, s.title), el("p", {}, s.why)), action || el("span"));
}

function reuse(run) {
  const available = [...$("dataset").options].some(o=>o.value===run.dataset.id);
  startIdea(run.question, available?run.dataset.id:"cn30", run.mode);
  if (!available) toast("原始行情不可用，已改选内置 A 股样本。");
}

async function showReport(run) {
  const id=run.run_id;
  const reply = await call("report", { run_id:id });
  if (reply.error) return complain(reply.error);
  const markdown = reply.markdown;
  const copy = el("button", { onclick: async () => {
    try { await navigator.clipboard.writeText(markdown); copy.textContent = "已复制"; } catch { copy.textContent = "复制失败，请手动选择"; }
  } }, "复制全文");
  openDialog("研究报告", el("p", { class: "note" }, "由实验记录直接生成，没有经过模型改写。"), el("pre", { class: "report", tabindex: 0 }, markdown),
    el("div", { class: "actions" }, el("button", { class: "primary", onclick: () => save(`${id}.md`, markdown, "text/markdown") }, "下载 Markdown"), copy), exportTools(run,state.selected));
}

// ---------- history ----------
async function loadHistory() {
  const reply = await call("history");
  state.runs = reply.runs || [];
}

function compareRuns(ids) {
  const [a, b] = ids.map((id) => state.runs.find((r) => r.run_id === id));
  const lead = (r, f) => (r.lead ? f(r.lead) : "—");
  const lines = [
    ["问题", (r) => r.question], ["数据", (r) => r.dataset], ["预期方向", (r) => OUTCOME[r.answers.outcome]], ["预测期", (r) => span(r)], ["回看期", (r) => (r.answers.lookback ? `${r.answers.lookback} 日` : "—")],
    ["当时累计尝试", (r) => `${r.trials} 个公式`], ["首个候选", (r) => lead(r, (l) => l.title)], ["公式", (r) => lead(r, (l) => l.formula)], ["状态", (r) => lead(r, (l) => STATUS[l.status][1])],
    ["样本内 RankIC", (r) => lead(r, (l) => signed(l.rank_ic, 3))], ["t 值", (r) => lead(r, (l) => signed(l.t, 2))], ["样本外 RankIC", (r) => lead(r, (l) => (l.out === null ? "未进行" : signed(l.out, 3)))], ["结论", (r) => r.title],
  ];
  openDialog("对比两次实验", el("p", { class: "note" }, "加粗的行有差别。两次实验的数据或预测期不同时，RankIC 不能直接比大小。"),
    table(["", a.run_id, b.run_id], lines.map(([name, read]) => el("tr", { class: read(a) !== read(b) && "differs" }, el("td", {}, name), el("td", {}, read(a)), el("td", {}, read(b))))));
}


// ---------- navigation ----------
function showView(name) {
  const view = $(name+"-view");
  for (const page of document.querySelectorAll("#content > div")) page.hidden = page !== view;
  $("menu").setAttribute("aria-expanded","false");
  $("nav").classList.remove("expanded");
  for (const item of document.querySelectorAll("#nav a")) {
    const active = { guide: "home", ideas: "learn" }[name] ?? name;
    if (item.hash === "#"+active) item.setAttribute("aria-current","page");
    else item.removeAttribute("aria-current");
  }
  window.scrollTo(0,0);
  return view;
}

function startIdea(question, dataset="cn30", mode="rules") {
  if (state.busy) return toast("当前操作还在进行。");
  if (!focusRange) $("from-chart").open=false;
  invalidate();
  $("question").value=question;
  fillMode(question ? "hand" : "blank");
  $("dataset").value=[...$("dataset").options].some(o=>o.value===dataset)?dataset:"cn30";
  $("source").value=[...$("source").options].some(o=>o.value===mode)?mode:"rules";
  describeChoice();
  if (location.hash!=="#lab") history.pushState(null,"","#lab");
  showView("lab");
  if (!focusRange && !$("from-chart").open) $("question").focus({preventScroll:true});
}

function inspect(asset,start,end) {
  if (state.busy) return toast("当前操作还在进行。");
  focusRange = {asset,start,end};
  startIdea("");
  // An already open picker is refreshed by describeChoice, otherwise its toggle does it.
  $("from-chart").open = true;
  $("from-chart").querySelector("summary").focus({preventScroll:true});
}

function pairLink(record) {
  const second = record.dataset.id==="cn30-2025" ? record.run_id :
    state.runs.find(r=>r.parent_run_id===record.run_id && r.dataset==="沪市 30 只 · 2025 年")?.run_id;
  const first = second===record.run_id ? record.parent_run_id : record.run_id;
  if (!first || !second || !record.notes?.some(n=>n.startsWith("跨年对照"))) return null;
  return el("a",{class:"act outline",href:"#pair/"+first+"/"+second},"回看跨年对照");
}

// From the home page or the handbook straight to the second step.
function check(question) {
  startIdea(question);
  submitQuestion($("ask-form").querySelector(".primary"));
}

function tryFormula({ title, formula, question }) {
  if (question) return check(question);
  const text = `“${title}”这条公式有用吗？`;
  startIdea(text);
  busy($("ask-form").querySelector(".primary"), "处理中…", () => requestPlan({ question: text, dataset: "cn30", mode: "rules", formula, title, answers: {} }));
}

const actions = { compare: compareRuns, check, tryFormula, startIdea, inspect, split, startGuide:()=>{ location.hash="guide"; }, progress };
async function route() {
  if ($("dialog").open) $("dialog").close();
  const hash = location.hash.slice(1) || "home";
  const [section,left,right] = hash.split("/");
  const catalog = transport.catalog;
  if (section==="pair") {
    const pair = await Promise.all([left,right].map(run_id=>call("get",{run_id})));
    if (hash !== location.hash.slice(1)) return;
    if (isPair(...pair)) {
      const root=showView("guide");
      root.replaceChildren(pairView(...pair));
      annotate(root);
      return;
    }
    toast("找不到这两条配对实验，请从我的实验重新打开。");
    return bookPage(showView("book"),state.runs,actions);
  }
  if (section==="data") {
    drawData();
    showView("data");
    if (left && !state.status.offline) (left==="model" ? modelDialog : marketDialog)();
    if (left) history.replaceState(null,"","#data"); // So the same link works again.
    return;
  }
  if (section==="learn") return renderLearn(showView("learn"),actions,state.status);
  if (section==="ideas") return ideaPage(showView("ideas"),catalog,actions,left,state.status.offline);
  if (section==="guide") return guidePage(showView("guide"),catalog,actions,Number(left)||1);
  if (section==="about") return aboutPage(showView("about"),state.status.offline,state.status.spec);
  if (section==="book") return bookPage(showView("book"),state.runs,actions);
  if (section==="lab" || state.runs.some(r=>r.run_id===hash) || /^R\d+-[a-f0-9]+$/.test(hash)) {
    showView("lab");
    if (section==="lab") {
      if (!state.busy && $("plan").hidden) step(1);
      return;
    }
    return readRun(hash);
  }
  const home = $("home-view");
  if (home.hidden || !home.hasChildNodes()) {
    showView("home");
    if (!home.hasChildNodes()) homePage(home,catalog,actions,state.status);
  }
  window.scrollTo(0,0);
}

initTheme();
document.querySelector(".skip").onclick = event=>{event.preventDefault(); $("content").focus();};
await transport.connect(({ text }) => { $("runtime").textContent = text; });
state.status = await call("status");
if (state.status.error) {
  $("loading").replaceChildren(state.status.error,el("button",{onclick:()=>location.reload()},"重新连接"));
} else {
  setupAsk();
  await loadHistory();
  $("loading").hidden = true;
  window.addEventListener("hashchange",route);
  document.addEventListener("click",event=>{
    const link = event.target.closest('a[href^="#home"]');
    if (link && link.hash===location.hash && !event.defaultPrevented && !event.metaKey &&
        !event.ctrlKey && !event.shiftKey && !event.altKey) {
      event.preventDefault();
      route();
    }
  });
  await route();
}
