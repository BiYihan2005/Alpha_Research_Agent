import { $, el, signed, svg, tag } from "./dom.js";
import { homePage as drawOverview } from "./overview.js";
import { annotate, explain } from "./explain.js";
import { cumulativeTrace, lineChart } from "./charts.js";
import { learnHead } from "./learn.js";
import { talkPage } from "./community.js";
import { portfolioBlock } from "./portfolio.js";

const icons = {
  lab:"M4 3h10a3 3 0 013 3v15H7a3 3 0 01-3-3V3ZM8 3v18m10-16 2 2v14h-2",
  bars:"M5 20v-8M12 20V4M19 20v-5",
  go:"M4 5v14m5-14v14l12-7Z",
  list:"M3 5h18M3 10h14M3 15h11M3 20h7",
  menu:"M3 5h18M3 12h18M3 19h18",
  pages:"M12 6C8 3 5 4 2 5v14c4-1 7-1 10 1 3-2 6-2 10-1V5c-4-1-7-1-10 1Zm0 0v14",
  doc:"M6 2h8l5 5v15H6ZM14 2v6h5M9 12h7m-7 5h5",
  down:"m6 9 6 6 6-6",
  calendar:"M3 5h18v16H3ZM7 3v4m10-4v4M3 10h18m-14 4h2m3 0h2m-7 3h2",
  globe:"M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M2 12h20M12 2C6 6 6 18 12 22c6-4 6-16 0-20",
  bulb:"M9 17Q2 12 6 6C12-2 25 7 15 17ZM9 20h6m-5 2h4",
  github:"M8 21v-3c-4 .8-4-2-6-2.5M16 21v-3.4a4 4 0 0 0-1-2.6c3-.3 6-1.6 6-6a6 6 0 0 0-1.6-4c.2-.8.2-2-.2-3-1.5-.2-3.3.9-4.1 1.4a14 14 0 0 0-6.2 0C8 2.9 6.4 1.8 4.8 2c-.4 1-.4 2.2-.2 3A6 6 0 0 0 3 9c0 4.4 3 5.7 6 6-.6.8-1 1.3-1 2.6",
  moon:"M20.6 13A9 9 0 0 1 11 3.4 9 9 0 1 0 20.6 13Z",
  sun:"M16.5 12a4.5 4.5 0 1 1-9 0 4.5 4.5 0 1 1 9 0M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.5 1.5m11 11L19 19M5 19l1.5-1.5m11-11L19 5",
  book:"M5 3h14v18l-7-4-7 4Z",
  play:"M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M10 8.7l5 3.3-5 3.3Z",
  write:"m4 16-1 5 5-1L21 7l-4-4L4 16ZM14 6l4 4",
  arrow:"M4 12h16m-6-6 6 6-6 6", check:"m4 12 5 5L20 6",
  shield:"m12 2 8 3v6q0 7-8 11Q4 18 4 11V5l8-3Zm-4 9 3 3 5-5",
  chart:"M4 20V5M4 20h16M8 16l4-5 3 2 6-8",
  lock:"M5 11h14v10H5ZM8 11V7a4 4 0 1 1 8 0v4M12 15v2",
  cap:"m2 9 10-5 10 5-10 5L2 9Zm4 2v5q6 5 12 0v-5m4-2v7",
};
export function icon(name,size=18) {
  return svg("svg",{viewBox:"0 0 24 24",width:size,height:size,stroke:"currentColor","stroke-width":1.8,"stroke-linecap":"round","stroke-linejoin":"round",fill:"none","aria-hidden":"true"},
    svg("path",{d:icons[name]}));
}
const headline = (title, blurb) => el("div",{class:"intro"},el("h1",{},title),el("p",{},blurb));
const link = (id,label,style="") => el("a",{href:"#"+id,class:"act "+style},label);
const more = (id,label) => link(id,[label,icon("arrow",17)],"plain");
const outcomes = {passed:["ok","有候选通过"],failed:["bad","未通过"],insufficient:["warn","证据不足"],none:["none","未完成"]};
const outcome = code => tag(...(outcomes[code]||outcomes.none));

let timer;
export function toast(text) {
  $("toast").textContent=text;
  $("toast").hidden=false;
  clearTimeout(timer);
  timer=setTimeout(()=>$("toast").hidden=true,3000);
}
export function read(key,fallback) {
  try {return JSON.parse(localStorage.getItem("al:"+key)) ?? fallback;} catch {return fallback;}
}
export function put(key,value) {
  try {localStorage.setItem("al:"+key,JSON.stringify(value)); return true;}
  catch {toast("浏览器不允许本地保存，请导出报告。"); return false;}
}
const pins = new Set(read("pins",[]));
const done = new Set(read("progress",[]));
export function progress(key) {
  if (!done.has(key)) { done.add(key); put("progress",[...done]); }
}
export function saveButton(id, compact=false) {
  const button = el("button",{type:"button",class:compact?"pin":"act"});
  function view() {
    const marked=pins.has(id);
    button.setAttribute("aria-pressed",String(marked));
    button.title=marked?"取消收藏":"收藏到我的实验";
    button.setAttribute("aria-label",button.title);
    button.replaceChildren(icon("book"),compact?"":marked?"已收藏":"收藏");
  }
  view();
  button.onclick=()=>{
    const marked=pins.has(id);
    marked?pins.delete(id):pins.add(id);
    if (!put("pins",[...pins])) { marked?pins.add(id):pins.delete(id); return; }
    if(!marked) progress("pin");
    toast(marked?"已取消收藏":"已收藏到「我的实验」");
    view();
    button.dispatchEvent(new CustomEvent("pinchange",{bubbles:true}));
  };
  return button;
}

export function initTheme() {
  function apply(theme) {
    const dark=theme==="dark";
    document.documentElement.dataset.theme=theme;
    $("theme").replaceChildren(icon(dark?"sun":"moon",17));
    $("theme").title=dark?"使用浅色外观":"使用深色外观";
    $("theme").setAttribute("aria-label",$("theme").title);
    $("theme").onclick=()=>{ const next=dark?"light":"dark"; apply(next); put("theme",next); };
  }
  apply(read("theme",matchMedia("(prefers-color-scheme: dark)").matches?"dark":"light"));
  const menu=$("menu"), nav=$("nav");
  menu.append(icon("menu",18));
  function expand(open) {
    menu.setAttribute("aria-expanded",String(open));
    menu.setAttribute("aria-label",open?"收起导航":"打开导航");
    nav.classList.toggle("expanded",open);
  }
  menu.onclick=()=>expand(!nav.classList.contains("expanded"));
  document.addEventListener("click",e=>{if(!menu.contains(e.target)) expand(false);});
  document.addEventListener("keydown",e=>{if(e.key==="Escape"&&nav.classList.contains("expanded")){expand(false);menu.focus();}});
}

const themes = [
  ["cn-rebound","超跌反弹","超跌股票后续能否跑赢？","按过去 5 日跌幅排序，检验未来 5 日的相对收益。"],
  ["cn-stall","量价关系","放量滞涨的股票后续是否跑输？","组合成交量与价格条件，并以单一条件作为对照。"],
  ["cn-vol","低波动","低波动股票能否跑赢？","按过去 5 日波动率排序，检验未来 5 日的相对收益。"],
  ["real-1","量价关系","放量滞涨的币种后续是否跑输？"],
  ["real-2","超跌反弹","超跌币种后续能否跑赢？"],
  ["real-3","低波动","低波动因子在加密市场是否有效？"],
  ["demo-us8","小样本","8 只股票能否得出结论？"],
  ["demo-stall","模拟实验","能否识别植入的规律？"],
  ["demo-null","模拟实验","能否避免对随机数据的误报？"],
  ["demo-break","模拟实验","能否识别已失效的规律？"],
  ["demo-mock","模拟实验","错误公式如何被拦截？"],
];
function cases(catalog,actions) {
  const grid=el("div",{class:"idea-grid"});
  const controls=el("div",{class:"choice-tabs"});
  const choices=["全部","A 股","美股","加密资产","合成市场"];
  const filters=choices.map((name,i)=>el("button",{onclick:()=>draw(i)},name));
  controls.append(...filters);
  function draw(active) {
    filters.forEach((b,i)=>b.setAttribute("aria-pressed",String(i===active)));
    grid.replaceChildren();
    themes.forEach(([id,category,title],i)=>{
      const r=catalog?.runs?.[id];
      if(!r) return;
      const kind=id.startsWith("cn-")?1:id==="demo-us8"?2:id.startsWith("real-")?3:4;
      if(active && active!==kind) return;
      const dataLabel=choices[kind]+" · "+category;
      const text=r.dataset.name.replace("真实行情：","");
      const own=()=>actions.startIdea(r.question,kind===3?"cn30":r.dataset.id,r.mode);
      grid.append(el("article",{class:"idea tint"+i%3},
        el("div",{class:"case-head"},el("span",{},dataLabel),saveButton(id,true)),
        el("h3",{},el("a",{href:"#"+id},title)),
        el("p",{},text),
        el("details",{},el("summary",{},"查看公式"),el("code",{},r.results[0].formula)),
        el("div",{class:"case-base"},outcome(r.conclusion.level),
          el("button",{class:"plain",onclick:own},kind===3?"使用 A 股数据检验 →":"以相同条件检验 →"))));
    });
    if (!grid.childElementCount) grid.append(el("p",{},"示例暂不可用，检验功能不受影响。"));
  }
  draw(0);
  return el("div",{},controls,grid);
}

export function homePage(root,catalog,actions,status) {
  drawOverview(root,catalog,actions,status);
}

// Suggestions only. Nothing here claims a result; the reader has to run the check.
const untested = [
  ["入门","短期急跌","过去 5 日跌幅较大的股票，未来 5 日会跑赢其他股票吗？","短期急跌可能源于过度抛售。若该解释成立，价格随后应有所修复。"],
  ["入门","动量延续","过去 20 日涨幅较大的股票，未来 20 日会跑赢其他股票吗？","与短期急跌的假设方向相反。若推动上涨的因素尚未充分反映在价格中，涨势可能延续。"],
  ["入门","高波动","过去 20 日波动较大的股票，未来 20 日会跑输其他股票吗？","高波动股票容易吸引投机性买入，价格可能被高估。"],
  ["进阶","缩量上涨","过去 5 日缩量上涨的股票，未来 5 日会跑输其他股票吗？","价格上涨而成交量下降，可能说明高位买盘不足。"],
  ["进阶","恐慌抛售","过去 5 日放量下跌的股票，未来 5 日会跑赢其他股票吗？","放量下跌可能反映集中抛售，抛压释放后价格可能修复。"],
  ["进阶","放量突破","过去 10 日放量上涨的股票，未来 10 日会跑赢其他股票吗？","量价齐升可能来自新增资金，也可能只是短期交易热度上升。"],
];

function prompts(actions) {
  return el("div",{class:"prompt-list"},untested.map(([level,name,question,why])=>el("article",{class:"prompt-card"},
    el("div",{class:"case-head"},el("span",{class:"level"},level),el("small",{},name)),
    el("h3",{},question),el("p",{},why),
    el("button",{class:"act outline",onclick:()=>actions.startIdea(question,"cn30")},"检验该假设"))));
}

export function ideaPage(root,catalog,actions,section,offline) {
  if (section==="talk") return root.replaceChildren(learnHead("ideas/talk"),talkPage(offline));
  root.replaceChildren(learnHead("ideas"),
    el("h2",{class:"part-title"},"可供检验的假设"),el("p",{class:"part-note"},"以下内容仅说明可能的市场逻辑，是否成立需通过检验判断。"),prompts(actions),
    el("h2",{class:"part-title"},"检验示例"),el("p",{class:"part-note"},"结果为预先计算，包含通过与未通过的案例。"),cases(catalog,actions));
}

// The walkthrough uses one stored run. The second half stays hidden until the reader has guessed.
export function guidePage(root,catalog,actions,start=1) {
  const run=catalog?.runs?.["cn-vol"];
  if (!run) return root.replaceChildren(link("lab","开始检验","primary"));
  const r=run.results[0], values=cumulativeTrace(run,r), boundary=Math.floor(run.dates.length*run.spec.in_sample);
  const held=r.checks.find(c=>c.id==="out_sample");
  const names=["提出假设","确认方案","样本内","样本外","组合回测","结论"];
  const rail=el("ol",{class:"stepper six","aria-label":"讲解进度"},names.map((n,i)=>el("li",{},el("span",{},String(i+1)),n)));
  const body=el("div",{class:"guide-body"});
  const chart=open=>lineChart({dates:run.dates,values:open?values:values.map((v,i)=>i<boundary?v:null),height:240,zero:true,format:v=>String(+v.toFixed(1)),
    label:"该假设的累计 RankIC",split:{index:boundary,text:open?"样本外":"样本外（未显示）"},phases:true,
    tip:i=>[run.dates[i],"累计 "+signed(values[i],1)]});
  const next=(text,to)=>el("button",{class:"primary big",onclick:()=>show(to)},text);
  const pages=[
    ()=>[el("p",{class:"demo-mark"},el("b",{},"demo 示例")," 使用内置 A 股历史数据，结果为预先计算。"),el("h1",{},"低波动股票能否跑赢同期平均？"),
      el("p",{},"一种常见的观点认为，价格波动较小的股票风险较低，后续表现也更好。下面以这一观点为例，说明一次完整的因子检验。"),
      el("p",{},`检验数据为 ${run.dataset.assets} 只沪市股票 ${run.dataset.start} 至 ${run.dataset.end} 的日线。假设为：过去 5 日波动较小的股票，未来 5 日的收益高于这 ${run.dataset.assets} 只股票的平均水平。`),
      el("div",{class:"actions"},next("下一步：确认方案",1))],
    ()=>[el("h1",{},"确认检验方案"),
      el("p",{},"系统将假设转换为公式，为每只股票计算一个数值，称为因子值。本例中，波动越小，因子值越高。"),
      el("code",{class:"formula-show"},r.formula),
      el("ul",{class:"formula-parts"},[["return","日收益率"],["ts_std_dev(…, 5)","最近 5 个交易日收益率的标准差，用于衡量波动"],["rank(…)","当日在全部股票中的百分位排名"],["1 − …","反转顺序，使波动较小的股票因子值较高"]].map(([a,b])=>el("li",{},el("code",{},a),el("span",{},b)))),
      el("dl",{class:"plain-facts"},[["预期方向","因子值较高的股票跑赢同期平均"],["预测期",`次日开盘买入，持有 ${run.spec.horizon} 个交易日`],["交易成本",`买入、卖出各 ${(run.spec.cost*100).toFixed(1)}%`]].map(([a,b])=>el("div",{},el("dt",{},a),el("dd",{},b)))),
      el("p",{},"以上内容须在检验前确定。看到结果后再调整，会使检验失去意义。"),
      el("div",{class:"actions"},next("下一步：样本内检验",2))],
    ()=>[el("h1",{},"样本内检验：各项检查通过"),
      el("p",{},"数据按时间分为两段，较早的 60% 为样本内，用于筛选公式。下图为累计 RankIC，曲线整体上升，说明因子值较高的股票后续收益排名倾向于靠前。"),chart(false),
      el("p",{class:"note"},"RankIC 是因子值排名与后续收益排名的每日相关系数，不是收益率。"),
      el("h2",{},"较晚的 40% 为样本外，尚未显示。请判断：这一关系能否延续？"),
      el("div",{class:"actions"},el("button",{class:"primary big",onclick:()=>show(3,"yes")},"能够延续"),el("button",{class:"big",onclick:()=>show(3,"no")},"不能延续"))],
    guess=>[el("h1",{},r.status==="passed"?"样本外检验：通过":"样本外检验：未通过"),
      el("p",{},(guess==="no")===(r.status!=="passed")?"判断与检验结果一致。":"判断与检验结果不一致。",`样本外 RankIC 为 ${signed(r.out_sample.rank_ic)}，p 值为 ${r.out_sample.p.toFixed(2)}。也就是说，即使因子无效，仍有约 ${Math.round(r.out_sample.p*100)}% 的概率得到这样或更强的结果，因此不能排除偶然因素。`),chart(true),
      held?el("dl",{class:"plain-facts"},el("div",{},el("dt",{},"实际"),el("dd",{},held.value)),el("div",{},el("dt",{},"要求"),el("dd",{},held.need))):null,
      el("div",{class:"actions"},next("下一步：查看组合回测",4))],
    ()=>[el("h1",{},"组合回测：排序能力是否转化为收益"),
      el("p",{},"组合回测按假设持有因子值最高的五分之一股票，扣除交易成本后，与全部股票的等权组合比较。"),
      el("p",{},"本例中，",[["样本内",r.portfolio?.in_sample],["样本外",r.portfolio?.out_sample]].filter(([,p])=>p).map(([name,p],i)=>[i?"；":"",`${name}所选组年化收益为 `,el("strong",{},signed(p.portfolio.annual*100,1)+"%"),`，等权基准为 `,el("strong",{},signed(p.market.annual*100,1)+"%")]).flat(),"。RankIC 为正并不意味着所选组合的收益高于市场平均。"),
      portfolioBlock(run,r),
      el("div",{class:"actions"},next("下一步：查看结论",5))],
    ()=>[el("h1",{},"结论：未通过检验"),
      el("p",{},"仅依据样本内结果，容易误认为该因子有效。样本外检验使用未参与筛选的数据，可以识别这类情况。"),
      el("p",{},"未通过检验仅说明现有数据的证据不足，并不表示高波动股票表现更好。"),
      el("div",{class:"actions"},link("lab","开始检验","primary big"),link("cn-vol","查看完整报告","outline"),link("learn","进入入门课程","plain"))],
  ];
  function show(i,guess) {
    [...rail.children].forEach((li,n)=>{li.className=n<i?"done":n===i?"now":""; n===i?li.setAttribute("aria-current","step"):li.removeAttribute("aria-current");});
    body.replaceChildren(...pages[i](guess).filter(Boolean));
    if(i>=3) progress("guide");
    annotate(body);
    if(i) { window.scrollTo(0,0); const h=body.querySelector("h1"); h.tabIndex=-1; h.focus({preventScroll:true}); }
  }
  root.replaceChildren(el("div",{class:"guide-top"},rail,link("lab","跳过","plain")),body);
  show(Math.min(Math.max(start,1),pages.length)-1);
}

export function bookPage(root,runs,actions) {
  const steps=[["guide","阅读示例讲解","guide"],["lesson1","完成第一课练习","learn"],["run","完成一次检验","lab"],["prompt","使用 AI 提问模板","learn/prompts"],["pair","按年份分别检验","lab"]];
  const reached=steps.filter(([k])=>done.has(k)).length;
  const list=el("div",{class:"entries",onpinchange:()=>{ if(saved) draw(); }});
  const query=el("input",{type:"search",placeholder:"搜索假设、数据或公式","aria-label":"搜索我的实验",oninput:draw});
  const picked=new Set();
  const compare=el("button",{onclick:()=>actions.compare([...picked]),disabled:true},"对比所选实验");
  let saved=false;
  const tabs=["检验记录","我的收藏"].map((s,i)=>el("button",{onclick:()=>{saved=!!i; draw();}},s));
  function draw(){
    tabs.forEach((b,i)=>b.setAttribute("aria-pressed",String(!!i===saved)));
    const text=query.value.trim().toLowerCase();
    const items=runs.filter(r=>(saved?pins.has(r.run_id):!r.stored) &&
       [r.question,r.dataset,r.lead?.formula].join(" ").toLowerCase().includes(text));
    compare.hidden=items.length<2;
    list.replaceChildren(...items.map(r=>{
      const box=el("input",{type:"checkbox","aria-label":"选中用于对比："+r.question,checked:picked.has(r.run_id),onchange:()=>{
        box.checked?picked.add(r.run_id):picked.delete(r.run_id);
        if(picked.size>2) picked.delete([...picked][0]);
        compare.disabled=picked.size!==2;
        if(box.checked) draw();
      }});
      return el("article",{class:"entry"},box,
        el("div",{},el("a",{href:"#"+r.run_id},r.question),el("p",{},r.dataset," · ",r.stored?"预计算示例":new Date(r.created_at).toLocaleDateString("zh-CN"))),
        outcome(r.level),saveButton(r.run_id,true));
    }));
    if(!items.length) list.append(el("div",{class:"empty"},el("p",{},text?"没有匹配的记录。":saved?"暂无收藏。点击实验旁的书签图标即可收藏。":"暂无实验记录。检验完成后会自动保存。"),more(saved?"ideas":"lab",saved?"浏览假设库":"开始检验")));
  }
  root.replaceChildren(headline("我的实验","保存全部检验记录，包括未通过的实验。"),
    el("section",{class:"path"},el("div",{},el("h2",{},"入门进度"),el("span",{class:"note"},`完成 ${reached} / ${steps.length}`)),
      el("ol",{},steps.map(([key,s,route],i)=>el("li",{class:done.has(key)?"reached":""},el("a",{href:"#"+route},el("span",{},done.has(key)?icon("check",16):String(i+1)),s))))),
    el("div",{class:"book-tools"},el("div",{class:"choice-tabs"},tabs),compare,query),list,
    el("p",{class:"note"},"记录仅保存在当前设备，不会上传，也不会同步到其他设备。重要结果请导出报告留存。"));
  draw();
}

export function aboutPage(root,offline,spec) {
  const github="https://github.com/BiYihan2005/AlphaLens";
  const external=(url,text)=>el("a",{href:url,target:"_blank",rel:"noopener noreferrer"},text," ↗");
  const info=(title,...text)=>el("section",{},el("h2",{},title),...text.map(t=>typeof t==="string"?el("p",{},t):t));
  const s=spec??{};
  const gates=[
    ["样本量",`每日至少 ${s.min_assets} 只股票，样本内至少 ${s.min_days_in} 个交易日`,"数据过少时，个别股票或交易日即可改变结果。未达标时结论为“证据不足”。"],
    ["方向","RankIC 的符号与假设一致","方向须在检验前确定，不可事后调整。"],
    ["强度",`沿假设方向的 RankIC 不低于 ${s.min_rank_ic}`,"过低的 RankIC 即使显著，研究价值也有限。"],
    ["显著性",`单侧 p 值不高于 ${s.alpha} ÷ 尝试次数`,"尝试次数越多，偶然显著的概率越高。"],
    ["增量",`剔除任一单个条件后，p 值不高于 ${s.alpha}`,"仅适用于组合条件，用于确认组合提供了额外信息。"],
    ["冗余",`与已通过因子的平均排名相关系数不高于 ${s.max_correlation}`,"避免将同一因子的不同写法重复计入。"],
    ["复杂度",`不高于 ${s.max_complexity}`,"公式越复杂，过拟合风险越高。"],
    ["样本外检验",`至少 ${s.min_days_out} 个交易日，方向一致，且单侧 p 值不高于 ${s.alpha}`,"样本内检查全部通过后才进行。"],
  ];
  root.replaceChildren(el("article",{class:"about"},headline("方法与局限","说明检验流程、判定标准、数据来源及已知局限。所有假设适用同一套标准。"),
    info("检验流程","因子值使用当日收盘前的数据计算，假定次日开盘买入，持有至预测期结束后的开盘卖出。数据按时间划分，前 60% 为样本内，其余为样本外，中间留出间隔，避免收益区间重叠。",
      el("p",{},"相邻交易日的多日收益存在重叠，因此 t 值采用 Newey-West 方法调整。完整说明见 ",external(github+"/blob/main/docs/method.md","检验方法"),"。")),
    info("判定标准",el("div",{class:"scroll"},el("table",{},el("thead",{},el("tr",{},["检查项","要求","说明"].map(h=>el("th",{scope:"col"},h)))),
      el("tbody",{},gates.map(([a,b,c])=>el("tr",{},el("td",{},el("b",{},a)),el("td",{},b),el("td",{},c)))))),
      "全部检查通过，方可判定为“通过检验”。组合回测、Fama-MacBeth 回归、交易成本、不同预测期和分季度结果仅供参考，不参与判定。"),
    info("组合回测与中性化","组合回测按登记方向等权持有因子值最高或最低的五分之一标的，每个预测期调整一次，单边成本按 0.1% 扣除，并与等权基准比较。样本内与样本外分别计算，样本外检验未进行时不显示样本外净值。",
      "数据包含行业或市值字段时，可在检验前选择中性化，以剔除行业和公司规模的影响。中性化前后按两次尝试计数。"),
    info("规则的可靠性","判定规则使用模拟市场进行校准。在 100 个不含规律的市场中各检验 10 个公式，1 个市场出现误报；在另外 100 个植入规律的市场中，检出 84 个，漏检 16 个。模拟市场未包含行业轮动、波动聚集等特征，真实市场的误报率可能更高。",
      el("p",{},external(github+"/blob/main/examples/calibration.json","校准原始数据"))),
    info("内置 A 股数据","包含 30 只沪市股票 2024-01-02 至 2025-12-31 的日线，共 485 个交易日。样本仅保留区间内记录完整的股票，存在幸存者偏差，不能代表 A 股整体。原始数据未说明复权口径。",
      "检验未模拟涨跌停、T+1 等交易限制，单边交易成本统一按 0.1% 估算。",
      el("p",{},"数据来源为 ",external("https://huggingface.co/datasets/zcxi/suju/tree/8468629d8ae110f602a65ee30bfdbad6f4707991","zcxi/suju"),"，发布者标注的许可为 ",external("https://creativecommons.org/licenses/by/4.0/","CC BY 4.0"),"。")),
    info("服务范围","AlphaLens 仅用于学习和研究因子检验方法。",
      el("ul",{},["不接入券商，不执行交易。","不推荐股票，不提供个性化投资建议。","不承诺收益，不设收益排行榜。"].map(t=>el("li",{},t)))),
    info("防范投资诈骗","以下情形应提高警惕：承诺收益或保证本金；以“AI 选股”“内部策略”为由收取费用；要求代为操作账户或转账至个人账户；仅展示盈利记录，不说明数据区间、交易成本和样本外结果。",
      "从事证券投资咨询业务须取得相应资质，可在中国证监会网站查询合法机构名录。"),
    info("数据与隐私",offline?"当前为离线模式，不向外部发送任何数据。":"检验在本机完成。仅在配置 AI 模型或行情接口后，才会向所选服务商发送必要的请求内容。","实验记录、收藏和学习进度保存在当前设备。使用网页版时，清除浏览器数据会一并删除这些记录。"),
    el("div",{class:"actions"},external(github+"/issues","反馈问题"),external(github,"查看源代码"))));
}
