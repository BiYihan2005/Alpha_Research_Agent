"""Server, static build and command line must return what the engine returns."""

import http.client
import json
import re
import subprocess
import sys
import threading
import zipfile
from contextlib import contextmanager
from pathlib import Path

import pytest
from conftest import ROOT

from alpha_agent.service import EXAMPLES, ResearchService

VOLATILE = {"run_id", "parent_run_id", "created_at", "runtime", "experiment_id"}


def stable(value):
    if isinstance(value, dict):
        return {k: stable(v) for k, v in value.items() if k not in VOLATILE}
    return [stable(v) for v in value] if isinstance(value, list) else value


@contextmanager
def running_server(**kwargs):
    from serve import make_server

    service = ResearchService()
    with make_server(service, 0, **kwargs) as httpd:
        threading.Thread(target=httpd.serve_forever, args=(0.02,), daemon=True).start()
        try:
            yield httpd.server_address[1]
        finally:
            httpd.shutdown()
            service.store.close()


@pytest.fixture
def server():
    with running_server() as port:
        yield port


def examples(port, headers=None):
    link = http.client.HTTPConnection("127.0.0.1", port, timeout=20)
    link.request("GET", "/data/snapshot.json", headers=headers or {})
    reply = link.getresponse()
    return reply.status, json.loads(reply.read())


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


def test_local_catalog_is_cached_and_separate_from_experiment_memory(server, monkeypatch):
    import serve

    assert examples(server, {"Origin": "https://evil.example"})[0] == 403
    status, first = examples(server)
    assert status == 200 and len(first["runs"]) == 11
    assert first["quotes"][0]["asset"] == "600519.SH"
    monkeypatch.setattr(serve, "make_snapshot", lambda: pytest.fail("rebuilt the catalogue"))
    assert examples(server) == (200, first)
    assert post(server, {"method": "history"}) == (200, {"runs": []})


def test_local_catalog_failure_does_not_disable_the_engine(server, monkeypatch):
    import serve

    def broken():
        raise RuntimeError("unavailable")

    monkeypatch.setattr(serve, "make_snapshot", broken)
    assert examples(server)[0] == 503
    assert post(server, {"method": "status"})[1]["sources"][0]["id"] == "rules"


def test_offline_flag_never_reads_model_configuration(monkeypatch):
    import serve

    monkeypatch.setattr(serve, "from_environment", lambda: pytest.fail("read model settings"))
    monkeypatch.setattr(sys, "argv", ["serve.py", "--db", ":memory:", "--port", "0", "--offline"])
    monkeypatch.setattr(serve.ThreadingHTTPServer, "serve_forever", lambda self: None)
    serve.main()


def test_offline_server_refuses_external_methods_and_runs_locally(run, monkeypatch):
    import serve

    def unexpected(*args, **kwargs):
        pytest.fail("dispatched an external request")

    for method in ("connect_model", "list_models", "market_start", "market_step"):
        monkeypatch.setattr(ResearchService, method, unexpected)
    monkeypatch.setattr(serve, "make_snapshot", lambda: {"status": {"sources": []}})
    with running_server(offline=True) as port:
        status = post(port, {"method": "status"})[1]
        assert status["offline"] and not status["providers"] and not status["markets"]
        assert examples(port)[1]["status"]["offline"]
        for method, params in [
            ("connect_model", {}), ("list_models", {}), ("market_start", {}), ("market_step", {}),
            ("plan", {"mode": "llm"}), ("next", {"ask_model": True}), ("start", {"plan": {"mode": "llm"}}),
        ]:
            assert "离线模式" in post(port, {"method": method, "params": params})[1]["error"]
        local = run(lambda method, params: post(port, {"method": method, "params": params})[1], dataset="cn30")
        assert local["mode"] == "rules"


@pytest.fixture(scope="module")
def dist(tmp_path_factory):
    out = tmp_path_factory.mktemp("site") / "dist"
    subprocess.run([sys.executable, str(ROOT / "scripts" / "build_site.py"), "--output", str(out)], check=True, capture_output=True)
    return out


def test_stored_examples_match_a_fresh_run(dist, run):
    snapshot = json.loads((dist / "data" / "snapshot.json").read_text(encoding="utf-8"))
    real = [r for r in snapshot["runs"].values() if r["dataset"]["kind"] == "api"]
    assert len(real) == 3 and all("close" not in r for r in real) and len(snapshot["runs"]) == 11
    history = snapshot["history"]["runs"]
    assert [r["run_id"] for r in history] == list(snapshot["runs"]) == list(snapshot["reports"])
    assert all(row["stored"] for row in history)
    for i, key in enumerate(("cn-rebound", "cn-stall", "cn-vol")):
        assert history[i]["run_id"] == key
        assert snapshot["runs"][key]["question"] == EXAMPLES[(1, 0, 2)[i]]["question"]
        assert snapshot["runs"][key]["dataset"]["id"] == "cn30"
    for stored in snapshot["runs"].values():
        assert stored["stored"] and "预计算示例" in snapshot["reports"][stored["run_id"]]["markdown"]
        if stored in real:  # Needs the network. scripts/real_example.py makes these again.
            continue
        fresh = run(ResearchService(), stored["question"], stored["dataset"]["id"], mode=stored["mode"])
        assert stable(fresh) == stable({k: v for k, v in stored.items() if k != "stored"})


def test_home_charts_match_the_last_ninety_sessions(dist, service):
    quotes = json.loads((dist / "data" / "snapshot.json").read_text(encoding="utf-8"))["quotes"]
    assert [(q["asset"], q["name"]) for q in quotes] == [
        ("600519.SH", "贵州茅台"), ("600036.SH", "招商银行"), ("601318.SH", "中国平安"),
    ]
    for quote in quotes:
        data = service.call("bars", {"dataset": "cn30", "asset": quote["asset"]})
        columns = [data[k][-90:] for k in ("dates", "open", "high", "low", "close")]
        assert quote["bars"] == [list(values) for values in zip(*columns)]


@pytest.mark.parametrize("stock, crypto", [
    ("cn-vol", "real-3"), ("cn-rebound", "real-2"), ("cn-stall", "real-1"),
])
def test_cross_market_examples_hold_the_question_and_protocol_fixed(dist, stock, crypto):
    runs = json.loads((dist / "data" / "snapshot.json").read_text(encoding="utf-8"))["runs"]
    a, b = runs[stock], runs[crypto]
    assert a["dataset"]["id"] == "cn30" and b["dataset"]["id"] == "api-binance"
    assert a["dataset"]["fingerprint"] != b["dataset"]["fingerprint"]
    # The stored record keeps the words it was asked with, so compare what was understood.
    for key in ("engine", "spec", "answers", "trials"):
        assert a[key] == b[key]
    assert a["hypothesis"]["statement"] == b["hypothesis"]["statement"].replace("币种", "股票")
    assert len(a["results"]) == len(b["results"])
    for x, y in zip(a["results"], b["results"]):
        for key in ("formula", "role", "direction", "controls"):
            assert x[key] == y[key]
    if stock == "cn-vol":
        # The guided exercise reveals the held-out check, never a fabricated score.
        candidate = a["results"][0]
        assert candidate["in_sample"]["rank_ic"] > 0
        assert candidate["out_sample"]["rank_ic"] > 0
        assert any(c["id"] == "out_sample" and not c["passed"] for c in candidate["checks"])


def test_packaged_engine_runs_on_its_own(dist, tmp_path):
    """The zip the browser loads must work without anything else from the repository."""
    with zipfile.ZipFile(dist / "engine.zip") as archive:
        assert "data_sample/cn30_daily.csv" in archive.namelist()
        assert "CC BY 4.0" in archive.read("data_sample/cn30.md").decode()
        archive.extractall(tmp_path)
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


def test_every_address_in_the_site_carries_the_release(dist):
    """A returning visitor with old files in the cache must not get half of a new release."""
    page = (dist / "index.html").read_text(encoding="utf-8")
    version = re.search(r'src="app\.js\?v=(\w{8})"', page).group(1)
    local = [a for a in re.findall(r'(?:href|src)="([^"#]+\.(?:js|css)[^"]*)"', page) if "://" not in a]
    for path in dist.glob("*.js"):
        text = path.read_text(encoding="utf-8")
        local += re.findall(r'^(?:import|export) .*?"(\./[^"]+)"', text, re.M) + re.findall(r'"((?:worker\.js|engine\.zip|data/snapshot\.json)[^"]*)"', text)
    assert len(local) > 30 and all(a.endswith(f"?v={version}") for a in local), [a for a in local if version not in a]
