.PHONY: install test demo serve site calibrate clean

install:
	python -m pip install -e ".[dev]"

test:
	pytest -q

demo:
	python scripts/run_demo.py --rounds 3

serve:
	python scripts/serve.py

site:
	python scripts/build_site.py

calibrate:
	python scripts/calibrate.py

clean:
	rm -rf .pytest_cache dist reports/latest_report.md
	find . -type d -name "__pycache__" -prune -exec rm -rf {} +
