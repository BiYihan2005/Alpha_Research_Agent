# Feishu / Lark CLI Integration

Alpha Research Agent can optionally publish Markdown research reports through the official Lark/Feishu CLI. This integration is deliberately optional: local report generation, CSV output and SQLite memory all work without Feishu/Lark.

---

## 1. Why use Feishu/Lark CLI

Factor research often produces many small artifacts: experiment notes, formula rankings, failure reasons, follow-up tasks and comparisons across runs. Keeping these only in local files makes collaboration and review difficult.

The Feishu/Lark CLI integration is intended for:

- archiving Markdown reports into a workspace;
- sharing experiment summaries with collaborators;
- preserving research logs outside the local machine;
- preparing a future Feishu Base experiment registry.

It is not required for the local agent loop.

---

## 2. Official CLI links

```text
https://github.com/larksuite/cli
https://open.feishu.cn/document/mcp_open_tools/feishu-cli-let-ai-actually-do-your-work-in-feishu
```

The CLI is maintained by the Lark/Feishu ecosystem and exposes command-line operations for Docs, Drive, Base, Sheets, Calendar, Messenger and related workflows.

---

## 3. Local installation and login

Install:

```bash
npx @larksuite/cli@latest install
```

Initialize configuration:

```bash
lark-cli config init --new
```

Login:

```bash
lark-cli auth login --recommend
```

Check status:

```bash
lark-cli auth status
```

Authentication artifacts are managed by the CLI. Do not copy tokens or login outputs into this repository.

---

## 4. Publish a report

After running the agent:

```bash
python scripts/run_demo.py --config configs/demo.yaml --mock-llm
```

Publish the generated Markdown report:

```bash
bash scripts/publish_report_to_feishu.sh reports/latest_report.md "Alpha Agent Research Report"
```

The script calls:

```python
alpha_agent.integrations.feishu_cli.publish_markdown_report
```

If `lark-cli` is not installed, the integration returns a skipped status instead of breaking the local research run.

---

## 5. Configuration

`configs/demo.yaml` contains:

```yaml
feishu:
  enabled: false
  report_title_prefix: "Alpha Agent Research Report"
```

When enabled, `scripts/run_demo.py` attempts to publish the generated report after local evaluation. For most local experiments, it is cleaner to keep this disabled and publish manually only when a run is worth preserving.

---

## 6. Integration boundary

The current integration only publishes Markdown text. It does not:

- read private Feishu documents;
- scrape workspace content;
- store Feishu tokens in the repository;
- create or modify Feishu Base tables;
- send Feishu bot notifications;
- manage permissions.

Those features can be added later as separate, permission-aware modules.

---

## 7. Roadmap

A richer research-collaboration layer could include:

1. **Feishu Docs report archive**: one document per experiment run.
2. **Feishu Base experiment table**: run ID, hypothesis, factor family, best formula, IC, ICIR, status, report link.
3. **Task extraction**: next experiments converted into tasks.
4. **Manual approval**: only publish accepted or reviewed runs.
5. **Bi-directional notes**: human comments from Feishu imported back into local experiment memory.

Any future extension should preserve a local-first fallback path.
