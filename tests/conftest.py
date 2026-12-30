import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for folder in (ROOT, ROOT / "scripts"):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

from alpha_agent.service import ResearchService

QUESTION = "短期交易量突然增加而股价上涨乏力时，未来五日收益是否可能反转？"
JOINT = "rank(volume / ts_mean(volume, 20)) * (1 - rank(close / ts_delay(close, 5)))"


@pytest.fixture
def service():
    return ResearchService()


@pytest.fixture
def run():
    """Plan, confirm and finish one round, the way every front end does."""

    def go(service, question=QUESTION, dataset="stall", **extra):
        call = service.call if hasattr(service, "call") else service
        plan = call("plan", {"question": question, "dataset": dataset, **extra})
        assert "error" not in plan, plan
        record = call("start", {"plan": plan})
        while record.get("status") == "running":
            record = call("step", {"run_id": record["run_id"]})
        assert record.get("status") == "done", record
        return record

    return go
