#!/usr/bin/env bash
set -euo pipefail

REPORT_PATH="${1:-reports/latest_report.md}"
TITLE="${2:-Alpha Agent Research Report}"

python - <<PY
from alpha_agent.integrations.feishu_cli import publish_markdown_report
print(publish_markdown_report("$REPORT_PATH", "$TITLE"))
PY
