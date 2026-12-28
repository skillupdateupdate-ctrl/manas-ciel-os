import csv
import io
import json
import subprocess
import wave
from datetime import date
from pathlib import Path

import httpx
import pytest
from streamlit.testing.v1 import AppTest

import app
from core.hybrid_rag import CATALOG, HybridRAG
from core.studio import render
from core.workbench import calendar
from core.world import CODES, ranking, rates


def test_migration() -> None:
    db = HybridRAG(seed=False)
    db.ingest(
        "Node 001 · Provider availability",
        b"001 Cloud/AI Engines Provider availability python cli.py doctor Readiness report for a client demo",
        "Cloud/AI Engines",
    )
    db.ingest("Node 001 · user", b"my own private note")
    db.db.close()
    for _ in range(2):
        db = HybridRAG()
        assert db.count() == 126
        assert db.search("private note", 1)[0].source_id.endswith("user")
        db.db.close()
    doc = (Path(app.__file__).parent / "docs/nodes_110_master.md").read_text()
    assert all(f"### {i} · {row['title']}" in doc for i, row in CATALOG.items())


def test_video(tmp_path: Path) -> None:
    clip = render(["తెలుగు", "English"], 2)
    audio = io.BytesIO()
    with wave.open(audio, "wb") as wav:
        wav.setparams((1, 2, 16000, 0, "NONE", "none"))
        wav.writeframes(bytes(64000))
    path = tmp_path / "test.mp4"
    path.write_bytes(render(["Test"], 2, clip, audio.getvalue(), start=1))
    info = json.loads(
        subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_streams", "-of", "json", str(path)]
        )
    )
    video, sound = info["streams"]
    assert (
        video["width"] == 540
        and video["height"] == 960
        and sound["codec_name"] == "aac"
    )
    assert float(video["duration"]) == pytest.approx(2, abs=0.05)
    for bad in ([], ["t"] * 21, ["a" * 91]):
        with pytest.raises(ValueError):
            render(bad, 4)
    with pytest.raises(ValueError):
        render(["t"], 2, b"fake")


def test_income(monkeypatch: pytest.MonkeyPatch) -> None:
    df = ranking()
    assert (
        len(df) == 179
        and df.iloc[0].Country == "Switzerland"
        and df.iloc[-1].Country == "Burundi"
    )
    assert (
        df.loc[df.Country == "India", "× India"].item() == 1 and CODES["India"] == "INR"
    )
    assert set(CODES) == set(df.head(10).Country) | set(df.tail(10).Country) | {"India"}
    rates.clear()
    monkeypatch.setattr(
        httpx,
        "get",
        lambda url, **kwargs: httpx.Response(
            200,
            request=httpx.Request("GET", url),
            json={
                "base_code": "INR",
                "rates": {"INR": 1, "ABC": -1, "USD": 0.01},
                "time_last_update_utc": "Test",
            },
        ),
    )
    assert rates()[1] == {"INR": 1, "USD": 0.01}
    rates.clear()


def test_calendar() -> None:
    rows = list(csv.reader(io.StringIO(calendar("Study", date(2026, 12, 28)))))
    assert len(rows) == 31 and [r[1] for r in rows if r[3] == "Closed-book recall"] == [
        "1",
        "3",
        "7",
        "21",
    ]


def test_live_controls() -> None:
    at = AppTest.from_file(app.__file__, default_timeout=40).run()
    assert not at.error
    at.session_state.workspace = "Knowledge vault"
    at.run()
    at.text_input[0].set_value("018").run()
    next(b for b in at.button if b.label == "Build a guided draft").click().run()
    assert any("FFmpeg" in code.value for code in at.code)
    next(b for b in at.button if b.label == "Open Shorts factory").click().run()
    assert not at.error
    next(b for b in at.button if b.label == "Render MP4").click().run()
    assert at.get("video") and not at.exception
