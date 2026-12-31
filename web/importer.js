// Bring in a local file: read it, show what each column was taken for, then load it.
import { el, tag } from "./dom.js";

// Chinese databases and spreadsheets often save GB18030, everything else is UTF-8.
export async function readText(file) {
  const bytes = await file.arrayBuffer();
  try { return new TextDecoder("utf-8", { fatal: true }).decode(bytes); } catch { return new TextDecoder("gb18030").decode(bytes); }
}

const head = (text) => text.split("\n", 200).join("\n");

export async function importer(file, { call, status, openDialog, busy, close, loaded, dataset }) {
  if (/\.(xlsx?|xlsm)$/i.test(file.name)) return { error: "暂不支持 Excel 格式。请在 Excel 中选择“另存为”，保存为 CSV 后重新导入。" };
  if (file.size > 50e6) return { error: "文件不能超过 50 MB。可按股票池或日期拆分后再导入。" };
  const csv = await readText(file);
  const found = await call("inspect_csv", { csv: head(csv) });
  if (found.error) return found;

  const picks = found.columns.map((c) => {
    const select = el("select", { "aria-label": `${c.name} 的含义` }, el("option", { value: "" }, "不导入"), el("option", { value: "custom" }, `自定义字段（${c.field}）`),
      found.targets.map((t) => el("option", { value: t.id }, t.label)));
    select.value = c.target;
    return select;
  });
  const kind = el("select", { onchange: () => draw() }, el("option", { value: "prices" }, "行情数据：包含开高低收与成交量"), el("option", { value: "extra" }, "附加数据：与已有行情按日期和代码合并"));
  kind.value = found.kind === "prices" ? "prices" : "extra";
  const bases = status.datasets.filter((d) => d.kind !== "synthetic" && !/^cn30-/.test(d.id));
  const base = el("select", {}, bases.map((d) => el("option", { value: d.id }, d.name)));
  if (bases.some((d) => d.id === dataset)) base.value = dataset;
  const how = el("select", {}, el("option", { value: "sum" }, "计数类（如发帖数）：非交易日的数值累加至下一交易日，无记录按 0 计"), el("option", { value: "last" }, "状态类（如估值）：沿用最近一次已公布的数值"));
  how.value = found.counts ? "sum" : "last";
  const attached = el("div", { class: "form" }, el("label", {}, "合并至行情", base), el("label", {}, "数据类型", how));
  const problem = el("p", { class: "alert", role: "alert", hidden: true });
  const draw = () => { attached.hidden = kind.value !== "extra"; };
  const go = el("button", { type: "button", class: "primary", onclick: () => busy(go, "正在导入…", async () => {
    problem.hidden = true;
    const columns = Object.fromEntries(found.columns.map((c, i) => [c.name, picks[i].value]));
    const common = { csv, name: file.name.replace(/\.[^.]+$/, "").slice(0, 80), columns };
    const reply = await (kind.value === "extra" ? call("attach", { ...common, dataset: base.value, how: how.value }) : call("upload", common));
    if (reply.error) { problem.textContent = reply.error; problem.hidden = false; return; }
    await loaded(reply.id);
    const names = Object.entries(reply.extra);
    body.replaceChildren(el("p", { class: "statement" }, `已载入 ${reply.assets} 只标的、${reply.days} 个交易日，${reply.start} 至 ${reply.end}。`),
      names.length ? el("p", {}, "可在公式中使用的附加字段：", names.map(([name, label], i) => [i ? "、" : "", el("code", {}, name), `（${label}）`])) : "",
      el("ul", { class: "checks" }, reply.checks.map((c) => el("li", {}, tag(c.status === "pass" ? "ok" : "warn", c.label), " ", c.detail))),
      el("div", { class: "actions" }, el("button", { type: "button", class: "primary", onclick: () => close("lab") }, "开始检验")));
  }) }, "确认导入");
  const body = el("div", {}, el("p", { class: "note" }, "请核对各列的含义。文件仅在本机读取，不会上传。"),
    el("div", { class: "form" }, el("label", {}, "文件用途", kind)),
    el("div", { class: "scroll" }, el("table", { class: "columns-map" }, el("thead", {}, el("tr", {}, ["列名", "示例", "含义"].map((h) => el("th", {}, h)))),
      el("tbody", {}, found.columns.map((c, i) => el("tr", {}, el("td", {}, el("b", {}, c.name)), el("td", {}, el("code", {}, c.sample.at(-1) ?? "（空）")), el("td", {}, picks[i])))))),
    found.kind === "prices" ? null : el("p", { class: "note" }, `未识别到${found.missing.join("、")}。如该文件为行情数据，请手动指定对应的列。`),
    attached, problem, el("div", { class: "actions" }, go));
  draw();
  openDialog(`导入文件：${file.name}`, body);
  return {};
}
