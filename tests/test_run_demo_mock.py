import subprocess
import sys


def test_run_demo_mock_completes():
    result = subprocess.run(
        [sys.executable, "scripts/run_demo.py", "--config", "configs/demo.yaml", "--mock-llm", "--site-source", "QuantPedia"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert "Alpha Research Agent demo completed" in result.stdout
