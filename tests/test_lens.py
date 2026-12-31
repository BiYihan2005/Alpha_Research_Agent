"""Exercise the chart selection without sending any request to a data provider."""

import json
import shutil
import subprocess

import pytest
from conftest import ROOT


@pytest.mark.skipif(not shutil.which("node"), reason="Node.js is optional")
def test_lens_keeps_clicked_interval_on_way_to_question(tmp_path):
    (tmp_path / "package.json").write_text('{"type":"module"}', encoding="utf-8")
    for name in ("dom.js", "lens.js"):
        shutil.copyfile(ROOT / "web" / name, tmp_path / name)
    script = """
      import {marketLens} from "./lens.js";
      class Element {
        constructor(tag) { this.tag=tag; this.children=[]; }
        append(...items) { this.children.push(...items); }
        replaceChildren(...items) { this.children=items; }
        setAttribute(name,value) { this[name]=value; }
        addEventListener(name,func) { this[name]=func; }
        getBoundingClientRect() { return {left:0,width:532}; }
        find(test) {
          if(test(this)) return this;
          for(const child of this.children) {
            const match=child?.find?.(test);
            if(match) return match;
          }
        }
      }
      globalThis.document={createElement:t=>new Element(t),createElementNS:(_,t)=>new Element(t)};
      const bars=Array.from({length:90},(_,i)=>["day"+i,11,14,10,12]);
      const selected=[];
      const chart=marketLens([{asset:"example",name:"Example",bars}],(...args)=>selected.push(args));
      const slider=chart.find(n=>n.role==="slider");
      const ask=chart.find(n=>n.tag==="button" && n.children.join("").includes("提问"));
      const point=i=>({clientX:17+i*492/89,buttons:0,button:0});
      slider.pointerdown(point(12));
      slider.pointermove(point(78));
      ask.click();
      slider.keydown({key:"ArrowRight",preventDefault(){}});
      ask.click();
      slider.pointerdown(point(88));
      ask.click();
      slider.keydown({key:"Escape",preventDefault(){}});
      slider.pointermove(point(2));
      ask.click();
      process.stdout.write(JSON.stringify(selected));
    """
    result = subprocess.run(
        ["node", "--input-type=module", "-e", script], cwd=tmp_path, encoding="utf-8",
        capture_output=True, timeout=20,
    )
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout) == [
        ["example", "day7", "day17"],
        ["example", "day8", "day18"],
        ["example", "day79", "day89"],
        ["example", "day0", "day10"],
    ]
