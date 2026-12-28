from pathlib import Path

import httpx
from streamlit.testing.v1 import AppTest

from bot.telegram_gateway import digest
from pipelines.run_daily_autopilot import (
    HybridRAG,
    Lakehouse,
    Settings,
    Telegram,
    run_daily,
)
from tests.test_wave2_swarms import mock


async def test_daily(lake: Lakehouse, rag: HybridRAG) -> None:
    path = await run_daily(lake, rag, offline=True)
    assert path.read_text("utf8").count("## Hook") == 2
    path = await run_daily(lake, rag, transport=httpx.MockTransport(mock))
    text = path.read_text("utf8")
    assert "[ON SCREEN:" in text and "Tech news" in text


async def test_bot(lake: Lakehouse, rag: HybridRAG) -> None:
    lake.add("etl_signals", "1", "PubMed", "<bad>", "url", 1)
    assert "&lt;bad&gt;" in digest(lake)
    async with httpx.AsyncClient(
        transport=httpx.MockTransport(
            lambda r: httpx.Response(200, json={"ok": True, "result": True})
        )
    ) as c:
        bot = Telegram(lake, rag, Settings(), c)
        assert not await bot.send_daily_briefing()
        bot.cfg = Settings(TELEGRAM_BOT_TOKEN="test", TELEGRAM_CHAT_ID="1")
        assert await bot.send_daily_briefing()
        assert "recorded" in await bot.command("/sales 50 83", 1)
        assert "acidemia" in await bot.command("/abg 7.25 25 12", 2)
        assert "100" in await bot.command("/hook trial", 3)
        assert "mean" in await bot.command("/ask mean 1 2", 4)


def test_app() -> None:
    import app

    at = AppTest.from_file(str(Path(app.__file__)), default_timeout=20).run()
    at.button(key="open_Command center").click().run()
    assert not at.exception and not at.error
    at.text_area[0].set_value("mean 1 2")
    next(b for b in at.button if b.label == "Show answer").click().run()
    assert any("mean=1.5" in t.value for t in at.text) and not at.error
    for view in ("Voice shortcuts", *app.LABS, *app.STUDY, "Laptop", *app.ADVANCED):
        at.session_state.workspace = view
        at.run()
        assert not at.exception and not at.error
        if view == "Thesis lab":
            next(
                b for b in at.button if b.label.startswith("Load sample")
            ).click().run()
            at.button[-1].click().run()
            assert not at.error and at.get("download_button")
