// Portfolio backtest and Fama-MacBeth tables. Every number comes from the record; nothing is computed here.
import { lineChart } from "./charts.js";
import { el, percent, signed, table } from "./dom.js";

const PARTS = [["样本内", "in_sample"], ["样本外", "out_sample"]];
const opened = (block) => PARTS.map(([name, key]) => [name, block?.[key]]).filter(([, v]) => v);
const share = (v, digits = 1) => (v === null || v === undefined ? "—" : `${signed(v * 100, digits)}%`);
const right = (text) => ({ text, num: true });
const cells = (values) => values.map((v) => el("td", { class: "num" }, v));

export function portfolioBlock(run, r) {
  const parts = opened(r.portfolio);
  if (!parts.length) return null; // Controls, short samples and records from older engines.
  const { groups, cost } = run.spec;
  const end = r.direction > 0 ? "最高" : "最低";
  const chart = ([name, p]) => {
    const dates = run.dates.slice(p.first, p.first + p.nav.length);
    return el("figure", {}, el("figcaption", {}, `${name}净值`, el("small", {}, `${p.start} 至 ${p.end}，调整 ${p.rebalances} 次`)),
      lineChart({ dates, values: p.nav, reference: p.benchmark, height: 200, format: (v) => String(+v.toFixed(2)), label: `${name}组合净值与等权基准`,
        tip: (i) => [dates[i], `所选组 ${p.nav[i].toFixed(3)}`, `等权基准 ${p.benchmark[i].toFixed(3)}`] }));
  };
  const row = (name, who, s, excess) => el("tr", {}, el("td", {}, name), el("td", {}, who),
    cells([share(s.total), share(s.annual), excess === null ? "—" : share(excess), share(s.volatility).replace("+", ""), s.sharpe === null ? "—" : signed(s.sharpe, 2), share(s.drawdown)]));
  return el("section", { class: "block portfolio" }, el("h2", {}, "组合回测"),
    el("p", { class: "note" }, `每 ${parts[0][1].holding} 个交易日调整一次，等权持有因子值${end}的 1/${groups} 标的，次日开盘成交，买入、卖出成本各按 ${(cost * 100).toFixed(1)}% 计算。等权基准包含同期全部可排序标的，不计成本。仅供参考，不参与判定。`),
    el("div", { class: `portfolio-charts${parts.length > 1 ? " two" : ""}` }, parts.map(chart)),
    el("div", { class: "legend" }, el("span", {}, el("i", { class: "k2" }), "所选组（扣除成本后）"), el("span", {}, el("i", { class: "ref" }), "等权基准")),
    table(["区间", "组合", ...["累计收益", "年化收益", "年化超额", "年化波动", "夏普比率", "最大回撤"].map(right)],
      parts.flatMap(([name, p]) => [row(name, "所选组", p.portfolio, p.excess_annual), row(name, "等权基准", p.market, null)])),
    el("p", { class: "note" }, parts.map(([name, p]) => `${name}平均持有 ${Math.round(p.size)} 个标的，每期换手率 ${percent(p.turnover)}`).join("；"),
      `。未模拟滑点${run.dataset.noun === "币种" ? "" : "、停牌、涨跌停"}和融券限制。`, parts.length < 2 ? "样本外检验未进行，故不显示样本外净值。" : ""));
}

export function regressionBlock(run, r) {
  const parts = opened(r.regression).filter(([, models]) => models.length);
  if (!parts.length) return null;
  const rows = parts.flatMap(([name, models]) => models.flatMap((model, i) => model.rows.map((x, k) => el("tr", {},
    el("td", {}, k ? "" : `${name}（${i + 1}）`), el("td", {}, x.name),
    cells([share(x.coefficient, 3), signed(x.t, 2), x.p < 0.001 ? "< 0.001" : x.p.toFixed(3)]),
    el("td", {}, k ? "" : model.industry ? "已控制" : "未控制"), cells(k ? ["", ""] : [model.days, percent(model.r2)])))));
  return el("div", { class: "block regression" }, el("h3", {}, "Fama-MacBeth 回归"),
    el("p", { class: "note" }, "每日以预测期收益对标准化后的变量作横截面回归，再检验系数的时间序列均值。模型（1）仅含因子，模型（2）加入对照条件、市值和行业（以数据包含的字段为准）。仅供参考，不参与判定。"),
    table(["区间与模型", "变量", right("系数"), right("t 值"), right("p 值"), "行业", right("天数"), right("平均 R²")], rows),
    el("p", { class: "note" }, `系数为变量提高一个标准差所对应的预测期收益。t 值使用 Newey-West 调整（滞后 ${run.spec.horizon} 日），p 值为双侧。${Object.keys(r.controls ?? {}).length ? "因子与对照条件高度相关时，模型（2）的单个系数不宜单独解读。" : ""}`));
}
