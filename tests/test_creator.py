import io
import zipfile
from pathlib import Path

import pytest
from PIL import Image
from streamlit.testing.v1 import AppTest

import app
from core import creator as c


def test_sample_exports() -> None:
    drafts = c.drafts(c.SAMPLE, c.BEATS, "Save for revision")
    assert "16428706" in drafts["Blog"] and "16428706" in drafts["YouTube description"]
    assert "https://" not in drafts["YouTube script"]
    assert "00:00:36,000" in drafts["Captions"]
    assert "దగ్గు" in drafts["Instagram"]
    with zipfile.ZipFile(io.BytesIO(c.archive(drafts, []))) as files:
        assert files.testzip() is None
        assert {
            "blog.docx",
            "youtube-script.txt",
            "captions.srt",
            "instagram.txt",
            "linkedin.txt",
            "telegram.txt",
        } <= set(files.namelist())
        assert "దగ్గు" in files.read("captions.srt").decode()


def test_custom_copy() -> None:
    article = "Design notes\r\nHere is my sketch. Here is my revision.\r\nSources\r\nOriginal draft"
    beats = c.suggest(article)
    assert beats == "Here is my sketch.\nHere is my revision."
    copy = c.drafts(article, beats, "")
    assert "Original draft" in copy["Instagram"]
    assert "Original draft" not in copy["YouTube script"]
    assert all("bradykinin" not in v for v in copy.values())
    with pytest.raises(ValueError):
        c.suggest("Just a title")
    for invalid in ("", "One", "one\n" * 11, "one\n<script>", "two\n" + "x" * 91):
        with pytest.raises(ValueError):
            c.lines_for(invalid)


def test_carousel() -> None:
    slide = c.slide(c.BEATS.splitlines()[0], 1, 9)
    with Image.open(io.BytesIO(slide)) as image:
        assert image.size == (1080, 1350)
        assert image.getbbox()
    with pytest.raises(ValueError):
        c.slide("X" * 90, 1, 3)


def test_creator_interface(monkeypatch: pytest.MonkeyPatch) -> None:
    from core import motion, studio

    monkeypatch.setattr(motion, "export", lambda: b"demo-video")

    monkeypatch.setattr(studio, "render", lambda *args: b"demo-video")
    ui = AppTest.from_file(str(Path(app.__file__)), default_timeout=30).run()
    ui.sidebar.radio[0].set_value("Creator studio").run()
    assert not ui.error and not ui.exception
    next(b for b in ui.button if b.label == "Build video and carousel").click().run()
    assert ui.get("video") and not ui.error and not ui.exception
    ui.selectbox[1].set_value("Blog").run()
    assert any("16428706" in t.value for t in ui.text)
    ui.text_area[1].set_value("First line\nSecond line").run()
    assert not ui.get("video") and not ui.error
