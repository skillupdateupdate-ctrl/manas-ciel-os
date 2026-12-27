"""End-to-end click paths and invariants specific to the Genesis specialists."""

import itertools
from datetime import date
from pathlib import Path

import pandas as pd
import pytest
from bs4 import BeautifulSoup
from streamlit.testing.v1 import AppTest

from agents import autonomous_biostats_scientist as bio
from agents import ops_and_defensive_swarm as ops
from agents import viral_media_swarm as media


def test_dirty_hospital_data_preserves_ids_and_records_extreme_values() -> None:
    frame = bio.read(
        b"id,age,BP\n001,45 yrs,120/84\nA02,230,130/80\n03,NA,122/82", "study.csv"
    )
    cleaned, log = bio.clean(frame)
    assert cleaned.id.tolist() == ["001", "A02", "03"]
    assert cleaned.BP_dia.tolist() == [84, 80, 82]
    assert cleaned.age.iloc[1] == 230
    assert any("age range" in line for line in log.change)
    with pytest.raises(ValueError, match="colliding"):
        bio.clean(frame.assign(BP_sys=0))


def test_references() -> None:
    assert bio.qtc(400, 1000)["Fridericia QTc (ms)"] == 400
    assert bio.qtc(360, 640)["Bazett QTc (ms)"] == 450
    assert bio.icu_reference(120, 75, 90, 30) == {
        "Pulse pressure (mmHg)": 45,
        "Estimated MAP (mmHg)": 90,
        "PaO₂ / FiO₂ (mmHg)": 300,
    }
    with pytest.raises(ValueError):
        bio.qtc(360, 0)
    with pytest.raises(ValueError):
        bio.icu_reference(70, 100, 100, 0)


@pytest.mark.parametrize("subject", bio.VIGNETTES)
def test_vignettes(subject: str) -> None:
    for n in range(6):
        case = bio.vignette(subject, n)
        assert case["case"] and case["explanation"]
        options = case["options"]
        assert len(set(options)) == 4 and case["answer"] in "ABCD"
        if subject == "ABG":
            assert (
                float(options["ABCD".index(case["answer"])].split()[0])
                == 1.5 * (8 + n) + 8
            )
    assert bio.vignette(subject, 0)["case"] != bio.vignette(subject, 1)["case"]


@pytest.mark.parametrize("language", ["Telugu + English", "English"])
def test_open_call_has_disclosure_and_inclusive_expiry(language: str) -> None:
    script = media.open_call(
        "Revision history",
        language,
        before="two tabs",
        after="one view",
        start=date(2024, 1, 1),
    )
    assert ("సమస్య" in script) == (language != "English")
    assert all(
        part in script
        for part in ["two tabs", "one view", "paid promotion", "180-day", "2024-06-28"]
    )


@pytest.mark.parametrize("fps", [24, 25, 30, 60])
@pytest.mark.parametrize("mode", ["Clinical", "Tech"])
def test_edl_contiguous_and_arrow_frames(mode: str, fps: int) -> None:
    edl = media.breakdown_edl("Review\nchanges", mode, fps)
    assert edl.startswith("TITLE: Review changes\n")
    cuts = [line.split() for line in edl.splitlines() if line[0].isdigit()]
    assert len(cuts) == edl.count("* ARROW") == 6
    assert cuts[0][-2] == "00:00:00:00" and cuts[-1][-1] == "00:00:20:00"
    assert all(a[-1] == b[-2] for a, b in itertools.pairwise(cuts))
    assert all(int(code[-2:]) < fps for row in cuts for code in row[-4:])


def test_measured_editor_guide() -> None:
    assert "No measurements supplied" in media.editor_skill("Channel")
    sample = {
        "frames": 64,
        "seconds": 2.5,
        "first_motion": 0.1,
        "changes": [1, 2.1],
        "audio_dbfs": [],
    }
    guide = media.editor_skill("Review", {"references": [sample]})
    assert "64 frames" in guide and "1.100 s" in guide
    for corrupted in [[-1, 1], [2, 1], [0, 3], ["one", 1], [float("inf")]]:
        with pytest.raises(ValueError):
            media.editor_skill(
                "Review", {"references": [dict(sample, changes=corrupted)]}
            )


def test_compiled_lead_page_uses_escaped_content_and_real_default() -> None:
    page = media.lead_page("Ten browser tools for study and work", "TOOLS")
    assert (Path(__file__).parents[1] / "docs/lead.html").read_text("utf-8") == page
    doc = BeautifulSoup(
        media.lead_page("<script>bad()</script>", "పుస్తకం"), "html.parser"
    )
    assert len(doc.find_all("script")) == 1 and doc.find("a")["href"].endswith(
        "/tools/"
    )
    assert "పుస్తకం" in doc.find("button").text
    for url in [
        "javascript:alert(1)",
        "https://user:pwd@host.test/",
        "https:///missing",
        "//redirect",
    ]:
        with pytest.raises(ValueError):
            media.lead_page("Draft", "SAFE", url)


def test_ugc_rounding_and_reverification() -> None:
    deal = ops.ugc_quote("New short", "800.00", "USD")
    assert (deal["commission_20pct"], deal["client_fee"]) == ("200.00", "1000.00")
    with pytest.raises(ValueError):
        ops.ugc_quote("Campaign", "-2")
    frame = pd.DataFrame(
        {"confidence": [0.74, 0.75, "74.99%", "75%", 1, 0, None, "bad", 70, -1]}
    )
    assert ops.reverify(frame).index.tolist() == [0, 2, 5, 6, 7, 8, 9]
    assert frame.confidence.iloc[2] == "74.99%"
    assert ops.reverify(
        pd.DataFrame({"confidence": ["74%", "75%", "100%"]})
    ).index.tolist() == [0]
    with pytest.raises(ValueError):
        ops.reverify(frame, "missing")


def test_voice_agent_requires_consent() -> None:
    for provider in ("Outpero", "Retell"):
        bundle = ops.voice_blueprint(provider, next(iter(ops.SERVICES)))
        assert bundle["locale"] == "te-IN" and not bundle["recording"]
        assert (
            bundle["flow"][bundle["start"]]["no"] == "end"
            and bundle["mode"] == "inbound_only"
        )


def test_statutory_calendar_and_cvss() -> None:
    d = date(2024, 2, 29)
    cpc = ops.statutory_dates("CPC Order 39", d)
    assert cpc["Rule 3A disposal target"] == "2024-03-30"
    assert "2024-03-01" in cpc["Rule 3(b) compliance affidavit"]
    assert "No fixed" in ops.statutory_dates("BNSS 175(3)", d)["Magistrate application"]
    assert (
        ops.statutory_dates("NI Act 138 / 142", d, d, d)["payment through"]
        == "2024-03-15"
    )
    fields = {
        "AV": "N",
        "AC": "L",
        "PR": "N",
        "UI": "N",
        "S": "U",
        "C": "H",
        "I": "H",
        "A": "H",
    }
    assert ops.audit([], ops.cvss_vector(fields))[0] == 9.8
    with pytest.raises(ValueError):
        ops.cvss_vector(dict(fields, AV="X"))


def _panel(panel: str) -> AppTest:
    app = AppTest.from_string(
        f"from agents.panels import {panel}\n{panel}('')", default_timeout=30
    ).run()
    assert not app.exception and not app.error
    return app


def test_clinical_click_path() -> None:
    app = _panel("render_clinical")
    next(
        field for field in app.checkbox if field.label == "Customize the vignette"
    ).check().run()
    assert not app.exception and len(app.text_input) == 4
    next(
        button for button in app.button if button.label.startswith("Load sample")
    ).click().run()
    next(
        button for button in app.button if button.label == "Analyze and compile"
    ).click().run()
    assert not app.exception and any(
        b.label == "Download results chapter" for b in app.get("download_button")
    )


def test_media_click_path() -> None:
    app = _panel("render_media")
    next(button for button in app.button if button.label == "Build short").click().run()
    assert not app.exception and not app.error
    assert {
        "Save Open Calls script",
        "Download AGENTS.md",
        "Download offline arrow editor · HTML",
        "Download production pack",
        "Download lead page",
    }.issubset({b.label for b in app.get("download_button")})


def test_ops_click_path() -> None:
    app = _panel("render_ops")
    next(button for button in app.button if button.label == "Save deal").click().run()
    assert not app.error and not app.exception and app.success
    assert any(b.label == "Export campaign tracker" for b in app.get("download_button"))


def test_offline_editor_escapes_script_and_keeps_frame_plan() -> None:
    page = media.annotation_page("</script><script>alert(1)</script>", "Tech", 24)
    doc = BeautifulSoup(page, "html.parser")
    assert len(doc.find_all("script")) == 1
    assert "/*PLAN*/null" not in page and "edited.edl" in page
    assert '"end": 480' in page and "connect-src https" not in page


def test_invoice_shortcut_selects_invoice() -> None:
    app = AppTest.from_string(
        "import streamlit as st\nfrom agents.panels import render_ops\nst.session_state.action='Invoice'\nrender_ops('')",
        default_timeout=30,
    ).run()
    assert (
        not app.exception
        and next(x for x in app.radio if x.label == "Document").value == "Invoice"
    )
