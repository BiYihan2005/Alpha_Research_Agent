import { el, svg } from "./dom.js";

let chartNumber = 0;

// Local paint servers keep the illustration independent of page themes and other charts.
function lensPaint(id) {
  const stops = colors => colors.map(([offset, color, opacity = 1]) =>
    svg("stop", { offset, "stop-color": color, "stop-opacity": opacity }));
  const linear = (name, colors, x2 = 0, y2 = 1) =>
    svg("linearGradient", { id: id(name), x1: 0, y1: 0, x2, y2 }, ...stops(colors));
  return svg("defs", {},
    linear("water", [[0, "#4effd5", .36], [.54, "#1ae7d7", .14], [1, "#23bcea", 0]]),
    linear("line", [[0, "#40e7e8"], [.43, "#8affdd"], [1, "#4cffe4"]], 1, 0),
    svg("filter", { id: id("glow"), x: "-10%", y: "-40%", width: "120%", height: "180%" },
      svg("feGaussianBlur", { stdDeviation: 3.4 })),
    linear("rim", [[0, "#73b6ec"], [.15, "#f3ffff"], [.35, "#83cce9"], [.49, "#33669d"],
      [.65, "#1a3767"], [.84, "#92c9fb"], [1, "#dcfcff"]], .9),
    linear("bevel", [[0, "#294374"], [.46, "#80bde2"], [.76, "#132952"], [1, "#b1faef"]], .46),
    linear("grip", [[0, "#34588c"], [.08, "#97c6f4"], [.18, "#e4faff"], [.32, "#6595d3"],
      [.58, "#27477a"], [.84, "#101f44"], [1, "#6689be"]]),
    linear("silver", [[0, "#6399bc"], [.22, "#f2ffff"], [.44, "#9fbddd"], [.75, "#39547e"], [1, "#abcfe8"]]),
    svg("radialGradient", { id: id("glass"), cx: ".4", cy: ".34", r: ".71" },
      ...stops([[0, "#234579"], [.69, "#102858"], [.88, "#0b1d42"], [1, "#29618a"]])),
    linear("sheen", [[0, "#edfcff", .31], [.5, "#e8faff", .06], [1, "#c2edff", 0]], .26),
    linear("highlight", [[0, "#c1fbff", 0], [.5, "#c1fbff", .16], [1, "#c1fbff", 0]]),
    svg("clipPath", { id: id("clip") }, svg("circle", { r: 72 })));
}

function lensHandle(paint) {
  // The grip is drawn horizontally so the bevels stay parallel as the lens flips.
  return svg("g", {},
    svg("rect", { x: 75, y: -6, width: 25, height: 12, fill: paint("silver") }),
    svg("rect", { x: 91, y: -11, width: 61, height: 22, rx: 7, fill: paint("grip"), stroke: "#081633", "stroke-opacity": .48 }),
    svg("rect", { x: 90, y: -11.5, width: 7, height: 23, rx: 2.5, fill: paint("silver") }),
    svg("rect", { x: 98, y: -10.5, width: 2, height: 21, fill: paint("silver") }),
    svg("path", { d: "M102 -7.3 H144 Q149 -7.3 149 -4", stroke: "#f7ffff", "stroke-width": 1.2,
      "stroke-linecap": "round", opacity: .67, fill: "none" }),
    svg("path", { d: "M148 -9 Q155 0 148 9", stroke: "#9bd8f3", opacity: .6, fill: "none" }));
}

// The overview uses the original closing prices. The lens reveals the OHLC data
// behind the line for the same dates, without calculating a signal.
export function marketLens(quotes, onInspect) {
  if (!quotes?.length) return el("a", { href: "#lab" }, "查看内置行情 →");
  let stock = quotes.find(q => q.asset === "600036.SH") || quotes[0];
  const picker = el("select", { "aria-label": "切换展示股票", onchange: () => {
    stock = quotes.find(q => q.asset === picker.value);
    render();
  } }, quotes.map(q => el("option", {value: q.asset, selected: q === stock}, q.name)));
  const chart = el("div", {class:"lens-plot"});
  const readout = el("div", {class:"ticker"});
  const code = el("span");
  const pin = el("button",{type:"button",class:"pin-date"});
  const prefix = `quote-${++chartNumber}-`;
  const id = name => prefix + name;
  const paint = name => `url(#${id(name)})`;
  let selection;
  const face = el("div",{class:"market"},
    el("div",{class:"market-title"}, el("div",{},picker,code),el("div",{},"历史日线",pin)),
    chart, el("div",{class:"chart-base"}, readout,
      el("button",{class:"plain",onclick:()=>onInspect(stock.asset,...selection)}, "用这段走势提问 ↗")));
  function render() {
    const {asset,bars} = stock;
    code.textContent = asset;
    let index = Math.min(52,bars.length-1), pinned = false;
    function hold(value) {
      pinned = value;
      pin.textContent = pinned ? "取消固定" : "固定日期";
      pin.title = pinned ? "恢复跟随指针，也可按 Esc" : "点击图表也可固定日期";
      pin.setAttribute("aria-pressed",String(pinned));
    }
    pin.onclick = () => hold(!pinned);
    hold(false);
    const low = Math.min(...bars.map(b=>b[3])), high = Math.max(...bars.map(b=>b[2]));
    const x = i => 17 + i * 492 / (bars.length - 1);
    const y = v => 204 - (v-low) * 158 / (high-low || 1);
    const plot = svg("svg", {viewBox:"0 0 532 260", "aria-label":"移动查看日线，点击或用左右方向键固定日期，Esc 取消。青色表示收涨或平盘，橙色表示收跌",
      tabindex:0,role:"slider","aria-valuemin":1,"aria-valuemax":bars.length});
    plot.append(lensPaint(id));
    for (let i=0;i<=4;i++) {
      const row = 26+i*47, col = x(Math.round((bars.length-1)*i/4));
      plot.append(svg("path",{class:"gridline",d:`M16 ${row}H517 M${col} 24V216`}),
        svg("text",{x:col,y:244,"text-anchor":i===0?"start":i===4?"end":"middle"},bars[Math.round((bars.length-1)*i/4)][0].slice(5).replace("-","/")));
    }
    const path = bars.map((b,i)=>`${i?"L":"M"}${x(i)} ${y(b[4])}`).join(" ");
    const line = {d:path,fill:"none","stroke-linejoin":"round","stroke-linecap":"round"};
    const end = {cx:x(bars.length-1),cy:y(bars.at(-1)[4])};
    plot.append(svg("path",{d:path+" V220 H17 Z",fill:paint("water")}),
      svg("path",{...line,stroke:"#19ffe2","stroke-width":6,opacity:.42,filter:paint("glow")}),
      svg("path",{...line,stroke:paint("line"),"stroke-width":2.75}),
      svg("circle",{...end,r:9,fill:"#5affe0",opacity:.2}),
      svg("circle",{...end,r:4,fill:"#a1ffe7",stroke:"#eafffc","stroke-width":1.5}));
    const glass = svg("g",{class:"glass","pointer-events":"none"});
    const candles = svg("g",{"clip-path":paint("clip")});
    const focus = svg("path",{stroke:"#c4ffef","stroke-width":1.25,"stroke-dasharray":"3 4",opacity:.61});
    const handle = lensHandle(paint);
    glass.append(handle,
      svg("circle",{r:80,cy:2,fill:"#041636",stroke:"#b6e8ff","stroke-opacity":.35}),
      svg("circle",{r:80,fill:paint("rim"),stroke:"#cdedff","stroke-opacity":.73}),
      svg("circle",{r:76.5,fill:paint("bevel"),stroke:"#f4ffff","stroke-opacity":.44}),
      svg("circle",{r:73.5,fill:paint("glass"),stroke:"#071631","stroke-width":2}),
      candles,
      svg("path",{d:"M-71 -3 A71 71 0 0 1 58 -41 Q-10 -43 -65 28 A71 71 0 0 1 -71 -3",fill:paint("sheen")}),
      svg("path",{d:"M-62 -30 A69 69 0 0 1 -19 -66",stroke:"#defbff","stroke-linecap":"round","stroke-width":2.4,opacity:.65,fill:"none"}),
      svg("path",{d:"M29 63 A69 69 0 0 0 62 30",stroke:"#63efff","stroke-linecap":"round","stroke-width":1.5,opacity:.46,fill:"none"}),
      svg("circle",{r:72,fill:"none",stroke:"#baefff","stroke-opacity":.42}));
    plot.append(focus,glass);
    function update(i) {
      index = Math.min(bars.length-1,Math.max(0,i));
      const [date,open,high,low,close] = bars[index];
      const cx = Math.min(445,Math.max(87,x(index))), cy = Math.max(90,Math.min(y(close),124));
      glass.setAttribute("transform",`translate(${cx},${cy})`);
      handle.setAttribute("transform",`scale(${cx>391?-1:1},1) rotate(38)`);
      focus.setAttribute("d",`M${x(index)} 17V223`);
      const left = Math.max(0,Math.min(index-5,bars.length-11));
      const span = bars.slice(left,left+11);
      selection = [span[0][0],span.at(-1)[0]];
      const min = Math.min(...span.map(b=>b[3])), max = Math.max(...span.map(b=>b[2]));
      const priceY = v => max===min ? 0 : 41 - (v-min)/(max-min)*82;
      const step = 10.6, selected = (index-left-5)*step;
      candles.replaceChildren(svg("path",{d:"M-72 0H72 M-72 -30H72 M-72 30H72 M-32 -72V72 M32 -72V72",class:"gridline"}),
        svg("rect",{x:selected-5.3,y:-68,width:10.6,height:136,fill:paint("highlight")}),
        svg("path",{d:`M${selected} -68V68`,stroke:"#cbf6ff","stroke-dasharray":"2 4",opacity:.44}));
      span.forEach(([,o,h,l,c],k)=>{
        const offset=(k-5)*step, fill=c>=o?"#61f4c9":"#ffac74";
        const height=Math.max(1.6,Math.abs(priceY(o)-priceY(c)));
        candles.append(svg("path",{d:`M${offset} ${priceY(h)}V${priceY(l)}`,stroke:fill,"stroke-width":1.5,"stroke-linecap":"round"}),
          svg("rect",{x:offset-3.55,y:(priceY(o)+priceY(c)-height)/2,width:7.1,height,rx:1,fill,
            stroke:"#f3ffff","stroke-width":.8,"stroke-opacity":left+k===index ? .95 : .13}));
      });
      plot.setAttribute("aria-valuenow",index+1);
      plot.setAttribute("aria-valuetext",`${date} 开盘 ${open}，最高 ${high}，最低 ${low}，收盘 ${close} 元`);
      readout.replaceChildren(date,el("strong",{},`收盘 ¥${close.toFixed(2)}`));
    }
    const move = event => {
      const pixel = (event.clientX - plot.getBoundingClientRect().left) * 532 / plot.getBoundingClientRect().width;
      const nearest=Math.round((pixel-17)*(bars.length-1)/492);
      if (nearest!==index) update(nearest);
    };
    plot.addEventListener("pointermove",event=>{
      if(!pinned || event.buttons===1) move(event);
    });
    plot.addEventListener("pointerdown",event=>{
      if(event.button!==0) return;
      move(event);
      hold(true);
    });
    plot.addEventListener("keydown",event=>{
      if (event.key==="Escape") hold(false);
      if (["ArrowLeft","ArrowRight","End","Home"].includes(event.key)) {
        event.preventDefault();
        hold(true);
        update(({ArrowLeft:index-1,ArrowRight:index+1,Home:0,End:bars.length-1})[event.key]);
      }
    });
    chart.replaceChildren(plot);
    update(index);
  }
  render();
  return face;
}
