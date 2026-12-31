"""Check the actual ES module against the offline catalogue without requiring a browser."""

import json
import shutil
import subprocess

import pytest
from build_site import make_snapshot
from conftest import ROOT

NODE = shutil.which("node")


@pytest.mark.skipif(not NODE, reason="Node.js is optional for the Python engine")
def test_plain_language_matches_saved_checks(tmp_path):
    # Mark these files as ES modules even on Node versions that default .js to CommonJS.
    (tmp_path / "package.json").write_text('{"type":"module"}', encoding="utf-8")
    for name in ("dom.js", "explain.js"):
        shutil.copyfile(ROOT / "web" / name, tmp_path / name)
    runs = make_snapshot()["runs"]
    script = """
        import { readFileSync } from 'node:fs';
        import { explain, formulaHelp, checkHelp } from './explain.js';
        const runs = JSON.parse(readFileSync(0, 'utf8'));
        const result = {};
        for (const [name, record] of Object.entries(runs)) {
            const before = JSON.stringify(record);
            result[name] = explain(record);
            if (before !== JSON.stringify(record)) throw Error('Display changed a run');
            if (explain({...record, stored:false}) !== result[name]) throw Error('Live result differs');
        }
        result.lookAhead = formulaHelp('look_ahead');
        result.significance = checkHelp('significance');
        process.stdout.write(JSON.stringify(result));
    """
    result = subprocess.run(
        [NODE, "--input-type=module", "-e", script], cwd=tmp_path, encoding="utf-8",
        input=json.dumps(runs), capture_output=True, timeout=30,
    )
    assert result.returncode == 0, result.stderr
    text = json.loads(result.stdout)
    assert "合成数据" in text["demo-stall"]
    assert "不够明显" in text["demo-null"]
    assert "样本外检验未达到标准" in text["demo-break"]
    assert "8 个标的" in text["demo-us8"]
    assert "相反" in text["real-1"]
    assert all(s in text["real-2"] for s in ("2 个公式", "0.0366", "0.0250"))
    assert "蒙对" not in text["real-2"] and "3.8%" not in text["real-2"]
    assert "交易成本" in text["real-3"]
    assert "未来" in text["lookAhead"] and "门槛" in text["significance"]
    assert "跑赢" in text["cn-rebound"] and "相反" in text["cn-rebound"]
    assert "跑输" in text["cn-stall"] and "相反" in text["cn-stall"]
    assert "样本外检验未达到标准" in text["cn-vol"]
    for name in ("cn-rebound", "cn-stall", "cn-vol"):
        assert "合成数据" not in text[name]
        assert any(r["title"] in text[name] for r in runs[name]["results"] if r["role"] == "candidate")
        assert "undefined" not in text[name] and "NaN" not in text[name]
