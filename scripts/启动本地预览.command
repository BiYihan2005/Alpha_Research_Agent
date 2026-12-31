#!/bin/zsh
# macOS launcher. Use existing packages only and keep preview history separate.
set -eu
cd "${0:A:h:h}"
export PYTHONDONTWRITEBYTECODE=1
unset LLM_API_KEY LLM_BASE_URL LLM_MODEL
for runtime in "$PWD/.venv/bin/python" python3 "$HOME/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3"; do
  if "$runtime" -c 'import sys; assert sys.version_info >= (3, 10); import numpy, pandas' 2>/dev/null; then
    echo "请在浏览器打开 http://127.0.0.1:8875/ 。保留此窗口，按 Ctrl+C 停止预览。"
    exec "$runtime" -u scripts/serve.py --port 8875 --db alphalens-preview.db
  fi
done
echo "需要 Python 3.10 或以上版本及项目依赖，请参阅 README.md 中的本机运行说明。"
exit 1
