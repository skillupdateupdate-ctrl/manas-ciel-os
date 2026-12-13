import io
import zipfile

import pandas as pd
from docx import Document
from PIL import Image
from scipy import stats

from agents import autonomous_biostats_scientist as bio
from agents.viral_media_swarm import PROFILES, ViralMediaSwarm
from core.hybrid_rag import DECK, HybridRAG
from core.lakehouse import Lakehouse


def test_deck() -> None:
    db = HybridRAG()
    assert db.count() == 125 and len(DECK) == 15
    assert len({c.question for c in DECK}) == 15
    assert all(
        sum(c.subject == subject for c in DECK) == 5
        for subject in ("Pharmacology", "Pathology", "Microbiology")
    )
    for card in DECK:
        hit = db.search(card.question, 1)[0]
        assert card.answer in hit.excerpt and card.source in hit.excerpt
    db.db.close()
    db = HybridRAG()
    assert db.count() == 125
    db.db.close()


def test_thesis(lake: Lakehouse, rag: HybridRAG) -> None:
    df, events = bio.clean(bio.sample())
    info, _ = bio.analyze(df, "arm", "response")
    report = bio.chapter(info, events, rag, lake)
    doc = Document(io.BytesIO(report))
    text = " ".join(p.text for p in doc.paragraphs)
    assert "Table 1. Baseline" in text and "Of 120 records" in text
    cells = [c.text for row in doc.tables[0].rows for c in row.cells]
    assert "age" in cells and "119 / 1" in cells and "response" not in cells
    for entry in info["Shapiro–Wilk"]:
        result = stats.shapiro(df.loc[df.arm == entry["sample"], "response"])
        assert entry["W"] == result.statistic and entry["p"] == result.pvalue
        assert (
            str(entry["W"]) in doc.tables[1]._tbl.xml
            and str(entry["p"]) in doc.tables[1]._tbl.xml
        )
    with zipfile.ZipFile(io.BytesIO(report)) as z:
        pics = [name for name in z.namelist() if name.startswith("word/media/")]
        assert len(pics) == 2
        for name in pics:
            with Image.open(io.BytesIO(z.read(name))) as pic:
                assert (
                    pic.width >= 2100
                    and pic.info["dpi"][0] >= 300
                    and pic.format == "PNG"
                )


def test_other_charts(lake: Lakehouse, rag: HybridRAG) -> None:
    df = pd.DataFrame(
        {
            "a": list("aabbaabb"),
            "b": list("abbbbaaa"),
            "x": range(8),
            "y": [1, 2, 3, 5, 4, 7, 6, 9],
        }
    )
    for pair in [("a", "b"), ("x", "y")]:
        info, _ = bio.analyze(df, *pair)
        doc = Document(io.BytesIO(bio.chapter(info, pd.DataFrame(), rag, lake)))
        assert len(doc.inline_shapes) == 1


async def test_bilingual(rag: HybridRAG, lake: Lakehouse) -> None:
    factory = ViralMediaSwarm(rag, lake)
    scripts = []
    for profile in PROFILES:
        pack = await factory.build(
            "ACE inhibitors dry cough", lang="te_en", profile=profile
        )
        assert "bradykinin" in pack["script"] and any(
            "ఀ" <= c <= "౿" for c in pack["srt"]
        )
        assert all(
            "9:16" in line and "Camera" in line and "light" in line
            for line in pack["prompts"].splitlines()
        )
        assert all("[ON SCREEN:" in line for line in pack["script"].splitlines())
        scripts.append(pack["script"])
    assert scripts[0] != scripts[1]
