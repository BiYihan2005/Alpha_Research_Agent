# 部署

## 本机

```bash
pip install -e ".[dev]"
python scripts/serve.py --port 8765 --db alpha_agent.db
```

服务只监听 `127.0.0.1`，会拒绝其他来源的请求。它没有登录功能，不要改成对外开放。

接入真实模型：安装 `.[llm]`，把 `.env.example` 复制为 `.env` 并填写 `DEEPSEEK_API_KEY`。密钥只在本机后端读取，不会发送到网页。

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
connect-src 'self' https://cdn.jsdelivr.net
worker-src 'self'
```

使用 `--pyodide-dir` 时可以去掉两处 jsDelivr。缺少这些权限时，引擎无法启动，页面会说明原因并只显示预计算示例。

## 更新 GPT Sites

GPT Sites 只能通过 ChatGPT 或 Codex 发布，服务端是 Cloudflare Worker，不能运行 Python。

1. 运行 `python scripts/build_site.py`。
2. 在 Codex 中打开站点项目，把 `dist/` 的内容设为静态资源。
3. 按上面的响应头更新站点的安全策略。
4. 保留原有 Worker、D1 数据和试用额度，不要删除。
5. 发布后打开首页，确认能看到标为“预计算示例”的结果；再点“生成研究方案”，确认右上角显示“计算位置：你的浏览器”。

## 发布到飞书（可选）

安装并登录 `lark-cli` 后，命令行加上 `--feishu` 会把报告发布为飞书文档。
