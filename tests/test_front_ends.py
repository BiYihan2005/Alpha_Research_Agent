"""Server, static build and command line must return what the engine returns."""

import http.client
import json
import subprocess
import sys
import threading
import zipfile
from pathlib import Path

import pytest
from conftest import ROOT

from alpha_agent.service import ResearchService

VOLATILE = {"run_id", "parent_run_id", "created_at", "runtime", "experiment_id"}


def stable(value):
    if isinstance(value, dict):
        return {k: stable(v) for k, v in value.items() if k not in VOLATILE}
    return [stable(v) for v in value] if isinstance(value, list) else value


@pytest.fixture
def server():
    from serve import make_server

    httpd = make_server(ResearchService(), 0)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield httpd.server_address[1]
    httpd.shutdown()
    httpd.server_close()


def post(port, body, headers=None, path="/api"):
    link = http.client.HTTPConnection("127.0.0.1", port, timeout=20)
    link.request("POST", path, body if isinstance(body, (str, bytes)) else json.dumps(body), {"Content-Type": "application/json", **(headers or {})})
    reply = link.getresponse()
    return reply.status, json.loads(reply.read())


def test_http_returns_exactly_what_the_engine_returns(server, service, run):
    over_http = run(lambda method, params: post(server, {"method": method, "params": params})[1])
    assert stable(over_http) == stable(run(service))


@pytest.mark.parametrize("body, headers, status", [
    ({"method": "status"}, {"Host": "evil.example"}, 403),
    ({"method": "status"}, {"Origin": "https://evil.example"}, 403),
    ({"method": "status"}, {"Content-Type": "text/plain"}, 415),
    ("not json", {}, 400), ("[1]", {}, 400), ("", {}, 413),
])
def test_server_refuses_foreign_or_malformed_requests(server, body, headers, status):
    assert post(server, body, headers)[0] == status


def test_server_does_not_serve_files_outside_web(server):
    link = http.client.HTTPConnection("127.0.0.1", server)
    link.request("GET", "/../pyproject.toml")
    assert link.getresponse().status == 404


@pytest.fixture(scope="module")
def dist(tmp_path_factory):
    out = tmp_path_factory.mktemp("site") / "dist"
    subprocess.run([sys.executable, str(ROOT / "scripts" / "build_site.py"), "--output", str(out)], check=True, capture_output=True)
    return out


def test_stored_examples_match_a_fresh_run(dist, run):
    snapshot = json.loads((dist / "data" / "snapshot.json").read_text(encoding="utf-8"))
    real = [r for r in snapshot["runs"].values() if r["dataset"]["kind"] == "api"]
    assert len(real) == 3 and all("close" not in r for r in real) and len(snapshot["runs"]) == 8
    for stored in snapshot["runs"].values():
        if stored in real:  # Needs the network. scripts/real_example.py makes these again.
            continue
        fresh = run(ResearchService(), stored["question"], stored["dataset"]["id"], mode=stored["mode"])
        assert stable(fresh) == stable(stored)


def test_packaged_engine_runs_on_its_own(dist, tmp_path):
    """The zip the browser loads must work without anything else from the repository."""
    zipfile.ZipFile(dist / "engine.zip").extractall(tmp_path)
    code = ("from alpha_agent.service import ResearchService as R; import alpha_agent; s=R();"
            "p=s.call('plan',{'question':'放量但涨不动的股票，未来 5 日会跑输吗？','dataset':'us8'}); r=s.call('start',{'plan':p})\n"
            "while r['status']=='running': r=s.call('step',{'run_id':r['run_id']})\nprint(alpha_agent.__file__); print(r['conclusion']['level'])")
    done = subprocess.run([sys.executable, "-c", code], cwd=tmp_path, capture_output=True, text=True, encoding="utf-8", check=True)
    where, level = done.stdout.split()[-2:]
    assert Path(where).resolve().is_relative_to(tmp_path.resolve()) and level == "insufficient"


def test_page_contains_no_second_engine():
    code = "".join(p.read_text(encoding="utf-8") for p in (ROOT / "web").glob("*.js"))
    assert not [word for word in ("ts_mean(", "spearman", "function rank") if word in code.replace('placeholder: "rank(ts_mean(volume, 5) / ts_mean(volume, 20))"', "")]


def test_command_line_follows_safe_next_steps(tmp_path):
    done = subprocess.run([sys.executable, str(ROOT / "scripts" / "run_demo.py"), "--rounds", "3"], cwd=tmp_path, capture_output=True, text=True, encoding="utf-8", check=True)
    assert "合成市场 B" in done.stdout
    assert (tmp_path / "reports" / "latest_report.md").read_text(encoding="utf-8").startswith("# ")


def test_command_line_asks_for_a_missing_direction(tmp_path):
    done = subprocess.run([sys.executable, str(ROOT / "scripts" / "run_demo.py"), "--goal", "跌多了之后怎么样"], cwd=tmp_path, capture_output=True, text=True, encoding="utf-8")
    assert done.returncode != 0 and "--outcome" in done.stderr
