import { el, signed, tag } from "./dom.js";
import { explain } from "./explain.js";

// A pair is two ordinary engine runs. Preserve the whole candidate set including
// controls and invalid candidates. Never call the planner again between years.
export function pairPlans(source) {
  const replay = Array.isArray(source.results);
  const plan = {
    status:"ready", question:source.question, choices:source.choices,
    hypothesis:source.hypothesis, mode:source.mode, source:source.source,
    horizon:replay ? source.spec.horizon : source.horizon,
    skip:replay ? source.spec.skip : source.skip,
    source_hint:source.source_hint, repairs:source.repairs,
    parent_run_id:replay ? source.run_id : source.parent_run_id,
    notes:[...(source.notes||[]),"跨年对照只描述两段历史，不提供新的独立验证。"],
    candidates:(replay?source.results:source.candidates).map(
      ({name,title,formula,logic,role,controls,source})=>({name,title,formula,logic,role,controls,source}))
  };
  return [2024,2025].map(year=>({...plan,dataset:"cn30-"+year}));
}

export function confirmPair(source, {openDialog,runBoth,busy}) {
  const plans=pairPlans(source);
  const button=el("button",{class:"primary",onclick:()=>busy(button,"正在准备…",()=>runBoth(plans))},"确认并分别检验");
  openDialog("跨年对照",el("p",{class:"statement"},source.hypothesis.statement),
    el("p",{class:"lede"},"使用同一组沪市股票，分别检验 2024 年和 2025 年的日线。两次检验各自从年初开始计算，并各自划分 40% 作为样本外。"),
    el("div",{class:"pair-list"},plans[0].candidates.map(c=>el("div",{},el("b",{},c.title),el("code",{},c.formula)))),
    el("p",{class:"hint"},"方向、公式和预测期一起锁定。若已使用过这两年的数据，结果仅可用于比较历史差异，不构成新的独立证据。"),
    el("div",{class:"actions"},button,el("span",{class:"note"},"将生成两条本地实验记录。")));
}

export function isPair(a,b) {
  const signature = r => JSON.stringify([r.question, r.spec.horizon, r.spec.skip, r.answers.outcome,
    r.results.map(x=>[x.formula,x.direction,x.role,x.controls])]);
  return a?.status==="done" && b?.status==="done" && a.dataset.id==="cn30-2024" && b.dataset.id==="cn30-2025"
    && b.parent_run_id===a.run_id && signature(a)===signature(b);
}

export function pairView(a,b) {
  const styles={passed:["ok","通过"],failed:["bad","未通过"],insufficient:["warn","证据不足"],illegal:["bad","公式不合法"],compute_failed:["bad","无法计算"]};
  const card=r=>el("section",{class:"evidence"},el("b",{},r.dataset.start.slice(0,4)+" 年 · "+r.dataset.days+" 个交易日"),
    el("h3",{},r.conclusion.title),el("p",{},explain(r)),el("a",{href:"#"+r.run_id},"查看这一年 →"));
  const cell=r=>el("div",{},tag(...styles[r.status]),el("p",{},"样本内 ",signed(r.in_sample?.rank_ic),
      " · 样本外 ",r.out_sample?signed(r.out_sample.rank_ic):"未进行"));
  const matches=a.results.map((x,i)=>[x,b.results[i]]).filter(([x])=>x.role!=="control");
  const common=matches.filter(([x,y])=>x.status==="passed"&&y.status==="passed");
  const title=common.length?"两年都通过的候选有 "+common.length+" 个":"没有同一个候选在两年里都通过";
  return el("article",{class:"guide-sheet"},
    el("div",{class:"section-head"},el("b",{class:"eyebrow"},"跨年对照　/　同一组沪市 A 股"),el("a",{href:"#book"},"我的实验 →")),
    el("h1",{},title),el("p",{class:"lede"},a.hypothesis.statement),
    el("div",{class:"evidence-grid"},card(a),card(b)),
    el("h2",{},"逐个对照同一公式"),
    el("p",{class:"note"},"以下为 RankIC。每年独立初筛，未通过样本内检查的公式不进行样本外检验。"),
    matches.map(([x,y])=>el("div",{class:"pair-item"},el("strong",{},x.title),el("code",{},x.formula),
      el("div",{},el("div",{},el("b",{},"2024"),cell(x)),el("div",{},el("b",{},"2025"),cell(y))))),
    el("p",{class:"hint"},`两个年份的累计尝试分别为 ${a.trials} 和 ${b.trials} 个公式，门槛可能不同。每年都要重新预热，不能把两年的数字平均成全期结论。样本存在幸存者偏差，仅作历史对照。`),
    el("div",{class:"actions"},el("a",{class:"act primary",href:"#lab"},"检验其他假设"),el("a",{href:"#learn/lessons"},"样本外检验的作用")));
}
