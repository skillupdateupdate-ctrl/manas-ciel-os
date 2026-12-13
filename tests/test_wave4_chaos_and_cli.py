import os
import subprocess
import sys
import time
from pathlib import Path

import httpx
import pytest

from agents import autonomous_biostats_scientist as bio
from core.config import LIMIT, bounded
from core.llm_router import Lakehouse, LLMRouter, Settings


@pytest.mark.parametrize("data", [b"", b"a,b\n", b"\xff\xfe"])
def test_bad_input(data: bytes) -> None:
    with pytest.raises(ValueError):
        bio.read(data, "a.csv")


def test_limit() -> None:
    with pytest.raises(ValueError):
        bounded(b"a" * (LIMIT + 1))


def test_speed() -> None:
    t = time.monotonic()
    d, a = bio.clean(bio.sample(1000))
    assert len(d) == 1000 and len(a) > 1000 and time.monotonic() - t < 10


async def test_timeout(lake: Lakehouse) -> None:
    def timeout(r: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("test")

    router = LLMRouter(lake, Settings(GROQ_API_KEY="key"), httpx.MockTransport(timeout))
    assert (await router.generate("offline")).summary == "offline"
    assert lake.query("select count(*) from telemetry where status='network'") == [(3,)]
    assert not Settings.load().GEMINI_API_KEY


def test_cli() -> None:
    script = Path(__file__).resolve().parents[1] / "cli.py"

    def run(*args: str) -> str:
        return subprocess.run(
            [sys.executable, str(script), *args],
            check=True,
            capture_output=True,
            text=True,
            timeout=60,
            env={**os.environ, "OPENBLAS_NUM_THREADS": "1"},
        ).stdout

    assert '"offline": true' in run("doctor")
    Path("notes.txt").write_text("sample data")
    assert "notes.txt 1" in run("ingest", ".")
    assert "notes.txt" in run("ask", "sample")
    assert int(run("hook", "Why 3?")) > 80
    bio.sample().to_csv("dirty.csv", index=False)
    assert "report.docx" in run("biostats", "dirty.csv", "--out", "report.docx")
    assert Path("report.docx").stat().st_size > 5000
    assert "briefing.md" in run("autopilot", "--offline")


def test_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    p = Path("secrets.toml")
    p.write_text('GROQ_API_KEY="from-file"\nTELEGRAM_CHAT_ID=1234')
    assert Settings.load(p).GROQ_API_KEY == "from-file"
    monkeypatch.setenv("GROQ_API_KEY", "env-value")
    cfg = Settings.load(p)
    assert (
        cfg.GROQ_API_KEY == "env-value"
        and cfg.TELEGRAM_CHAT_ID == "1234"
        and "env-value" not in repr(cfg)
    )


def test_bad_table(lake: Lakehouse) -> None:
    with pytest.raises(ValueError):
        lake.parquet("business_ledger; DROP TABLE agent_runs", "x.parquet")
    assert lake.query("select count(*) from agent_runs") == [(0,)]
