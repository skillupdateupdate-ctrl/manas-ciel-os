import io

import pytest
from docx import Document
from streamlit.testing.v1 import AppTest

import app
from core.agent_orchestrator import ManasOrchestrator
from core.guided import PRESETS
from core.hybrid_rag import HybridRAG
from core.lakehouse import Lakehouse
from core.reading import clean_output, read_hooks, word

GOAL = "In this data important events and results analysis , write a full article using the saved hooks explaining the link between ace inhibitors and dry cough"


def test_reading_screen() -> None:
    at = AppTest.from_file(app.__file__, default_timeout=30).run()
    at.button(key="open_Command center").click().run()
    at.selectbox[0].select(PRESETS[1]).run()

    def press(label: str) -> None:
        next(b for b in at.button if b.label == label).click().run()
        assert not at.exception and not at.error

    press("Generate hooks")
    press("Write article from these hooks")
    assert any("substance P" in t.value for t in at.text)
    at.text_area[0].set_value(GOAL)
    press("Show answer")
    at.run()
    tool, content = at.session_state["reading_result"]
    assert tool == "article" and "bradykinin" in content and "16428706" in content
    assert all(h in content for h in at.session_state["saved_hooks"])
    assert not at.status and "Hook score" not in content
    assert not any("Download run" in b.label for b in at.get("download_button"))
    assert at.session_state.demo.lake.query("select count(*) from agent_runs") == [(0,)]
    press("Clear result")
    assert "reading_result" not in at.session_state


async def test_no_run_log(rag: HybridRAG, lake: Lakehouse) -> None:
    o = ManasOrchestrator(rag, lake)
    for goal in ["mean 1 2 3", "csv x,y\n1,2", "What is an ACE inhibitor?", GOAL]:
        state = await o.run(goal, record=False)
        assert not clean_output(state.output).startswith("{")
    assert not lake.query("select * from agent_runs")
    assert not lake.query("select * from telemetry")
    assert (await o.run("score this hook")).tool == "hook"
    assert (await o.run("generate hooks about renal physiology")).tool == "hooks"
    assert len(lake.query("select * from agent_runs")) == 2


def test_exports() -> None:
    hooks = read_hooks("తెలుగు\nEnglish".encode())
    raw = '{"output":"{\\"summary\\":\\"Hello\\",\\"actions\\":[\\"Read\\"]}","trace":["private"]}'
    assert clean_output(raw) == "Hello\n\nNext steps\n\n1. Read"
    assert Document(io.BytesIO(word("\n\n".join(hooks)))).paragraphs[0].text == hooks[0]
    for bad in (b"", b"\xff", b"x" * 16001):
        with pytest.raises(ValueError):
            read_hooks(bad)
