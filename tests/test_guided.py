import io
import zipfile
from pathlib import Path

import httpx
from streamlit.testing.v1 import AppTest

from agents.viral_media_swarm import ViralMediaSwarm, bilingual_hooks
from core.agent_orchestrator import ManasOrchestrator
from core.guided import PRESETS, documents, sample_questions
from core.hybrid_rag import CATALOG, HybridRAG
from core.lakehouse import Lakehouse
from pipelines.boot import Snapshot, fetch, install
from tests.test_wave2_swarms import mock


def test_directory(rag: HybridRAG) -> None:
    assert list(CATALOG) == [f"{n:03d}" for n in range(1, 111)]
    assert len({e["category"] for e in CATALOG.values()}) == 10
    assert rag.count() == 125
    assert all(all(row.values()) and row["id"] == key for key, row in CATALOG.items())
    assert rag.search("Provider availability", 1)[0].source_id.startswith("Node 021")


async def test_snapshot(lake: Lakehouse) -> None:
    cache = Snapshot()
    rows = await fetch(httpx.MockTransport(mock))
    assert len(rows) == 3
    assert cache.merge(rows)[1] == []
    failed = await fetch(httpx.MockTransport(lambda r: httpx.Response(503)))
    prior, kinds = cache.merge(failed)
    assert len(prior) == 3 and set(kinds) == {"RSS", "KEV", "PubMed"}
    install(lake, prior)
    install(lake, prior)
    assert lake.query("select count(*) from etl_signals") == [(3,)]


async def test_headline(rag: HybridRAG, lake: Lakehouse) -> None:
    title = "ChatGPT spots man is having stroke in chat about tech support"
    rag.ingest(
        "news.txt",
        (title + "\nA report described jumbled words in his messages.").encode(),
        "RSS",
    )
    hooks = bilingual_hooks(title)
    assert len(set(hooks)) == 5 and all(
        any("ఀ" <= c <= "౿" for c in line) for line in hooks
    )
    result = await ViralMediaSwarm(rag, lake).build(
        title, lang="te_en", profile="clinical_thriller"
    )
    assert "having." not in result["script"] and "messages" in result["script"]
    cues = [line.split("]")[0].split("[")[1] for line in result["script"].splitlines()]
    assert all(a != b for a, b in zip(cues, cues[1:]))


def test_docs(rag: HybridRAG, lake: Lakehouse) -> None:
    blob = documents(ManasOrchestrator(rag, lake), "Client", "Team", "123")
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        assert len(z.namelist()) == 6 and b"5,000.00" in z.read("Invoice.md")
    assert sample_questions().count("Reading:") == 5


def test_real_presets() -> None:
    import app

    at = AppTest.from_file(app.__file__, default_timeout=30).run()
    at.button(key="open_Command center").click().run()
    assert at.selectbox[0].options == PRESETS
    next(b for b in at.button if b.label == "Audit dataset").click().run()
    assert len(at.get("download_button")) >= 3 and not at.error
    for option in PRESETS[1:]:
        at.selectbox[0].select(option).run()
        assert not at.error and not at.exception
        if option == PRESETS[1]:
            next(b for b in at.button if b.label == "Generate hooks").click().run()
            assert (
                sum(
                    t.value.startswith(tuple(f"{i}. " for i in range(1, 6)))
                    for t in at.text
                )
                >= 5
            )
        if option == PRESETS[2]:
            assert len(at.get("download_button")) >= 2
    at.session_state.workspace = "Knowledge vault"
    at.run()
    assert not at.error
    at.selectbox[0].select("Cloud infrastructure").run()
    assert not at.exception and len(at.dataframe[0].value) == 10


def test_personal_locked() -> None:
    at = AppTest.from_file(str(Path(__file__).parents[1] / "personal_app.py")).run()
    assert at.info and not at.metric
