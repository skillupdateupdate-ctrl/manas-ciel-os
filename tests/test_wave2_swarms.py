import io
from datetime import date

import httpx
import numpy as np
import pandas as pd
import pytest
from docx import Document
from PIL import Image

from agents import autonomous_biostats_scientist as b
from agents import ops_and_defensive_swarm as ops
from agents.viral_media_swarm import HookScorer, ViralMediaSwarm
from pipelines.etl_intelligence import HybridRAG, Intelligence, Lakehouse


def test_clean(rag: HybridRAG, lake: Lakehouse) -> None:
    df, log = b.clean(b.read(b.sample().to_csv(index=False).encode(), "test.csv"))
    assert df.age.iloc[0] == 48 and df.BP_sys.iloc[0] == 142 and len(log) > 0
    df["response"] = np.repeat(
        __import__("scipy").stats.norm.ppf((np.arange(60) + 0.5) / 60), 2
    )
    info, _ = b.analyze(df, "arm", "response")
    assert info["test"] == "Welch t"
    report = Document(io.BytesIO(b.chapter(info, log, rag, lake)))
    assert report.tables[-1].rows[-1].cells[1].text == str(info["p"])
    df.loc[0, "response"] = 10000
    assert b.analyze(df, "arm", "response")[0]["test"] == "Mann-Whitney U"


def test_more_stats() -> None:
    rng = np.random.default_rng(21)
    d = pd.DataFrame(
        {
            "g": np.repeat(list("abc"), 40),
            "a": rng.normal(size=120) + np.repeat([0, 10, 20], 40),
            "b": rng.normal(size=120),
        }
    )
    assert "Tukey HSD" in b.analyze(d, "g", "a")[0]
    assert b.analyze(d, "a", "b")[0]["test"] == "Spearman"
    d.loc[0, "a"] = 10000
    assert b.analyze(d, "g", "a")[0]["test"] == "Kruskal-Wallis"
    assert (
        b.analyze(pd.DataFrame({"a": list("aabb"), "b": list("cdcd")}), "a", "b")[0][
            "test"
        ]
        == "Fisher exact"
    )
    assert b.cochran(0.5, 0.05, 0, 0.8, 0.6)["precision_n"] == 385
    assert b.abg(7.25, 25, 12, 140, 104, 3)["corrected AG"] == 26.5
    assert b.pump(1, 10, 60, 100) == 1


async def test_media(lake: Lakehouse, rag: HybridRAG) -> None:
    s = HookScorer()
    assert s.score("Why check this?") > s.score("Welcome back why check this?")
    for lang in ["English", "Telugu", "Tanglish"]:
        pack = await ViralMediaSwarm(rag, lake).build("medical trial", lang)
        assert all("[ON SCREEN:" in line for line in pack["script"].splitlines())
        assert pack["seconds"] >= pack["speech_seconds"] and "-->" in pack["srt"]


def test_deadline() -> None:
    assert (
        ops.timeline(date(2024, 1, 1), date(2024, 1, 2), date(2024, 1, 15))[
            "ordinary filing by"
        ]
        == "2024-02-29"
    )


def test_security() -> None:
    findings = ops.manifest(
        b'<manifest xmlns:a="http://schemas.android.com/apk/res/android"><application a:debuggable="true"/></manifest>'
    )
    assert len(findings) == 1
    assert ops.audit(findings, "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H")[0] == 9.8
    assert ops.secrets("token = abc123abcdefghijkl")[0].endswith("[REDACTED]")
    buf = io.BytesIO()
    Image.new("RGB", (2, 2)).save(buf, "JPEG", exif=b"Exif\x00\x00")
    assert not Image.open(io.BytesIO(ops.strip_exif(buf.getvalue()))).getexif()


def mock(r: httpx.Request) -> httpx.Response:
    path = r.url.path
    if "esearch" in path:
        return httpx.Response(200, json={"esearchresult": {"idlist": ["123"]}})
    if "esummary" in path:
        return httpx.Response(
            200, json={"result": {"123": {"title": "Clinical trial evidence"}}}
        )
    if "efetch" in path:
        return httpx.Response(
            200,
            text="<root><PubmedArticle><PMID>123</PMID><AbstractText>placebo comparison</AbstractText></PubmedArticle></root>",
        )
    if "cisa" in r.url.host:
        return httpx.Response(
            200,
            json={
                "vulnerabilities": [
                    dict(
                        dateAdded="2026",
                        cveID="CVE-test",
                        vulnerabilityName="Update available",
                        requiredAction="Patch",
                    )
                ]
            },
        )
    return httpx.Response(
        200,
        text="<rss><item><title>Tech news</title><link>https://example.org/news</link></item></rss>",
    )


async def test_etl(rag: HybridRAG, lake: Lakehouse) -> None:
    async with httpx.AsyncClient(transport=httpx.MockTransport(mock)) as c:
        status = await Intelligence(rag, lake, c).run()
        assert set(status.values()) == {"ok"}
        assert lake.query("select count(*) from etl_signals") == [(3,)]
        assert "placebo" in rag.search("placebo")[0].excerpt


def test_excel_pearson_chi() -> None:
    f = io.BytesIO()
    norm = b.stats.norm.ppf((np.arange(80) + 0.5) / 80)
    df = pd.DataFrame(
        {
            "a": norm,
            "b": norm + np.sin(np.arange(80)) * 0.1,
            "g": list("AB" * 40),
            "h": list("YYNN" * 20),
        }
    )
    df.to_excel(f, index=False)
    new, _ = b.clean(b.read(f.getvalue(), "a.xlsx"))
    assert b.analyze(new, "a", "b")[0]["test"] == "Pearson"
    assert b.analyze(new, "g", "h")[0]["test"] == "Chi-square"
    with pytest.raises(ValueError):
        b.clean(pd.DataFrame({"mass": ["5 kg", "4 g"]}))
    with pytest.raises(ValueError):
        b.pump(0, 1, 1, 1)
    with pytest.raises(ValueError):
        ops.timeline(date(2025, 1, 1), date(2025, 3, 1), date(2025, 3, 2))


async def test_feed_failure(lake: Lakehouse, rag: HybridRAG) -> None:
    initial = rag.count()
    async with httpx.AsyncClient(
        transport=httpx.MockTransport(lambda req: httpx.Response(503))
    ) as client:
        assert set((await Intelligence(rag, lake, client).run()).values()) == {
            "HTTPStatusError"
        }
        assert rag.count() == initial
