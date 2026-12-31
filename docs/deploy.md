# 部署

## 本机离线运行

使用 Python 3.10 或更高版本，在仓库根目录的虚拟环境中运行。首次安装依赖通常需要联网。

```bash
python -m pip install -e ".[dev]"
python scripts/serve.py --offline
```

浏览器打开 <http://127.0.0.1:8765/>。本机 Python 运行引擎，初次加载会准备预计算案例。“检验”页底部应显示「离线模式，只在本机计算」，支持内置样本和本地 CSV。此模式不读取模型配置，关闭外部行情、模型和语音输入。查看外部阅读资料仍需联网。

1. 在首页点击 **查看示例讲解**，判断低波动股票在样本外能否跑赢同期平均。查看示例不会影响个人实验的统计门槛。
2. 在 **检验** 页填写假设，在第二步选择 **按 2024、2025 年分别检验**。完成后检查 2024、2025 年各自的判断依据，在 **我的实验** 查看两条记录。两次检验使用相同的 30 只股票、公式、预测期和方向，各年独立计算并切分时间段。对同一段历史重复检验不能提供新的独立证据。
3. 在 **检验** 页选择条件，组成“过去 5 日跌幅较大的股票，未来 5 日会跑赢其他股票吗？”，确认方案并开始检验，完成后点击 **导出报告**。

本机默认使用 `alpha_agent.db` 存储个人记录。可指定端口和文件名，例如 `python scripts/serve.py --offline --port 8765 --db alpha_agent.db`。服务只监听 `127.0.0.1`，会拒绝其他来源的请求。该服务不含登录验证，请勿对外开放。

如需外部行情接口（含 Tushare Pro）或自选模型，按 Ctrl+C 结束后用 `python scripts/serve.py` 重启，再打开 **数据与接口** 页填写。联网模式会尝试读取本机环境配置，也支持通过页面输入个人 Key。连接测试及后续请求可能产生费用。

## 静态站点

```bash
python scripts/build_site.py
python -m http.server 8766 --bind 127.0.0.1 --directory dist
```

`dist/` 包含静态页面、只读示例 `data/snapshot.json` 和引擎 `engine.zip`。打开 <http://127.0.0.1:8766/> 预览。构建使用本地数据和归档结果，无需行情或模型接口。请只发布 `dist/`，不要上传数据库、个人报告或 `.env`。

静态版浏览器通过 Pyodide 运行同一份 Python 代码。首次计算或恢复已有记录时，默认从 jsDelivr 加载约 20 MB 的运行文件。实验记录保存在当前浏览器的 IndexedDB。两种版本的学习进度和收藏都只在当前浏览器保存。受浏览器存储设置影响，重要结果建议导出。

内置沪市样本来自 zcxi/suju，原数据卡标注 CC BY 4.0。事后选样存在幸存者偏差，复权口径未披露。再分发时请保留[样本署名、许可及加工说明](../data_sample/cn30.md)。构建脚本会将这份说明一并打包。

如果托管平台或访客网络不能使用 jsDelivr，请下载 Pyodide 0.29.3，连同 numpy、pandas、sqlite3 及其依赖的包放进一个目录，构建时指定该目录。

```bash
python scripts/build_site.py --pyodide-dir /path/to/pyodide
```

### 响应头

页面自带内容安全策略。外部响应头需兼容运行引擎和所选服务所需的权限。

```text
script-src 'self' 'wasm-unsafe-eval' https://cdn.jsdelivr.net
connect-src 'self' https: http://localhost:* http://127.0.0.1:*
worker-src 'self'
```

`connect-src` 放开了 https，因为访客可以填写自己的模型地址。脚本来源仍然受限，网页上的文字也不会当作代码执行。如果不需要这个功能，可以改成具体的服务地址。使用 `--pyodide-dir` 时可以去掉 jsDelivr。缺少这些权限时，引擎无法启动，页面会说明原因并只显示预计算示例。

## GitHub Pages

仓库 **Settings → Pages → Source** 选择 **GitHub Actions**。[`pages.yml`](../.github/workflows/pages.yml) 在推送到 `main` 或手动触发时先运行测试，再构建并发布 `dist/`。目标地址为 <https://biyihan2005.github.io/AlphaLens/>。

发布后用新的浏览器窗口核验。首页应显示 A 股预计算案例。在 **检验** 页做一次检验，确认页面底部的计算位置为「你的浏览器」，刷新后到 **我的实验** 检查记录是否保留。若只能查看预计算案例，请检查 CDN、内容安全策略和 `engine.zip` 的加载情况。

### 社区讨论

“学习与社区 → 讨论与书单”读取本仓库公开的 Issues，只显示标题以 `[分享检验]`、`[提问]`、`[推荐资料]` 开头的帖子，并且只当作纯文字显示。发帖按钮会打开 `.github/ISSUE_TEMPLATE/` 里对应的模板，模板要合并到默认分支后才生效。GitHub 对未登录的读取有次数限制，读不到时页面会给出直达链接。离线模式不读取。

如将项目迁移至其他仓库，需同时修改 `web/community.js` 开头的仓库地址。

## 命令行用法

以下命令按系统建议自动完成三轮检验。

```bash
python scripts/run_demo.py --rounds 3
```

```bash
# 检验自定义公式，须事先指定方向
python scripts/run_demo.py --formula "rank(ts_std_dev(return, 20))" --outcome lower

# 使用自己的日频数据：date,asset,open,high,low,close,volume
python scripts/run_demo.py --input-csv prices.csv --goal "过去 5 日跌幅较大的股票，未来 5 日会跑赢吗"

# 下载行情，需要 pip install -e ".[yfinance]"
python scripts/run_demo.py --ticker AAPL MSFT NVDA --goal "过去 5 日跌幅较大的股票，未来 5 日会跑赢吗"

# 使用固定回复模拟模型，验证接入模型后的完整流程
python scripts/run_demo.py --mock-llm

# 使用真实模型。将 .env.example 复制为 .env，并填写自己的 Key
python scripts/run_demo.py --llm
```

## 发布到飞书（可选）

安装并登录 `lark-cli` 后，命令行加上 `--feishu` 会将报告发布为飞书文档。
