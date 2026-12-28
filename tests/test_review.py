import io
from pathlib import Path

import pytest
from openpyxl import load_workbook
from streamlit.testing.v1 import AppTest

import app
from core.agent_orchestrator import ManasOrchestrator
from core.articles import Article, write_article
from core.hybrid_rag import Citation, HybridRAG
from core.lakehouse import Lakehouse
from core.llm_router import LLMRouter
from core.sheet_review import SAMPLE, review, sample_page


def test_review_workbook() -> None:
    result = review(SAMPLE)
    assert (result.duplicates, result.missing, result.trimmed) == (1, 2, 2)
    assert len(result.cleaned) == len(result.original) == 8
    assert "Matches row 2" in result.notes[4]
    book = load_workbook(io.BytesIO(result.workbook()))
    assert book["Original"]["B2"].value == " Excel basics "
    assert book["Cleaned"]["B2"].value == "Excel basics"
    assert book["Cleaned"]["A2"].value == "001"
    assert book["Cleaned"].max_row == 9
    assert sample_page() == (Path(app.__file__).parent / "docs/sample.html").read_text(
        "utf8"
    )


def test_literal_data() -> None:
    result = review("ID,Name\n001,=42+2\n002,తెలుగు".encode())
    sheet = load_workbook(io.BytesIO(result.workbook()))["Cleaned"]
    assert sheet["B2"].data_type == "s" and sheet["B2"].value == "=42+2"
    assert sheet["B3"].value == "తెలుగు"


@pytest.mark.parametrize(
    "bad", [b"ID,ID\n1,1", b"x,y\n1", b"", b"x,y\n0,\0", b"x,y\n\xff,z", b"x,y\n1,2,3"]
)
def test_bad_sheet(bad: bytes) -> None:
    with pytest.raises(ValueError):
        review(bad)


def test_screen() -> None:
    at = AppTest.from_file(app.__file__, default_timeout=30).run()
    at.button(key="open_Command center").click().run()
    assert any("8 rows kept" in w.value for w in at.markdown)
    next(b for b in at.button if b.label == "Prepare review workbook").click().run()
    assert not at.exception and not at.error
    assert any(b.label == "Download Excel review" for b in at.get("download_button"))


async def test_new_topics(rag: HybridRAG, lake: Lakehouse) -> None:
    o = ManasOrchestrator(rag, lake)
    assert (
        await o.run("Write five hooks for an article about photosynthesis")
    ).tool == "hooks"
    assert (await o.run("Write an article about photosynthesis")).output.startswith(
        "I need a source"
    )
    rag.ingest("plants.txt", b"Photosynthesis uses light energy.")
    answer = await o.run("Write an article about photosynthesis")
    assert answer.output.startswith("Reading notes") and "plants.txt" in answer.output
    assert (
        await o.run("Write an article about ACE inhibitors and cough")
    ).output.startswith("Built-in bilingual example")


async def test_model_precedence(
    lake: Lakehouse, monkeypatch: pytest.MonkeyPatch
) -> None:
    router = LLMRouter(lake)
    monkeypatch.setattr(router, "providers", lambda: ["mock"])

    async def draft(prompt: str, model: type[Article], fallback: Article) -> Article:
        assert "ACE inhibitors" in prompt
        return Article(
            title="Provider draft", paragraphs=["First paragraph", "Second paragraph"]
        )

    monkeypatch.setattr(router, "generate_structured", draft)
    answer = await write_article(
        "Write an article about ACE inhibitors and cough",
        [],
        [Citation("notes", 0, 0.5, "ACE inhibitors")],
        router,
    )
    assert answer.startswith("Provider draft")
