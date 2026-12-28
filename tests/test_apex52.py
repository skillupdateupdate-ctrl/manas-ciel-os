import csv
import io
from datetime import date
from zipfile import ZipFile

import pytest
from streamlit.testing.v1 import AppTest

from agents import medvisual_cinema_studio as cinema
from agents import ops_and_defensive_swarm as sales
from core import spatial_org_engine as org, specialists
from core.agent_orchestrator import ManasOrchestrator
from core.execution import ROLES, Run, all_pass
from core.lakehouse import Lakehouse
from core.voice_command_brain import Command, route_command, ROOT
from pipelines.build_specialists import build


def test_record_real_handoffs_and_reopen(tmp_path):
    path = str(tmp_path / "v5.duckdb")
    db = Lakehouse(path)
    org.review_tool(db, "abg")
    before = db.replay()
    assert [e["role"] for e in before] == list(ROLES)
    assert [e["from_role"] for e in before] == ["Start", *ROLES[:-1]]
    assert [e["progress"] for e in before] == [17, 33, 50, 67, 83, 100]
    assert all(e["ms"] >= 0 and e["passed"] for e in before)
    db.close()
    db = Lakehouse(path)
    assert db.replay() == before
    assert db.leaderboard()[0]["runs"] == 1
    db.close()


async def test_private_runs_and_retries(rag, lake, monkeypatch):
    engine = ManasOrchestrator(rag, lake)
    await engine.run("mean 2 4", record=False)
    assert not lake.traces()
    await engine.run("mean 2 4")
    assert len(lake.replay()) == 6 and not lake.leaderboard()
    attempts = []

    async def generate(*args):
        attempts.append(1)
        return (
            "?"
            if len(attempts) < 3
            else "Three hooks for private-business-word. What changes if the user checks the result?\nCheck sources."
        )

    monkeypatch.setattr(org, "draft", generate)
    await org.execute(engine, Command("Give me hooks", "private-business-word"))
    log = lake.replay()
    assert sum(e["role"] == "Builder/Coder" for e in log) == 3
    assert log[4]["passed"] is False and log[5]["from_role"] == "Verifier/Tester"
    assert "private-business-word" not in str(log)
    assert lake.leaderboard()[0]["pass_rate"] == 100


@pytest.mark.parametrize("i", range(6))
def test_any_veto_holds(i):
    events = [(r, "", k != i) for k, r in enumerate(ROLES)]
    assert not all_pass(events)
    assert not all_pass(events[:i])
    assert not all_pass([(r, "", True) for r in ROLES] + [(ROLES[2], "new", True)])


def test_interrupted_run_logs_only_stage(lake):
    with pytest.raises(ValueError):
        with Run(lake, "Content", "Writer") as r:
            with r.step(1, "Plan"):
                raise ValueError("private issue")
    assert lake.traces()[0][3] is False
    assert len(lake.replay()) == 1 and "private issue" not in str(lake.replay())


def test_attribution_is_weighted_and_idempotent(lake):
    for name, ms, passed in (("a", 1, True), ("b", 3, False)):
        lake.save_run(
            name,
            "Content",
            "Reel",
            [(r, "check", passed, ms, 100) for r in (ROLES if passed else ROLES[:2])],
            passed,
        )
    for _ in range(2):
        lake.outcome("a", 3, 1, 400, 1000, 250)
    row = lake.leaderboard()[0]
    assert (row["runs"], row["pass_rate"], row["avg_step_ms"]) == (2, 50, 1.5)
    assert (row["replies"], row["conversions"], row["estimated_inr"]) == (3, 1, 400)
    assert row["roi_pct"] == 300 and row["net_inr"] == 750
    with pytest.raises(ValueError):
        lake.outcome("b", received=1)
    with pytest.raises(ValueError):
        lake.outcome("a", cost=-1)
    lake.pause("Content", "Reel")
    with pytest.raises(ValueError, match="paused"):
        with Run(lake, "Content", "Reel"):
            pytest.fail("Must not run")
    assert lake.leaderboard()[0]["paused"]
    lake.pause("Content", "Reel", False)
    assert not lake.paused("Content", "Reel")


def case(desk, channel="Email", alias="Group", allowed=True):
    return desk.prepare(
        sales.Lead(
            alias, "EdTech SME", "NEET PG revision questions", permission=allowed
        ),
        "A 90 minute class",
        "View sample NEET PG revision questions",
        channel,
        date(2026, 1, 1),
    )


@pytest.mark.parametrize("channel", sales.CHANNELS)
def test_human_approval_required_per_snapshot(lake, channel):
    desk = sales.SalesDesk(lake)
    assert case(desk, channel, allowed=False)["case"] is None
    draft = case(desk, channel)
    k = draft["case"]
    assert k and draft["ads"]["source"] == "Meta"
    assert [v["day"] for v in draft["messages"]] == [
        "2026-01-01",
        "2026-01-04",
        "2026-01-08",
    ]
    with pytest.raises(ValueError):
        desk.release(k)
    with pytest.raises(ValueError):
        desk.advance(k, "Contacted")
    desk.approve(k)
    assert "Group" in desk.release(k)
    if channel == "Voice":
        assert "నమస్కారం" in desk.release(k)
    other = case(desk, channel)["case"]
    with pytest.raises(ValueError):
        desk.release(other)
    lake.pause("Outreach", channel)
    with pytest.raises(ValueError):
        desk.release(k)
    lake.pause("Outreach", channel, False)
    desk.stop(k)
    assert not case(desk, channel)["case"]
    with pytest.raises(ValueError):
        desk.release(k)


@pytest.mark.parametrize(
    ("followers", "fit"), [(9999, False), (10000, True), (60000, True), (60001, False)]
)
def test_audience_limits(followers, fit):
    score, _ = sales.Lead(
        "Brand",
        "Instagram brand",
        "A vertical product demonstration",
        followers,
        True,
        True,
        True,
        True,
    ).grade()
    assert score == (100 if fit else 0)
    assert sales.rate_creative("100% guaranteed sales", "sales")["score"] == 0


@pytest.mark.parametrize(
    ("currency", "fx", "inr"), [("INR", 1, 500), ("USD", 81, 40500)]
)
def test_invoice_loop(lake, currency, fx, inr):
    desk = sales.SalesDesk(lake)
    k = case(desk, alias="=A1 <tag>")["case"]
    desk.approve(k)
    with pytest.raises(ValueError):
        desk.advance(k, "Paid")
    desk.advance(k, "Contacted", reply=True)
    with pytest.raises(ValueError):
        desk.release(k)
    desk.advance(k, "Sample Sent")
    desk.advance(
        k, "Approved", invoice="sample-01", currency=currency, amount=500, fx=fx
    )
    row = lake.leaderboard()[0]
    assert row["estimated_inr"] == inr and row["received_inr"] == 0
    desk.advance(k, "Paid")
    desk.advance(k, "Paid")
    row = lake.leaderboard()[0]
    assert (
        row["received_inr"] == inr
        and row["estimated_inr"] == 0
        and row["conversions"] == row["replies"] == 1
    )
    with pytest.raises(ValueError):
        lake.outcome(lake.traces()[0][0], received=999)
    output, html = desk.export()
    assert list(csv.reader(io.StringIO(output.decode("utf-8-sig"))))[1][0].startswith(
        "'="
    )
    assert b"&lt;tag&gt;" in html and b"<tag>" not in html and b"NEET PG" not in html


def test_tampered_payload_does_not_release(lake):
    desk = sales.SalesDesk(lake)
    k = case(desk)["case"]
    desk.approve(k)
    lake.query("UPDATE sales_cases SET payload='{}'")
    with pytest.raises(ValueError):
        desk.release(k)


def test_shelf_has_distinct_and_reproducible_sources(lake):
    assert specialists.CARDS == build()
    assert (
        len({c["id"] for c in specialists.CARDS})
        == len({c["name"] for c in specialists.CARDS})
        == 129
    )
    for card in specialists.CARDS:
        text, data = specialists.kit(lake, card, "pilot")
        assert "D4" in text and card["acceptance"] in text
        with ZipFile(io.BytesIO(data)) as z:
            assert b"Baseline" in z.read("evidence.csv")
    assert len(lake.leaderboard()) == 129
    items = specialists.RESOURCES["Free Prototyping Sandboxes"]
    assert (
        len(
            [
                i
                for i in items
                if i["url"] == "https://www.scram.com/" and "$9/mo" in i["note"]
            ]
        )
        == 1
    )


def test_mode_g_and_gate(lake):
    params = ("what_if", "NEET PG", "PubMed")
    flags = dict(original_commentary=True, distinct_packaging=True, rights=True)
    draft, result, good = cinema.checked_story(lake, *params, "", "", "", {})
    assert not good and not result.blocks and "mountain" in draft.title
    _, _, good = cinema.checked_story(
        lake,
        *params,
        "PMID 12345678",
        "Compare equal volumes at a fixed temperature.",
        "",
        flags,
    )
    assert good
    assert lake.leaderboard()[0]["pass_rate"] == 50
    assert lake.leaderboard()[0]["module"].startswith("Short g")
    assert route_command("ఎక్స్ రే").view == "X-ray lab"
    assert route_command("నీట్ పీజీ").view == "NEET PG"


def test_replay_renders_without_a_new_run(lake, headless_page):
    page = headless_page
    org.review_tool(lake, "bmi")
    page.set_content(org.trace_view(lake))
    assert page.locator("#percent").inner_text() == "100%"
    assert page.locator("#graph button").count() == 6
    page.locator("#play").click()
    assert page.locator("#percent").inner_text() == "17%"
    page.locator("#log button").nth(2).click()
    assert "Researcher → Builder/Coder" in page.locator("#handoff").inner_text()
    assert len(lake.traces()) == 1


def test_sales_ui_and_replay(lake):
    ui = AppTest.from_file(str(ROOT / "app.py"), default_timeout=40).run()
    ui.button(key="open_Sales desk").click().run()
    next(c for c in ui.checkbox if "Permission" in c.label).check().run()

    def press(label):
        next(b for b in ui.button if b.label == label).click().run()
        assert not ui.exception and not ui.error

    press("Compare ads & draft sequence")
    assert not any("approved draft" in b.label for b in ui.get("download_button"))
    press("Approve this sequence")
    assert any("approved draft" in b.label for b in ui.get("download_button"))
    press("Record Contacted")
    press("Log reply & stop follow-ups")
    ui.button(key="open_Command center").click().run()
    assert not ui.exception
    press("Pause")
    press("Resume")


def open_lab(page, name):
    from urllib.parse import urlsplit

    def serve(route):
        path = urlsplit(route.request.url).path.strip("/")
        if path in {
            "ecg.html",
            "xray.html",
            "neet_pg.html",
            "scorecard.js",
            "voice.html",
        }:
            route.fulfill(path=str(ROOT / "docs" / path))
        else:
            route.abort()

    page.route("https://study.test/**", serve)
    page.goto("https://study.test/" + name)


@pytest.mark.parametrize(
    ("lab", "selector", "expected"),
    [
        ("xray", "#choices button", "bones[selected][0]"),
        ("ecg", "#answers button", "byId[quiz[index][0]].name"),
    ],
)
def test_quiz_persistence(headless_page, lab, selector, expected):
    page = headless_page
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.set_default_timeout(5500)
    page.add_init_script(
        """Object.defineProperty(navigator,'clipboard',{value:{writeText:async msg=>window.copied=msg}})"""
    )
    open_lab(page, lab + ".html#quiz")
    assert page.locator("#shareScore").is_disabled()
    page.evaluate(
        """()=>{for(let i=0;i<10;i++){
        const answer=EXPECTED;
        const btn=[...document.querySelectorAll('SELECTOR')].find(b=>b.textContent===answer);
        btn.click();btn.click();document.querySelector('#next').click()
    }}""".replace("EXPECTED", expected).replace("SELECTOR", selector)
    )
    page.reload()
    badge = page.locator("#badge")
    assert "Best 10/10" in badge.text_content() and "Streak 10" in badge.text_content()
    page.locator("#shareScore").click()
    msg = page.evaluate("window.copied")
    assert "10/10" in msg and msg.endswith(lab + ".html#quiz")
    page.evaluate(
        f"""()=>[...document.querySelectorAll('{selector}')].find(b=>b.textContent!=={expected}).click()"""
    )
    page.reload()
    assert "Streak 0" in badge.text_content() and "Longest 10" in badge.text_content()
    page.add_init_script(
        "Object.defineProperty(window,'localStorage',{get(){throw Error('blocked')}})"
    )
    page.reload()
    page.locator(selector).first.click()
    assert "Session only" in page.locator("#shareNote").text_content()
    assert not errors


def test_xray_offline_camera_release(headless_page):
    page = headless_page
    page.set_default_timeout(5000)
    network = []
    page.on(
        "request",
        lambda r: (
            network.append(r.url)
            if not r.url.startswith("https://study.test/")
            else None
        ),
    )
    open_lab(page, "xray.html")
    page.locator("#camera").click()
    assert not network
    page.locator("#start").click()
    page.wait_for_function(
        'document.getElementById("notice").textContent.includes("unavailable")'
    )
    assert page.evaluate("video.srcObject===null && !camera")
    page.locator("#quiz").click()
    assert page.locator("#choices button").count() == 4


def test_neet_review_and_mobile(headless_page):
    page = headless_page
    page.set_viewport_size({"width": 360, "height": 780})
    page.set_default_timeout(5000)
    open_lab(page, "neet_pg.html")
    assert page.locator("#subjects button").count() == 19
    page.locator("#minutes").select_option("30")
    page.locator("#reveal").click()
    page.locator("#miss").click()
    page.reload()
    assert page.locator("#total").inner_text().startswith("1 / 19")
    assert page.locator("#plan article").count() == 7
    assert page.locator("#today li").count() == 1
    assert page.evaluate("document.documentElement.scrollWidth<=360")


def test_thesis_trace_excluded_from_roi(lake, rag):
    info, chapter = org.thesis_sample(ManasOrchestrator(rag, lake))
    assert info["n"] > 0 and chapter.startswith(b"PK")
    assert [e["role"] for e in lake.replay()] == list(ROLES)
    assert lake.traces()[0][3] and not lake.leaderboard()


def test_public_voice_navigation(headless_page):
    page = headless_page
    page.set_default_timeout(5000)
    open_lab(page, "voice.html")
    for phrase, target in [
        ("ఎక్స్ రే", "xray.html"),
        ("నీట్ పీజీ", "neet_pg.html"),
        ("specialists", "?view=specialists"),
        ("sales desk", "?view=sales"),
    ]:
        page.locator(".vb input").fill(phrase)
        page.locator("[data-run]").click()
        assert page.locator("#workspace").get_attribute("href").endswith(target)


def test_case_cost_cannot_override_receipts(lake):
    desk = sales.SalesDesk(lake)
    key = case(desk)["case"]
    with pytest.raises(ValueError):
        desk.set_cost(key, 100)
    desk.approve(key)
    with pytest.raises(ValueError):
        desk.set_cost(key, 100)
    desk.advance(key, "Contacted")
    for bad in ("NaN", -5, "missing"):
        with pytest.raises(ValueError):
            desk.set_cost(key, bad)
    desk.set_cost(key, 100)
    desk.advance(key, "Sample Sent")
    with pytest.raises(ValueError):
        desk.advance(key, "Approved", invoice="pilot", amount="unknown")
    desk.advance(key, "Approved", invoice="pilot", amount=500)
    desk.advance(key, "Paid")
    for _ in range(2):
        desk.set_cost(key, 125)
    row = lake.leaderboard()[0]
    assert row["received_inr"] == 500 and row["cost_inr"] == 125
    assert row["roi_pct"] == 300 and row["net_inr"] == 375
    assert all(b"125.00" in data for data in desk.export())


def test_hot_update_uses_current_sales_entry_point(monkeypatch):
    import agents
    from importlib import import_module

    # A retained package attribute can point to a pre-deploy module even
    # when the module registry contains the updated implementation.
    import_module("agents.panels")
    monkeypatch.setattr(agents, "panels", object())
    ui = AppTest.from_file(str(ROOT / "app.py"), default_timeout=40)
    ui.query_params["view"] = "sales"
    ui.run()
    assert not ui.exception and not ui.error
    assert any(b.label == "Compare ads & draft sequence" for b in ui.button)
