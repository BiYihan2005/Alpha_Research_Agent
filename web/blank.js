// The fill-in sentence, shared by the home page and the first step of a check.
import { el } from "./dom.js";

const FEATURES = ["跌幅较大", "涨幅较大", "波动较小", "波动较大", "放量滞涨", "放量上涨", "放量下跌", "缩量上涨", "缩量下跌"];

export function blank(onchange = () => {}, noun = "股票") {
  const select = (label, items) => el("select", { "aria-label": label, onchange }, items.map((t) => el("option", { value: t }, t)));
  const before = select("回看期（交易日）", [5, 10, 20]), after = select("预测期（交易日）", [5, 1, 10, 20]);
  const feature = select("观察条件", FEATURES), outcome = select("预期方向", ["跑赢", "跑输"]);
  return {
    values: () => [before, feature, after, outcome].map((s) => s.value),
    fill: (values) => [before, feature, after, outcome].forEach((s, i) => { s.value = values[i]; }),
    text: () => `过去 ${before.value} 日${feature.value}的${noun}，未来 ${after.value} 日会${outcome.value}其他${noun}吗？`,
    node: el("p", { class: "sentence" }, "过去 ", before, " 日", feature, `的${noun}，`, el("br"), "未来 ", after, " 日会", outcome, `其他${noun}吗？`),
  };
}
