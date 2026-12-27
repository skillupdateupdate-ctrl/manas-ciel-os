"""Verify public product output and execute the same JavaScript shipped to Pages."""

import json
import shutil
import subprocess
from pathlib import Path
from xml.etree import ElementTree

import pytest
from bs4 import BeautifulSoup

from core.tool_website_factory import (
    BASE,
    DOCS,
    LANGS,
    TOOLS,
    build,
    embedded_ecg,
    render,
)


def run_js(script: str):
    if not shutil.which("node"):
        pytest.skip("Node is required to execute browser formulas")
    result = subprocess.run(
        ["node", "-"],
        check=False,
        input=script,
        capture_output=True,
        text=True,
        timeout=10,
    )
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)


def test_tool_factory_is_reproducible(tmp_path: Path):
    build(tmp_path)
    pages = list((tmp_path / "tools").glob("*.html"))
    assert len(TOOLS) == 10 and len(pages) == 11
    for path in [*pages, tmp_path / "sitemap.xml", tmp_path / "robots.txt"]:
        assert path.read_bytes() == (DOCS / path.relative_to(tmp_path)).read_bytes()
    tree = ElementTree.parse(tmp_path / "sitemap.xml")
    urls = {loc.text for loc in tree.findall(".//{*}loc")}
    assert {BASE + "tools/" + path.name for path in pages} <= urls
    assert (tmp_path / "robots.txt").read_text().endswith(BASE + "sitemap.xml\n")


@pytest.mark.parametrize("slug", ["index", *TOOLS])
def test_tools_are_standalone_and_localized(slug):
    page = render(slug)
    soup = BeautifulSoup(page, "html.parser")
    assert soup.find("link", rel="canonical")["href"] == f"{BASE}tools/{slug}.html"
    assert not soup.select("script[src], link[rel=stylesheet]")
    assert all(language in page for language in LANGS)
    assert "webkitSpeechRecognition" in page and "keypad(" in page
    assert not any(token in page for token in ("@@DATA", "@@TITLE", "@@URL"))
    if slug != "index":
        assert all(len(field["labels"]) == 4 for field in TOOLS[slug][2])


@pytest.mark.parametrize(
    "slug,inputs,expected",
    [
        ("abg", ["7.29", "30", "14", "138", "101"], ["23", "27 – 31", "1"]),
        ("egfr", ["45", "70", "0", "1.2"], ["76.001", "76.968"]),
        ("bmi", ["45", "70", "0", "170"], ["24.221", "1,542.5"]),
        ("payout", ["500", "85", "10", "150"], ["38,100", "4,400"]),
        ("emi", ["12000", "0", "1", "100", "0"], ["1,000", "0", "1,200"]),
        ("gst", ["2500", "1750", "18"], ["2,950", "450", "30"]),
        ("words", ["స్వర పరీక్ష"], ["2"]),
        ("entropy", ["aabb"], ["1", "2"]),
        (
            "json",
            ['{"x":12345678901234567890,"x":[]}'],
            ['{\n  "x": 12345678901234567890,\n  "x": []\n}'],
        ),
    ],
)
def test_formula_examples(slug, inputs, expected):
    script = BeautifulSoup(render(slug), "html.parser").script.string
    result = run_js(
        script.rsplit("render();", 1)[0]
        + f"console.log(JSON.stringify(compute({json.dumps(inputs)}).map(x=>x[1])))"
    )
    assert result[: len(expected)] == expected


def test_seo_escapes_user_text_and_refuses_non_web_urls():
    script = BeautifulSoup(render("seo"), "html.parser").script.string
    output, refused = run_js(
        script.rsplit("render();", 1)[0]
        + """
        const snippet=compute(['</title><a>', '</script>', 'https://example.org/'])[0][1];
        let refused=false;
        try{compute(['Title','Description','file:///local'])}catch(e){refused=true}
        console.log(JSON.stringify([snippet,refused]))
        """
    )
    soup = BeautifulSoup(output, "html.parser")
    assert refused and not soup.find("a")
    assert json.loads(soup.script.string)["description"] == "</script>"


def test_ecg_modes_and_pacing():
    page = (DOCS / "ecg.html").read_text(encoding="utf8")
    soup = BeautifulSoup(page, "html.parser")
    assert (
        "For medical education and simulation only — not for clinical diagnosis."
        in page
    )
    assert {"heart", "model", "strip", "paper"} <= {
        item["id"] for item in soup.find_all("canvas")
    }
    assert all(
        key in page
        for key in (
            "25 mm/s",
            "10 mm/mV",
            "1 mm / 5 mm",
            "A4",
            "window.print()",
            "WebGLRenderer",
            "fallback()",
        )
    )
    embedded = embedded_ecg()
    assert "var THREE=" in embedded and '<script src="' not in embedded
    script = soup.script.string
    result = run_js(
        script[script.index("const atlas=") : script.index("function plot")]
        + script[script.index("const quiz=") : script.index("let index=0,score")]
        + """
        const track=key=>eventWindow(byId[key],15);
        const p=key=>track(key).filter(e=>e.kind==='p');
        const q=key=>track(key).filter(e=>e.kind==='q');
        console.log(JSON.stringify([
          Object.keys(byId).length, new Set(quiz.map(v=>v[0])).size, drills.length,
          p('first').every(e=>e.pr>.2&&!e.blocked),
          new Set(p('mob1').filter(e=>!e.blocked).map(e=>e.pr)).size,
          new Set(p('mob2').map(e=>e.pr)).size,
          p('mob2').some(e=>e.blocked),q('complete').length<p('complete').length,
          p('af').length,q('vf').length,base('vf',.135)!==0,
          atlas.every(r=>track(r.id).every(e=>Number.isFinite(wave(r.id,e,.02)))),
          quiz.every(group=>group.every(key=>byId[key])),
        ]));
        """
    )
    assert result[0] >= 30
    assert result[1:] == [10, 5, True, 3, 1, True, True, 0, 0, True, True, True]
