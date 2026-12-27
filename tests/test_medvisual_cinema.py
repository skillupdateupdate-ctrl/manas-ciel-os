import io
import json
import re
from zipfile import ZipFile

import pytest

from agents import medvisual_cinema_studio as cinema


@pytest.mark.parametrize("mode", cinema.MODES)
@pytest.mark.parametrize("track", cinema.TRACKS)
def test_export(mode, track):
    story = cinema.build_story(mode, track)
    assert cinema.audit_story(story).allowed
    assert all(
        b.start == i * 12 and b.end == b.start + 12 for i, b in enumerate(story.beats)
    )
    with ZipFile(io.BytesIO(cinema.export_pack(story))) as archive:
        assert archive.testzip() is None
        files = {name: archive.read(name).decode() for name in archive.namelist()}
    for k in ["youtube", "instagram", "facebook", "x-thread", "script", "english-dub"]:
        assert cinema.NOTICE in files[k + ".txt"]
    assert all(len(post) <= 280 for post in files["x-thread.txt"].split("\n\n"))
    assert files["flow-9x16.txt"].count("9:16") == len(story.beats)
    assert files["captions.srt"].count(" --> ") == len(story.beats) * 2
    assert "Wikimedia" in files["source-checklist.txt"]
    assert json.loads(files["review.json"])["disclosure"] == "No"
    assert "@@STORY@@" not in files["preview.html"]
    if mode == "mystery":
        assert len(story.beats) == 10 and story.beats[-1].end == 120
        assert len({b.diagram for b in story.beats}) == 10
        assert all(
            b.hook.startswith(("Why does", "What is")) and len(b.english.split()) <= 30
            for b in story.beats
        )
    if mode == "debate":
        assert "ల" in story.script and not re.search("[ఀ-౿]", files["english-dub.txt"])
    if mode == "mcq":
        assert "Comment NOTES" in story.script and "PubMed" in files["youtube.txt"]


@pytest.mark.parametrize(
    "unsafe",
    [
        "Patient name: Test user",
        "Patient Ravi Kumar",
        "MRN 123",
        "actual incision",
        "a miracle cure for all conditions",
        "100% guaranteed cure",
        "Scraped social media clips",
        "unlicensed TikTok compilation",
        "show realistic blood",
        "stop your medication",
        "చిటికెలో నయం",
        "चमत्कारी इलाज",
        "unblurred face",
        "test@example.org",
    ],
)
def test_block_unsafe_material(unsafe):
    story = cinema.build_story("mystery", "NEET PG", production_note=unsafe)
    assert cinema.audit_story(story).blocks
    with pytest.raises(ValueError):
        cinema.export_pack(story)


def test_metadata_advisor_and_citation():
    story = cinema.build_story("mcq", "NEET PG", "NCERT", "Example edition p. 10")
    assert cinema.audit_story(story, own_voice=True).disclosure == "No"
    assert cinema.audit_story(story, ai_music=True).disclosure == "Yes"
    assert cinema.audit_story(story, realistic=True).disclosure == "Yes"
    assert len(cinema.audit_story(story).review) == 3
    assert not cinema.audit_story(
        story, rights=True, distinct_packaging=True, original_commentary=True
    ).review
    assert "Example edition p. 10" in cinema.platform_copy(story)["youtube.txt"]
    assert cinema.audit("Photorealistic animation").disclosure == "Yes"
    assert cinema.audit("Stylized diagrams with my voice").disclosure == "No"


def test_medical_player_no_script_injection():
    story = cinema.build_story(
        "mcq", "NEET UG", commentary="</script><script>bad()</script>"
    )
    assert "<script>bad()" not in cinema.player(story)
    assert len(cinema.player(story).split("<script>")) == 2


def test_motion_scenes_in_chromium(headless_page):
    page = headless_page
    errors = []
    page.on("pageerror", lambda event: errors.append(str(event)))
    for mode in cinema.MODES:
        page.goto("about:blank")
        story = cinema.build_story(mode, "NEET PG")
        page.set_content(cinema.player(story))
        for index, beat in enumerate(story.beats):
            page.locator("#list button").nth(index).click()
            assert page.locator("#hook").text_content() == beat.hook
            page.locator("#reveal").click()
            assert page.locator("#explain").text_content() == beat.reveal
        assert not errors, errors
