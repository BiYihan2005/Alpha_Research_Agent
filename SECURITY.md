# Security Policy

Alpha Research Agent is a local-first quantitative research prototype. The system may interact with LLM APIs, optional Feishu/Lark CLI sessions and user-supplied market data, so credential and data boundaries should be explicit.

---

## 1. Secrets and credentials

Never commit real credentials to this repository. This includes:

- DeepSeek API keys;
- OpenAI-compatible API keys;
- Feishu/Lark access tokens, refresh tokens or tenant tokens;
- cookies or browser-exported login states;
- brokerage credentials;
- paid data vendor tokens;
- `.env` files;
- terminal screenshots containing account names or tokens.

Use `.env.example` only as a placeholder template:

```bash
cp .env.example .env
```

Then put local secrets in `.env`. The `.gitignore` file excludes `.env` and `.env.*` by default while allowing `.env.example`.

---

## 2. Data boundary

The repository should only contain synthetic sample data and documentation-safe examples. Do not commit:

- private trading data;
- licensed vendor data;
- account-specific Feishu documents;
- local experiment databases containing private notes;
- downloaded PDFs that cannot be redistributed;
- generated reports containing confidential research ideas.

Generated files such as `alpha_agent.db`, `outputs/` and `reports/latest_report.md` are local artifacts. They are useful for research iteration but should be reviewed before sharing.

---

## 3. Execution boundary

The DSL engine is intentionally restricted. It should not execute arbitrary Python code from users or LLMs. All formulas must pass:

1. AST whitelist validation;
2. allowed variable validation;
3. operator registry validation;
4. signature validation;
5. unsupported operator rejection.

Do not replace this path with `eval` on raw LLM output.

---

## 4. Trading boundary

This project does not connect to brokers, does not place orders, does not log in to WorldQuant BRAIN and does not automatically submit alphas to any external platform. It is a research workflow system. Any real trading or platform submission layer should be designed as a separate, permissioned and audited system.

---

## 5. Recommended local checks before sharing

```bash
git status --ignored
grep -RInE "sk-|api[_-]?key|secret|token|password|authorization|bearer" . \
  --exclude-dir=.git --exclude-dir=.venv --exclude-dir=__pycache__
pytest -q
```

A clean result does not guarantee the absence of all secrets, but it catches common mistakes.

---

## 6. Reporting security issues

If a security issue is found, report it privately to the maintainer. Do not post real tokens, API keys, account identifiers or private data in a public issue, discussion, commit or screenshot.
