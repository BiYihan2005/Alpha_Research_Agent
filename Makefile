.PHONY: install test demo demo-idea feishu clean

install:
	python -m pip install --upgrade pip
	pip install -e ".[dev]"

test:
	pytest -q

demo:
	python scripts/run_demo.py --config configs/demo.yaml --mock-llm

demo-idea:
	python scripts/run_demo.py --config configs/demo.yaml --mock-llm --idea "我觉得放量滞涨可能代表资金出货" --site-source QuantPedia

feishu:
	bash scripts/publish_report_to_feishu.sh reports/latest_report.md "Alpha Agent Research Report"

clean:
	rm -rf .pytest_cache outputs alpha_agent.db reports/latest_report.md
	find . -type d -name "__pycache__" -prune -exec rm -rf {} +
	find . -type f -name "*.pyc" -delete
