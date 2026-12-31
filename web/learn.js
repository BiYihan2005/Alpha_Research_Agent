import { el } from "./dom.js";
import { TERMS } from "./explain.js";

// Five entries for learning and community together. A tab with two pages has a switch below it.
const tabs = [
  ["入门课程", { "learn/lessons": "入门课程" }],
  ["名词与公式", { "learn/terms": "名词表", "learn/formulas": "公式手册" }],
  ["AI 提问与答疑", { "learn/prompts": "AI 提问模板", "learn/faq": "常见问题" }],
  ["假设库", { ideas: "假设库" }],
  ["讨论与书单", { "ideas/talk": "讨论", "learn/reading": "书单与播客" }],
];
export function learnHead(active) {
  const link = (id, label, on) => el("a", { href: "#" + id, "aria-current": on ? "page" : false }, label);
  const pages = tabs.find(([, pages]) => pages[active])[1];
  return el("div", { class: "intro" }, el("h1", {}, "学习与社区"),
    el("nav", { class: "learn-nav", "aria-label": "学习与社区" }, tabs.map(([label, own]) => link(Object.keys(own)[0], label, own === pages))),
    Object.keys(pages).length > 1 ? el("nav", { class: "learn-sub", "aria-label": "本栏内容" }, Object.entries(pages).map(([id, label]) => link(id, label, id === active))) : null);
}
const lessons = [
  {
    "title": "什么是因子",
    "goal": "了解因子的定义，以及因子检验所回答的问题。",
    "text": "因子是用于对股票排序的量化特征，例如过去 5 日收益率、20 日波动率或成交量变化。每个交易日收盘后，系统按同一公式计算每只股票的因子值，并据此排序。因子检验回答的问题是：因子值的排名与后续收益的排名之间，是否存在稳定的关系。",
    "quiz": "今日收盘后，下列哪项数据可以用于计算因子值？",
    "options": [
      "未来 5 日的收益率",
      "过去 5 日的收益率"
    ],
    "answer": 1,
    "why": "过去 5 日的收益率在收盘后即可获得。未来 5 日的收益率尚未发生，只能在事后用于评价因子。",
    "task": "检验“超跌反弹”假设，并在第二步展开公式，找出计算 5 日涨跌的部分。",
    "idea": "过去 5 日跌幅较大的股票，未来 5 日会跑赢其他股票吗？",
    "tip": "因子值较高只表示该特征较强，不代表股票质量较好。因子值与收益的预期关系须在检验前确定。"
  },
  {
    "title": "历史表现为何可能失真",
    "goal": "识别过拟合、数据泄漏和幸存者偏差。",
    "text": "历史结果失真通常有三种原因。一是过拟合：在同一份数据上反复调整公式，使其贴合随机波动。二是数据泄漏：计算时使用了当时尚未公开的数据，例如以次日收盘价计算当日因子值。三是幸存者偏差：样本仅包含至今仍在交易的股票，遗漏已退市的股票，使历史表现被高估。",
    "quiz": "在同一份数据上尝试数十个公式后，选出了表现最好的一个。下一步应如何处理？",
    "options": [
      "固定该公式，使用未参与筛选的数据检验",
      "继续调整参数，直至结果更好"
    ],
    "answer": 0,
    "why": "原有数据已用于筛选公式，不能再作为独立证据。只有未参与筛选的数据，才能检验公式是否仍然有效。",
    "task": "使用“合成市场 B”完成一次检验。该市场由程序生成，不含任何规律，可观察检验在哪一步终止。",
    "dataset": "null",
    "idea": "放量但涨不动的股票，未来 5 日会跑输吗？",
    "tip": "未通过的实验同样应当保留。只记录表现较好的结果，会低估实际尝试次数。"
  },
  {
    "title": "多重检验与 p 值门槛",
    "goal": "理解 p 值的含义，以及门槛随尝试次数收紧的原因。",
    "text": "p 值表示在因子无效的前提下，得到当前结果或更极端结果的概率。单次检验通常以 0.05 为门槛。但在同一份数据上检验多个公式时，至少出现一次偶然显著的概率会随次数上升。因此，AlphaLens 将门槛设为 0.05 ÷ 尝试次数：第 1 个公式为 0.05，第 2 个为 0.025，第 3 个约为 0.017。",
    "quiz": "在同一份数据上检验的第 2 个公式，p 值为 0.038。该公式是否满足显著性要求？",
    "options": [
      "满足，0.038 低于 0.05",
      "不满足，0.038 高于 0.025"
    ],
    "answer": 1,
    "why": "第 2 个公式的门槛为 0.05 ÷ 2 = 0.025。0.038 高于该门槛，因此不满足要求。",
    "task": "检验“短期动量”假设，并在“详细统计”中查看“排除偶然”一项的实际 p 值与门槛。",
    "idea": "过去 5 日涨幅较大的股票，未来 5 日会跑赢其他股票吗？",
    "tip": "p 值为 0.03 不表示“有 97% 的概率盈利”。它仅表示因子无效时，出现该结果或更极端结果的概率为 3%。"
  },
  {
    "title": "如何提出可检验的假设",
    "goal": "明确观察条件、预测期与预期方向。",
    "text": "“低波动股票是否值得关注”无法直接检验，因为没有说明波动的计算区间、预测期和比较基准。改写为“过去 20 日波动较小的股票，未来 5 日的收益高于同期全部样本股票的平均水平”后，条件明确，他人也可以重复检验。",
    "task": "在下方选择条件，生成一条假设，并在检验页核对系统的解读。",
    "tip": "跑赢是相对概念。同期平均下跌 5%，某只股票下跌 2%，同样属于跑赢。"
  },
  {
    "title": "如何阅读检验报告",
    "goal": "根据样本内与样本外结果判断假设是否成立。",
    "text": "以“合成市场 C”的示例为例。假设为“因子值较高的股票跑输同期平均”，因此预期 RankIC 为负。样本内 RankIC 为 −0.0635，与假设一致；样本外为 +0.0033，接近于零且方向相反。",
    "evidence": [
      [
        "预期方向",
        "因子值较高的股票跑输"
      ],
      [
        "样本内 RankIC",
        "−0.0635"
      ],
      [
        "样本外 RankIC",
        "+0.0033"
      ]
    ],
    "quiz": "样本内与假设一致，样本外不一致，应如何得出结论？",
    "options": [
      "样本外未能验证，判定为未通过",
      "将方向改为跑赢，判定为通过"
    ],
    "answer": 0,
    "why": "看到结果后再更改方向，任何结果都可以解释为成立，检验便失去意义。合成市场 C 的规律在中途被移除，“未通过”是正确结论。",
    "task": "使用合成市场 C 重新检验，并查看结论页的“样本外 RankIC”。",
    "dataset": "break",
    "idea": "放量但涨不动的股票，未来 5 日会跑输吗？",
    "tip": "“未进行”表示样本内检查未通过，因此没有进行样本外检验，并不表示数值为零。"
  }
];
export const lessonTitles = lessons.map((lesson) => lesson.title);

const prompts = [
  [
    "处理报错",
    "我正在使用 AlphaLens，一个用历史行情检验选股假设的工具。我没有编程基础。\n\n我的操作：〔描述操作步骤〕\n页面提示：〔粘贴提示内容〕\n\n请依次说明：\n1. 该提示的含义。\n2. 最可能的原因。\n3. 处理步骤。请每次只给出一步，待我确认后再继续。\n\n如需补充信息，请先向我提问。请使用准确、易懂的语言，专业术语首次出现时给出定义。不确定的内容请明确说明，不要编造。"
  ],
  [
    "解释概念",
    "请解释〔样本外检验 / 过拟合 / 复权〕。我没有学习过金融或统计。\n\n请包含以下内容：\n1. 定义。\n2. 一个 A 股市场的示例。\n3. 一个常见误解。\n4. 一道判断题，待我作答后再给出答案。\n\n请使用准确、易懂的语言，专业术语首次出现时给出定义。不确定的内容请明确说明，不要编造。"
  ],
  [
    "整理检验假设",
    "我希望检验以下观点：〔填写观点〕\n\n可用数据仅包括每日开盘价、最高价、最低价、收盘价和成交量。请将该观点改写为以下格式，提供两至三个版本，并说明差异：\n\n过去〔天数〕日〔观察条件〕的股票，未来〔天数〕日会〔跑赢/跑输〕其他股票吗？\n\n如果现有数据无法检验该观点，请说明缺少哪些数据。不要提供买卖建议。"
  ],
  [
    "解读检验报告",
    "以下是 AlphaLens 生成的检验报告。我没有学习过统计。\n\n〔粘贴报告〕\n\n请依次说明：\n1. 结论是否为通过。\n2. 未通过的检查项及其含义。\n3. 该结果不能说明什么。\n4. 一项后续检验建议。\n\n未进行的检验请注明“未进行”，不要补充数值。不要提供买卖建议。请使用准确、易懂的语言，专业术语首次出现时给出定义。不确定的内容请明确说明，不要编造。"
  ],
  [
    "配置 AI 模型接口",
    "我需要在一个网页工具中配置 AI 模型的 API Key，服务商为〔DeepSeek / Kimi / 通义千问 / OpenAI〕。我没有编程基础。\n\n请以服务商官方文档为准，逐步说明：\n1. 注册账户和创建 API Key 的官方页面。\n2. 充值方式、最低金额，以及设置用量上限的方法。\n3. 应填写的模型名称。\n\n请每次只给出一步，待我确认后再继续。我不会提供 Key，请不要索取。"
  ],
  [
    "配置行情接口",
    "我需要申请行情数据接口，用于获取〔美股 / A 股〕日线，计划使用〔Twelve Data / Tushare Pro〕。我没有编程基础。\n\n请以服务商官方文档为准，说明：\n1. 注册入口，以及 Key 或 Token 的查看位置。\n2. 免费额度的请求频率和可获取的历史长度。\n3. 日线接口所需的权限或积分。\n\n对可能已经变更的规则，请指出应查阅的官方页面。我不会提供 Key，请不要索取。"
  ],
  [
    "安装本机版",
    "我的电脑系统为〔Mac / Windows〕，此前未安装过 Python。我希望在本机运行以下开源项目：https://github.com/BiYihan2005/AlphaLens\n\n请先让我提供 README 中“本机运行”一节的内容，然后逐步指导安装。每次只给出一条命令，并说明其作用和预期输出，待我反馈结果后再继续。涉及删除文件或输入密码的步骤，请事先提醒。"
  ],
  [
    "整理 CSV 文件",
    "我需要将一份股票日线数据整理为 AlphaLens 支持的 CSV 格式。要求如下：\n- 首行为 date,asset,open,high,low,close,volume。\n- 每只股票每个交易日占一行。\n- 日期格式为 2024-01-02，股票代码保留开头的零。\n\n现有表头：〔粘贴表头〕\n前三行数据：〔粘贴三行〕\n\n请说明在 Excel 或 WPS 中的操作步骤，并说明如何检查重复日期、缺失价格和复权口径是否一致。"
  ]
];

const topics = {
  "使用入门": [
    [
      "是否需要编程基础？",
      "不需要。在“检验”页选择观察条件、预测期和预期方向，确认方案后即可开始检验。"
    ],
    [
      "支持检验哪些假设？",
      "支持与成交量、价格涨跌和波动率有关的假设，例如“放量滞涨的股票，未来 5 日会跑输其他股票吗？”。目前不提供财务、估值和新闻数据，因此无法检验相关假设。"
    ],
    [
      "为什么需要事先选择预期方向？",
      "若在看到结果后再确定方向，任何结果都可以解释为成立。事先登记方向，才能判断假设是否得到支持。"
    ],
    [
      "首次检验为什么耗时较长？",
      "网页版首次运行时需要下载约 20 MB 的计算环境，此后通常会使用浏览器缓存。如长时间没有进展，请检查网络连接。"
    ],
    [
      "提示“公式不合法”应如何处理？",
      "常见原因包括括号未配对、字段或算子名称拼写错误，提示信息会注明具体类型。可在“公式手册”中查找正确写法。"
    ],
    [
      "AlphaLens 是否收费？",
      "AlphaLens 免费且开源。如自行接入 AI 模型或行情接口，相关费用由服务商按其标准收取。"
    ]
  ],
  "行情数据": [
    [
      "是否支持 A 股？",
      "支持。默认数据为 30 只沪市 A 股的日线，无需配置。如需检验其他股票，可导入 CSV 文件，或在本机版中配置 Tushare Pro 的 Token，批量获取上证 50、沪深 300 或中证 500 的成分股。"
    ],
    [
      "如何使用行业和市值中性化？",
      "检验数据须包含行业或市值字段。可在本机版中通过 Tushare Pro 获取，或导入包含相应列的 CSV 文件。随后在确认方案时展开“调整方向、周期与中性化”进行选择。"
    ],
    [
      "内置的 30 只股票能否代表 A 股市场？",
      "不能。样本均来自沪市，且仅保留两年内记录完整的股票，存在幸存者偏差。该数据适合用于学习检验方法，结论不能推广至整个市场。"
    ],
    [
      "CSV 文件应采用什么格式？",
      "行情文件须包含日期、代码、开盘价、最高价、最低价、收盘价和成交量，每只股票每个交易日占一行。系统可识别常见的中英文列名，导入前可逐列核对。股票代码应保留开头的零。"
    ],
    [
      "能否使用估值、舆情等其他数据？",
      "可以。文件须包含日期、代码和至少一个数值列，导入时将用途选为“附加数据”，系统会按日期和代码与已有行情合并。合并后的字段可在“填写公式”中直接使用。日期应为数据实际可获得的日期，否则检验结果会包含未来信息。"
    ],
    [
      "CSV 文件导入失败应检查哪些内容？",
      "请依次检查：同一股票在同一日期是否重复；七列是否齐全；价格是否为空或为零；开盘价和收盘价是否位于最低价与最高价之间。"
    ],
    [
      "能否只检验一只股票？",
      "不能。因子检验需要在同一交易日比较多只股票的排名。得出正式结论至少需要 20 只股票，且样本内不少于 60 个交易日、样本外不少于 40 个交易日。"
    ],
    [
      "合成市场的用途是什么？",
      "合成市场由程序生成，用于核对检验规则是否可靠。市场 A 植入了一条规律，市场 B 不含规律，市场 C 的规律在中途消失。其结论不适用于真实市场。"
    ],
    [
      "什么是复权？",
      "分红、送股等事件会使股价出现非交易因素造成的跳变。复权按这些事件调整历史价格，使价格序列连续可比。导入数据时，开盘、最高、最低和收盘价应采用同一复权口径。"
    ]
  ],
  "结果解读": [
    [
      "RankIC 是收益率吗？",
      "不是。RankIC 是因子值排名与后续收益率排名的相关系数，取值为 −1 至 1。绝对值越大，排名关系越强。RankIC 为 0.05 不表示收益为 5%。"
    ],
    [
      "为什么从次日开盘开始计算收益？",
      "收盘价和成交量在收盘后才能确定，当日已无法据此交易。因此假定次日开盘买入，以避免使用未来信息。"
    ],
    [
      "样本内与样本外如何划分？",
      "按日期排序，较早的 60% 交易日为样本内，其余为样本外。两段之间留有间隔，避免收益计算区间重叠。"
    ],
    [
      "样本外显示“未进行”是什么意思？",
      "该公式未通过样本内检查，因此没有进行样本外检验。它不表示数值为零，也不表示数据缺失。"
    ],
    [
      "如何理解 p 值？",
      "p 值是在因子无效的前提下，得到当前结果或更极端结果的概率。p 值越小，结果越难用偶然因素解释。它不是假设成立的概率。"
    ],
    [
      "为什么每次检验的 p 值门槛不同？",
      "同一份数据上的尝试次数越多，出现偶然显著的概率越高。门槛为 0.05 除以已检验的公式数量，例如第 2 个公式为 0.025。重复检验相同公式不增加次数。"
    ],
    [
      "对照公式有什么作用？",
      "组合条件的效果可能只来自其中一项。对照公式分别检验单个条件，用于判断组合是否提供了额外信息。"
    ],
    [
      "“证据不足”与“未通过检验”有何区别？",
      "“证据不足”表示股票数量或交易日数未达到最低标准，无法得出结论。“未通过检验”表示数据量满足要求，但至少一项检查未达标。"
    ],
    [
      "通过检验后能否用于实际交易？",
      "不能直接用于交易。通过检验仅说明该假设在这段历史数据中得到支持。交易成本为估算值，滑点、停牌、涨跌停和 T+1 均未模拟，历史结果也不代表未来表现。"
    ]
  ],
  "接口与隐私": [
    [
      "是否必须接入 AI 模型？",
      "不需要。使用内置规则即可生成假设和公式。接入自有模型后，包括“测试”在内的请求均可能产生费用，由服务商向 Key 的所有者收取。"
    ],
    [
      "在哪里配置 AI 模型的 Key？",
      "在“数据与接口”页的“AI 模型接口”中选择服务商，点击“填写 Key”，再选择模型。离线模式下该功能停用。请勿在假设或讨论内容中填写 Key。"
    ],
    [
      "哪些数据会发送给第三方？",
      "导入的 CSV 文件仅在本机读取，不会上传。接入 AI 模型后，假设、公式和未通过的原因会发送至所选服务商，行情数据不会发送。接入行情接口后，会发送股票代码和日期范围。"
    ],
    [
      "复制提问模板后会自动发送给 AI 吗？",
      "不会。复制操作仅将文本写入剪贴板。"
    ],
    [
      "清除浏览器数据会影响实验记录吗？",
      "会。网页版的记录保存在浏览器中，清除数据后无法恢复，无痕模式关闭后同样会丢失。重要结果请导出报告留存。"
    ],
    [
      "是否需要注册账户？",
      "不需要。目前没有账户系统，也不收集邮箱。在讨论区发帖需使用 GitHub 账户。"
    ]
  ]
};

const books = [
  ["零基础", "打开量化投资的黑箱", "介绍量化策略从研究到执行的完整流程，以及交易成本的影响，不要求数学基础。", "https://ebooks.cmpbook.com/detail?id=24146"],
  ["学代码", "Python for Data Analysis · 第 3 版", "系统讲解使用 pandas 处理数据的方法，建议从第 5 章开始。英文版可在线免费阅读。", "https://wesmckinney.com/book/"],
  ["进阶", "因子投资：方法与实践", "石川、刘洋溢、连祥斌著，电子工业出版社 2020 年出版。第 2 章介绍排序分组检验，第 6 章讨论因子样本外失效的原因，与 AlphaLens 的检验方法直接相关。"],
  ["进阶", "主动投资组合管理", "讲解因子组合与风险控制方法，数学推导较多，适合已掌握因子检验的读者。", "https://ebooks.cmpbook.com/detail?id=29072"],
];
const podcasts = [
  ["零基础", "知行小酒馆 · E223", "回顾 2025 年的市场表现。收听时可留意区分当时已知的信息与事后的解释。", "https://youzhiyouxing.cn/n/materials/2127"],
  ["进阶", "过拟合 | Overfitting", "量化研究从业者访谈。建议从第 28 期开始，主题为机器学习在 A 股因子研究中的应用。", "https://podcasts.apple.com/cn/podcast/%E8%BF%87%E6%8B%9F%E5%90%88-overfitting/id1818285102"],
];

function button(label, onclick, style = "") {
  return el("button", { type: "button", class: style, onclick }, label);
}

function quiz(lesson, complete) {
  const feedback = el("p", { role: "status", class: "learn-feedback" });
  const options = lesson.options.map((text, index) => {
    const choice = button(text, () => {
      const correct = index === lesson.answer;
      options.forEach((option, i) => option.setAttribute("aria-pressed", String(i === index)));
      feedback.className = "learn-feedback " + (correct ? "learn-correct" : "learn-retry");
      feedback.textContent = (correct ? "回答正确。" : "回答有误。") + lesson.why;
      if (correct) complete();
    });
    choice.setAttribute("aria-pressed", "false");
    return choice;
  });
  return el("fieldset", { class: "learn-quiz" },
    el("legend", {}, lesson.quiz), el("div", { class: "learn-row" }, options), feedback);
}

function composer(complete, startIdea) {
  const preview = el("p", { class: "learn-preview", "aria-live": "polite" });
  function pick(label, values) {
    return el("label", {}, label, el("select", { onchange: update }, values.map(value => el("option", {}, value))));
  }
  const observation = pick("观察条件", ["过去 5 日跌幅较大", "放量但涨不动", "过去 20 日波动较小", "过去 10 日涨幅较大"]);
  const horizon = pick("预测期", ["5 日", "1 日", "10 日", "20 日"]);
  const direction = pick("预期方向", ["跑赢", "跑输"]);
  function update() {
    preview.textContent = observation.lastChild.value + "的股票，未来 " + horizon.lastChild.value
      + "会" + direction.lastChild.value + "其他股票吗？";
  }
  update();
  return el("div", {},
    el("div", { class: "learn-inputs" }, observation, horizon, direction), preview,
    button("检验该假设", () => {
      complete();
      startIdea(preview.textContent);
    }, "learn-primary"));
}

// Save completion flags only. Lessons still work with browser storage disabled.
const storageKey = "alphalens.lessons.v1";
const completed = new Set();
try {
  const saved = JSON.parse(localStorage.getItem(storageKey));
  if (Array.isArray(saved)) saved.forEach(i => {
    if (Number.isInteger(i) && lessons[i]) completed.add(i);
  });
} catch { /* Unavailable or invalid local state. */ }

function course({ startIdea, startGuide, progress }) {
  const panel = el("article", { class: "learn-card" });
  const count = el("span", { class: "learn-count", role: "status" });
  const bar = el("progress", { max: lessons.length, "aria-label": "课程进度" });
  const links = lessons.map((lesson, index) => button([
    el("span", { class: "learn-step" }), el("span", {}, lesson.title),
  ], () => open(index, true), "learn-item"));
  const mobile = el("select", { "aria-label": "选择课程", onchange: () => open(mobile.selectedIndex, true) },
    lessons.map(() => el("option")));
  function refresh() {
    count.textContent = "已完成 " + completed.size + " / " + lessons.length;
    bar.value = completed.size;
    links.forEach((link, i) => {
      const done = completed.has(i);
      link.firstChild.textContent = done ? "✓" : String(i + 1);
      link.setAttribute("aria-label", "第 " + (i + 1) + " 课 " + lessons[i].title + (done ? " 已完成" : ""));
      mobile.options[i].textContent = (i + 1) + ". " + lessons[i].title + (done ? " ✓" : "");
    });
  }
  function open(index, focus) {
    const lesson = lessons[index];
    function complete() {
      if (completed.has(index)) return;
      completed.add(index);
      try { localStorage.setItem(storageKey, JSON.stringify([...completed])); } catch { /* Session only. */ }
      refresh();
      progress?.("lesson" + (index + 1));
    }
    const heading = el("h2", { tabindex: "-1" }, lesson.title);
    mobile.selectedIndex = index;
    links.forEach((link, i) => link.setAttribute("aria-current", i === index ? "step" : "false"));
    panel.replaceChildren(
      el("div", { class: "learn-eyebrow" },
        el("span", { class: "sr" }, "第 " + (index + 1) + " 课 / 共 " + lessons.length + " 课"),
        el("span", { "aria-hidden": "true" }, "第 " + (index + 1) + " 课")),
      heading, el("p", { class: "learn-deck" }, lesson.goal),
      el("p", { class: "learn-explain" }, lesson.text),
      el("div", { class: "learn-practice" },
        lesson.evidence && el("dl", { class: "learn-metrics" }, lesson.evidence.map(([name, value]) =>
          el("div", {}, el("dt", {}, name), el("dd", {}, value)))),
        lesson.quiz && quiz(lesson, complete),
        el("div", { class: "learn-task" },
          el("p", {}, el("strong", {}, "实践任务　"), lesson.task),
          lesson.idea ? button("开始检验", () => startIdea(lesson.idea, lesson.dataset), "learn-outline") : composer(complete, startIdea))),
      el("p", { class: "learn-tip" }, el("strong", {}, "注意事项　"), lesson.tip),
      el("div", { class: "learn-pages" },
        index ? button("← 上一课", () => open(index - 1, true), "learn-text") :
          button("示例讲解", () => startGuide(), "learn-text"),
        index < lessons.length - 1 ? button("下一课 →", () => open(index + 1, true), "learn-primary") :
          el("a", { class: "learn-primary", href: "#learn/prompts" }, "AI 提问模板 →")));
    if (focus) {
      heading.focus({ preventScroll: true });
      panel.scrollIntoView({ block: "start" });
    }
  }
  refresh();
  const first = lessons.findIndex((_, i) => !completed.has(i));
  open(first < 0 ? 0 : first, false);
  return el("div", { class: "learn-columns" },
    el("div", { class: "learn-rail" },
      el("div", { class: "learn-pages" }, el("strong", {}, "课程目录"), count), bar,
      el("div", { class: "learn-list" }, links), mobile),
    panel);
}

function templates({ progress }) {
  const drafts = prompts.map(([, template]) => template);
  const heading = el("h2");
  const status = el("span", { class: "learn-status", role: "status" });
  const area = el("textarea", { id: "learn-template", rows: 9, spellcheck: "false", autocomplete: "off" });
  const choices = prompts.map(([label], index) => button(label, () => select(index), "learn-item"));
  let current;
  function select(index) {
    current = index;
    choices.forEach((button, i) => button.setAttribute("aria-pressed", String(i === index)));
    heading.textContent = prompts[index][0];
    area.value = drafts[index];
    status.textContent = "";
  }
  area.addEventListener("input", () => {
    drafts[current] = area.value;
    status.textContent = "";
  });
  select(0);
  async function copy() {
    const text = area.value;
    const index = current;
    if (!text.trim()) {
      status.textContent = "请先输入内容，或恢复原模板。";
      area.focus();
      return;
    }
    try {
      await navigator.clipboard.writeText(text);
    } catch {
      if (current !== index || area.value !== text || !area.isConnected) return;
      area.focus();
      area.select();
      try {
        if (!document.execCommand("copy")) throw new Error();
      } catch {
        status.textContent = "浏览器限制了复制，已选中文字，请手动复制。";
        return;
      }
    }
    if (current === index && text === area.value) status.textContent = "已复制到剪贴板";
    progress?.("prompt");
  }
  return el("div", { class: "learn-columns" },
    el("div", { class: "learn-rail" }, el("strong", {}, "选择问题类型"), el("div", { class: "learn-picks" }, choices)),
    el("div", { class: "learn-card" }, el("p", { class: "learn-lead" }, "遇到报错、配置问题或难以理解的结果时，可将以下内容复制至豆包、DeepSeek、Kimi、ChatGPT 或 Claude。"), heading,
      el("label", { class: "learn-deck", for: area.id }, "请先替换〔括号〕中的内容，再复制。"),
      area, el("div", { class: "learn-row" },
        button("复制模板", copy, "learn-primary"),
        button("恢复原模板", () => {
          drafts[current] = prompts[current][1];
          select(current);
        }, "learn-text"), status),
      el("p", { class: "learn-tip" }, "请勿向 AI 提供 Key、密码、账户或持仓信息。AI 的解释可能有误，检验结论以 AlphaLens 的报告为准。")));
}

function questions() {
  const list = el("div", { class: "learn-faq" });
  const count = el("span", { class: "learn-count", role: "status" });
  const input = el("input", { type: "search", "aria-label": "搜索全部常见问题", placeholder: "搜索全部问题，如 A 股、公式、样本外…" });
  const groups = Object.keys(topics);
  const choices = groups.map(group => button(group, () => {
    input.value = "";
    category = group;
    show();
  }, "learn-item"));
  let category = groups[0];
  const normalize = value => value.toLowerCase().replace(/\s/g, "");
  function show() {
    const query = normalize(input.value);
    const entries = query
      ? Object.values(topics).flat().filter(parts => normalize(parts.join(" ")).includes(query))
      : topics[category];
    choices.forEach((choice, i) => choice.setAttribute("aria-pressed", String(!query && category === groups[i])));
    count.textContent = (query ? "搜索结果" : category) + " · " + entries.length + " 个问题";
    list.replaceChildren(...entries.map(([question, answer]) =>
      el("details", {}, el("summary", {}, question), el("p", {}, answer))));
    if (!entries.length) list.append(el("p", {}, "未找到相关问题。请缩短关键词，或选择其他分类。"));
  }
  input.addEventListener("input", show);
  show();
  return el("div", { class: "learn-columns" },
    el("div", { class: "learn-rail" }, el("strong", {}, "按主题浏览"), el("div", { class: "learn-picks" }, choices)),
    el("div", { class: "learn-card" }, input, count, list));
}

function reading() {
  function group(title, resources) {
    return el("section", { class: "learn-card" }, el("h2", {}, title),
      resources.map(([level, name, blurb, href]) => el("div", { class: "learn-resource" },
        el("span", { class: "learn-eyebrow" }, level),
        el("h3", {}, href ? el("a", { href, target: "_blank", rel: "noopener noreferrer" }, name, " ↗", el("span", { class: "sr" }, "在新窗口打开")) : name),
        el("p", {}, blurb))));
  }
  return el("div", {}, el("div", { class: "learn-books" }, group("书籍", books), group("播客", podcasts)),
    el("p", { class: "learn-deck" }, "以上资料由第三方出版或制作，观点不代表 AlphaLens，也不构成投资建议。"));
}

function terms() {
  return el("dl", { class: "terms" }, Object.entries(TERMS).map(([word, help]) => el("div", {}, el("dt", {}, word), el("dd", {}, help))));
}

// The reference comes with the engine, so it always matches what a formula may contain.
function formulas({ tryFormula }, status) {
  const book = status?.handbook;
  if (!book) return el("p", { class: "learn-lead" }, "当前运行的程序版本较旧，不包含公式手册。请重新启动本机程序后刷新页面。");
  const list = (rows) => el("dl", { class: "manual" }, rows.map(([code, about]) => el("div", {}, el("dt", {}, el("code", {}, code)), el("dd", {}, about))));
  return el("div", { class: "formulas" },
    el("h2", {}, "公式示例"), el("p", { class: "learn-lead" }, "公式在每个交易日为每只股票计算一个因子值，因子值越高，排名越靠前。以下示例可直接用于检验。"),
    el("div", { class: "recipes" }, book.examples.map((e) => el("article", {}, el("span", { class: "level" }, e.level), el("h3", {}, e.title), el("code", {}, e.formula), el("p", {}, e.about),
      button("检验该公式", () => tryFormula(e), "act outline")))),
    el("h2", {}, "可用字段"), list(book.fields.map((f) => [f.name, `${f.label}。${f.about}`])),
    book.categories.map((c) => [el("h2", {}, c.title), el("p", { class: "learn-lead" }, c.about),
      list(status.operators.filter((o) => o.category === c.id).map((o) => [o.signature, o.about]))]));
}

export function renderLearn(root, actions, status) {
  const key = location.hash.split("/")[1];
  const pages = { lessons: course, terms, formulas, prompts: templates, faq: questions, reading };
  const active = Object.hasOwn(pages, key) ? key : "lessons";
  root.replaceChildren(el("section", { class: "learn-wrap" },
    learnHead("learn/" + active),
    pages[active](actions, status)));
}
