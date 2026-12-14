from pathlib import Path
import pytest
from creator_studio import hub
from creator_studio.inspect_media import guide, measure
from streamlit.testing.v1 import AppTest
import shutil


def test_guide():
    text = guide(
        [
            dict(frames=8, first_motion=0.2, changes=[1, 3.5], audio_dbfs=[])
            for _ in range(5)
        ]
    )
    assert "2.500 s" in text and "Proceed" in text and "R5" in text


@pytest.mark.parametrize("lang", ["English", "Telugu + English"])
def test_pitch(lang):
    r = hub.generate_open_call_script("A", "B", "C", "D", lang)
    assert len(r["beats"]) == 4 and "D" in r["beats"][2]["spoken"]


def test_safety():
    r = hub.build_visual_breakdown_edl("<script>", "<b>", "ok")
    assert "<script>" not in r["interactive_html_page"] and len(r["timeline"]) == 4
    with pytest.raises(ValueError):
        hub.calculate_revenue_allocation(1, 2, 3, 4, 5, 105)


def test_revenue():
    for pct in (0, 50, 100):
        r = hub.calculate_revenue_allocation(123.51, 2, 0, 0, 0, pct)
        assert round(sum(r["allocation"].values()), 2) == 125.51


def test_studio():
    a = AppTest.from_file(
        str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=40
    ).run()
    a.sidebar.radio[0].set_value("Creator Studio").run()
    assert not a.exception and not a.error and a.header[0].value == "Creator Studio"


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="local video tool missing")
def test_reader(tmp_path):
    p = tmp_path / "test.y4m"
    p.write_bytes(
        b"YUV4MPEG2 W48 H32 F10:1 Ip A1:1 C420jpeg\n"
        + b"".join(
            b"FRAME\n" + bytes([i]) * 1536 + bytes([128]) * 768
            for i in (20, 20, 230, 230)
        )
    )
    r = measure(p)
    assert r["frames"] == 4 and r["changes"] == [0.2] and not r["audio_dbfs"]
