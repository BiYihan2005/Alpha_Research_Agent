"""The page's own text helpers, and a check that scripts and markup agree on names."""

import json
import re
import shutil
import subprocess

import pytest
from conftest import ROOT

NODE = shutil.which("node")
WEB = ROOT / "web"


def run_module(tmp_path, script, payload):
    (tmp_path / "package.json").write_text('{"type":"module"}', encoding="utf-8")
    for name in ("dom.js", "ask.js", "community.js"):
        shutil.copyfile(WEB / name, tmp_path / name)
    result = subprocess.run([NODE, "--input-type=module", "-e", script], cwd=tmp_path, encoding="utf-8",
                            input=json.dumps(payload), capture_output=True, timeout=30)
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)


def test_every_looked_up_id_exists_in_the_page():
    page = (WEB / "index.html").read_text(encoding="utf-8")
    ids = set(re.findall(r'\bid="([^"]+)"', page))
    made = {"edit-formulas", "edit-choices", "csv"}
    for path in WEB.glob("*.js"):
        looked_up = set(re.findall(r'\$\("([^"]+)"\)', path.read_text(encoding="utf-8")))
        assert looked_up <= ids | made, (path.name, looked_up - ids - made)


def test_every_internal_link_has_a_page():
    known = {"home", "lab", "guide", "learn", "ideas", "data", "book", "about", "content"}
    known |= {f"learn/{page}" for page in ("lessons", "terms", "formulas", "prompts", "faq", "reading")} | {"ideas/talk", "data/model", "data/market"}
    text = "".join(p.read_text(encoding="utf-8") for p in [*WEB.glob("*.js"), WEB / "index.html"])
    # "#learn/" and "#pair/" are completed at run time.
    links = {x for x in re.findall(r'(?<!fill: )"#([a-z/]+)"', text) if not x.endswith("/") and not re.fullmatch("[a-f]{3}|[a-f]{6}", x)}
    assert links <= known, links - known


def test_post_buttons_match_the_issue_templates():
    source = (WEB / "community.js").read_text(encoding="utf-8")
    block = source[source.index("export const POSTS"):source.index("const PREFIX")]
    for name, title in re.findall(r'(\w+): \["([^"]+)"', block):
        template = (ROOT / ".github/ISSUE_TEMPLATE" / f"{name}.yml").read_text(encoding="utf-8")
        assert f'title: "[{title}] "' in template


@pytest.mark.skipif(not NODE, reason="Node.js is optional for the Python engine")
def test_only_marked_posts_from_this_repository_are_listed(tmp_path):
    here = "https://github.com/BiYihan2005/AlphaLens/issues/"
    items = [
        {"title": "[提问] <img src=x onerror=alert(1)>", "html_url": here + "7", "user": {"login": "a"}, "comments": 2, "updated_at": "2026-12-31T01:02:03Z"},
        {"title": "[提问] 一个 PR", "html_url": here + "8", "pull_request": {}},
        {"title": "没有标记的问题", "html_url": here + "9"},
        {"title": "[推荐资料] 外站", "html_url": "https://example.com/issues/1"},
        {"title": "[分享检验] 作者注销了", "html_url": here + "10", "user": None},
        None,
    ]
    script = """
        import { readFileSync } from 'node:fs';
        import { readPosts } from './community.js';
        const items = JSON.parse(readFileSync(0, 'utf8'));
        process.stdout.write(JSON.stringify([readPosts(items), readPosts({ message: 'rate limited' })]));
    """
    posts, broken = run_module(tmp_path, script, items)
    assert [p["url"][-2:] for p in posts] == ["/7", "10"]
    assert posts[0] == {"kind": "提问", "title": "<img src=x onerror=alert(1)>", "url": here + "7", "author": "a", "replies": 2, "date": "2026-12-31"}
    assert posts[1]["author"] == "匿名" and broken == []
    # Shown through text nodes; nothing in the page may parse a string as markup.
    assert not re.search(r"innerHTML|insertAdjacentHTML|outerHTML", "".join(p.read_text(encoding="utf-8") for p in WEB.glob("*.js")))


@pytest.mark.skipif(not NODE, reason="Node.js is optional for the Python engine")
def test_result_question_repeats_the_recorded_numbers(tmp_path, service, run):
    record = run(service)
    script = """
        import { readFileSync } from 'node:fs';
        import { resultPrompt, errorPrompt } from './ask.js';
        const record = JSON.parse(readFileSync(0, 'utf8'));
        const row = record.results.find((r) => r.in_sample);
        process.stdout.write(JSON.stringify([resultPrompt(record, row, '结论文字'), errorPrompt('出错了'), row]));
    """
    text, error, row = run_module(tmp_path, script, record)
    assert record["question"] in text and row["formula"] in text and "结论文字" in text
    assert "undefined" not in text and "NaN" not in text
    assert ("未进行" in text) == (row["out_sample"] is None)
    assert "出错了" in error and "不要给我买卖建议" in error
