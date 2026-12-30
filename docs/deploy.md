# 部署

## 本机

```bash
pip install -e ".[dev]"
python scripts/serve.py --port 8765 --db alpha_agent.db
```

服务只监听 `127.0.0.1`，会拒绝其他来源的请求。它没有登录功能，不要改成对外开放。

接入真实模型：在页面里填写自己的 Key，或者把 `.env.example` 复制为 `.env` 后填写。部署的站点不包含任何 Key，也没有代理接口，访客只能使用自己的 Key。

## 静态站点

```bash
python scripts/build_site.py
python -m http.server 8766 --bind 127.0.0.1 --directory dist
```

`dist/` 是完整的静态网站，可以放到任何静态托管。首次检验时，浏览器会从 jsDelivr 下载约 20 MB 的 Pyodide 运行文件。

如果托管平台或访客网络不能使用 jsDelivr，请下载 Pyodide 0.29.3，连同 numpy、pandas、sqlite3 及其依赖的包放进一个目录，然后：

```bash
python scripts/build_site.py --pyodide-dir /path/to/pyodide
```

### 响应头

页面自带内容安全策略。如果平台另外设置了响应头，至少需要允许：

```text
script-src 'self' 'wasm-unsafe-eval' https://cdn.jsdelivr.net
connect-src 'self' https://cdn.jsdelivr.net https://api.deepseek.com https://api.moonshot.cn https://dashscope.aliyuncs.com https://api.openai.com https://openrouter.ai
worker-src 'self'
```

使用 `--pyodide-dir` 时可以去掉两处 jsDelivr。后五个地址只在访客接入自己的模型时用到。缺少这些权限时，引擎无法启动，页面会说明原因并只显示预计算示例。

## GitHub Pages

在线演示由 [`pages.yml`](../.github/workflows/pages.yml) 发布：每次更新 `main` 时先跑测试，再构建并发布 `dist/`。

首次使用需要在仓库里手动打开一次：**Settings → Pages → Source → GitHub Actions**。之后地址是 <https://biyihan2005.github.io/Alpha_Research_Agent/>。

发布后请确认两件事：首页能看到标为“预计算示例”的结果；点“生成研究方案”后，右上角显示“计算位置：你的浏览器”。

## 发布到飞书（可选）

安装并登录 `lark-cli` 后，命令行加上 `--feishu` 会把报告发布为飞书文档。
