// Ready-made questions for any AI assistant. Text is copied, never sent from here.
import { el, signed } from "./dom.js";

const RULES = "我是量化投资初学者，没有编程基础。请用准确、易懂的语言回答，专业术语首次出现时请给出定义。不确定的内容请明确说明，不要编造。不要给我买卖建议。";

export function errorPrompt(message) {
  return `${RULES}\n\n我在用 AlphaLens，一个用历史行情检验选股假设的工具。页面显示以下提示：\n「${message}」\n\n请告诉我：\n1. 该提示的含义。\n2. 可能的原因，按可能性从高到低排列，最多三条。\n3. 建议的处理步骤。如需补充信息，请先向我提问。`;
}

export function resultPrompt(run, row, summary) {
  const checks = (row?.checks ?? []).map((c) => `- ${c.label}：${c.passed ? "通过" : "未通过"}，实际 ${c.value}，要求 ${c.need}`).join("\n");
  const stat = (name, s) => `${name}：RankIC ${signed(s.rank_ic, 3)}，共 ${s.days} 天`;
  const numbers = [row?.in_sample && stat("前 60% 行情（样本内）", row.in_sample), row?.out_sample ? stat("后 40% 行情（样本外）", row.out_sample) : "后 40% 行情（样本外）：未进行"].filter(Boolean).join("\n");
  const held = row?.portfolio?.out_sample ? ["样本外", row.portfolio.out_sample] : row?.portfolio?.in_sample && ["样本内", row.portfolio.in_sample];
  const rate = (v) => `${signed(v * 100, 1)}%`;
  const nav = held ? `\n组合回测（${held[0]}，扣除成本后，不参与判定）：年化收益 ${rate(held[1].portfolio.annual)}，等权基准 ${rate(held[1].market.annual)}，最大回撤 ${rate(held[1].portfolio.drawdown)}` : "";
  return `${RULES}\n\n我使用 AlphaLens 检验了一个选股假设，结果如下。\n\n假设：${run.question}\n行情：${run.dataset.name}，${run.dataset.start} 至 ${run.dataset.end}\n公式：${row?.formula ?? "无"}\n${numbers}${nav}\n系统的结论：${summary}\n${checks ? `\n每项检查：\n${checks}\n` : ""}\n请依次说明：\n1. 该结论的含义，可举例说明。\n2. 未达标的检查项及原因；如已通过，请说明依据。\n3. 该结果不能说明什么。\n4. 一项后续检验建议。`;
}

export async function copyText(area) {
  try { await navigator.clipboard.writeText(area.value); return true; } catch { area.focus(); area.select(); }
  try { return document.execCommand("copy"); } catch { return false; }
}

export function askAi(openDialog, prompt, title) {
  const area = el("textarea", { rows: 14, "aria-label": "提问内容" });
  area.value = prompt;
  const status = el("span", { class: "note", role: "status" });
  openDialog(title, el("p", { class: "note" }, "复制以下内容，粘贴至豆包、DeepSeek、Kimi、ChatGPT 或 Claude。AlphaLens 不会自动发送。"), area,
    el("div", { class: "actions" }, el("button", { type: "button", class: "primary", onclick: async () => {
      status.textContent = await copyText(area) ? "已复制。" : "浏览器限制自动复制，文本已选中，请手动复制。";
    } }, "复制"), status));
}
