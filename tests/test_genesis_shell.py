import ast
import io
import json
import re
from datetime import date, timedelta
from pathlib import Path
from zipfile import ZipFile

import httpx
import pytest
from bs4 import BeautifulSoup
from streamlit.testing.v1 import AppTest

from core import spatial_org_engine as org
from core.agent_orchestrator import ManasOrchestrator
from core.config import Settings
from core.genesis_evolver import daily_gate, daily_html, formula, hatch, missions, tiles
from core.laptop_export import kit_zip
from core.quota_cascade_router import QuotaCascadeRouter
from core.voice_command_brain import (
    CARDS,
    DECKS,
    ROOT,
    SHORTCUTS,
    Command,
    route_command,
)
from pipelines.boot import install, refresh_public_feeds
from pipelines.build_public import build


def test_all_shortcuts():
    assert len(SHORTCUTS) == len(CARDS) == 100
    assert len(DECKS) == 9
    for i, c in enumerate(SHORTCUTS, 1):
        assert c["id"] == i and "{topic}" in c["prompt"]
        assert any(re.search("[ఀ-౿]", a) for a in c["aliases"])
        for alias in c["aliases"]:
            assert route_command(alias) == Command(c["title"], "")


@pytest.mark.parametrize(
    ("phrase", "action", "topic"),
    [
        ("హూక్ ఇవ్వు", "Give me hooks", ""),
        ("హూక్ ఇవ్వు గుండె", "Give me hooks", "గుండె"),
        ("థీసిస్ రిపోర్ట్", "Thesis report", ""),
        ("కొత్త టూల్ చెయ్యి", "New tool", ""),
        ("స్వాట్ చెప్పు", "SWOT", ""),
        ("ఓపెన్ కాల్ స్క్రిప్ట్", "Open call script", ""),
        ("లాప్‌టాప్ స్టేటస్", "Laptop status", ""),
        ("evolve", "Evolve", ""),
        ("swot cheppu for a pilot", "SWOT", "a pilot"),
        ("hook ivvu", "Give me hooks", ""),
        ("New shortcut give me hooks", "New shortcut", "give me hooks"),
        ("New shortcut 4D chessboard", "New shortcut", "4D chessboard"),
        ("medvisual rapid fire", "Medical cinema", "rapid fire"),
        ("My project six hats", "Six thinking hats", "My project"),
    ],
)
def test_speech(phrase, action, topic):
    assert route_command(phrase) == Command(action, topic)


def configured():
    return Settings(
        GEMINI_API_KEYS="one-secret, two-secret, one-secret",
        GROQ_API_KEYS="g1-secret,g2-secret",
        OPENROUTER_API_KEY="or-secret",
        CLOUDFLARE_ACCOUNT_ID="acct",
        CLOUDFLARE_API_TOKEN="cf-secret",
        SAMBANOVA_API_KEY="sn-secret",
        NVIDIA_NIM_API_KEY="nv-secret",
        OLLAMA_ENABLED="1",
    )


async def test_full_failover_and_telemetry(lake):
    seen = []

    def reply(req):
        seen.append(
            (
                req.url.host,
                req.headers.get("authorization"),
                json.loads(req.content)["model"],
            )
        )
        if len(seen) == 2:
            raise httpx.ReadTimeout("timed out")
        return httpx.Response(429)

    router = QuotaCascadeRouter(lake, configured(), httpx.MockTransport(reply))
    assert (await router.generate("public example")).keywords == ["public", "example"]
    assert [s[0] for s in seen] == ["generativelanguage.googleapis.com"] * 2 + [
        "api.groq.com"
    ] * 2 + ["openrouter.ai"] * 2 + [
        "api.cloudflare.com",
        "api.sambanova.ai",
        "integrate.api.nvidia.com",
        "127.0.0.1",
    ]
    assert seen[0][1] == "Bearer one-secret" and seen[1][1] == "Bearer two-secret"
    assert seen[4][2].endswith(":free") and seen[5][2] == "openrouter/free"
    assert router.availability() == (0, 10)
    log = lake.query("SELECT provider,status FROM telemetry ORDER BY created_at")
    assert (
        len(log) == 11 and log[-1] == ("offline", "local") and "secret" not in str(log)
    )
    assert "secret" not in repr(router.cfg)
    assert not QuotaCascadeRouter(
        lake, Settings(OLLAMA_BASE_URL="https://invalid.example")
    ).providers()


async def test_rotation_and_settings(lake, monkeypatch):
    Path(".env").write_text("GEMINI_API_KEYS=local-only\nGROQ_API_KEYS=g1,g2")
    Path(".streamlit").mkdir()
    Path(".streamlit/secrets.toml").write_text('GEMINI_API_KEYS="first,second"')
    assert Settings.load().GROQ_API_KEYS == "g1,g2"
    seen = []

    def ok(req):
        seen.append(req.headers["authorization"])
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "content": json.dumps(
                                {"summary": "works", "keywords": [], "actions": []}
                            )
                        }
                    }
                ]
            },
        )

    router = QuotaCascadeRouter(lake, Settings.load(), httpx.MockTransport(ok))
    for _ in range(2):
        assert (await router.generate("hello")).summary == "works"
    assert seen == ["Bearer first", "Bearer second"]
    monkeypatch.setenv("GEMINI_API_KEYS", "env-key")
    assert Settings.load().GEMINI_API_KEYS == "env-key"


@pytest.mark.parametrize(
    "host", ["api.cloudflare.com", "api.sambanova.ai", "integrate.api.nvidia.com"]
)
async def test_secondary_provider_output(lake, host):
    def reply(req):
        if req.url.host != host:
            return httpx.Response(429)
        assert req.url.path.endswith("/chat/completions")
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "content": '{"summary":"Valid","keywords":[],"actions":[]}'
                        }
                    }
                ]
            },
        )

    svc = QuotaCascadeRouter(lake, configured(), httpx.MockTransport(reply))
    assert (await svc.generate("hello")).summary == "Valid"


async def test_whisper_fallback(lake):
    calls = []

    def reply(r):
        calls.append(
            (r.headers["authorization"], b"whisper-large-v3-turbo" in r.content)
        )
        assert b"whisper-large-v3" in r.content
        return (
            httpx.Response(200, json={"text": "హూక్ ఇవ్వు"})
            if len(calls) == 3
            else httpx.Response(429)
        )

    svc = QuotaCascadeRouter(lake, configured(), httpx.MockTransport(reply))
    assert route_command(await svc.transcribe(b"mock", "wav")).action == "Give me hooks"
    assert calls == [
        ("Bearer g1-secret", False),
        ("Bearer g2-secret", False),
        ("Bearer g1-secret", True),
    ]
    assert "హూక్" not in str(lake.query("SELECT * FROM telemetry"))
    with pytest.raises(ValueError):
        await svc.transcribe(b"", "wav")


async def test_critic_and_chart(rag, lake, monkeypatch):
    o = ManasOrchestrator(rag, lake)
    assert rag.count() == 125
    for name, phrase in [("Six thinking hats", "Green"), ("4D chessboard", "D4")]:
        score, answer = await org.execute(o, Command(name, "clinical education"))
        assert 80 <= score <= 100 and phrase in answer

    async def weak(*args):
        return "?"

    monkeypatch.setattr(org, "draft", weak)
    score, _ = await org.execute(o, Command("Give me hooks", "Test"))
    assert score < 80 and lake.query("SELECT max(retries) FROM agent_runs") == [(2,)]
    status, rows = org.events(lake)
    assert status[2].startswith("Review") and len(rows) == 3
    assert list(org.chart(status).data[-1].customdata) == list(range(6))


def test_daily_gate_and_mission_history(rag, lake):
    today = date(2026, 6, 12)
    refresh_public_feeds.clear()
    rows, flags, _ = refresh_public_feeds()
    assert len(rows) >= 3 and flags
    install(lake, rows)
    first = missions(lake, today)
    assert len(first) == len({m.topic for m in first}) == 3
    lake.add("agent_runs", "hash", json.dumps(["Give me hooks"]), 50, 2, 0)
    assert missions(lake, today)[0].command == "Source audit"
    assert daily_html(lake, today).count("<article>") == 3
    assert daily_gate(rag, today) == ("", "")
    daily_gate(rag, today, "Stop")
    assert daily_gate(rag, today)[0] == "Stop"
    assert daily_gate(rag, today + timedelta(days=1)) == ("", "")


def test_builder_and_archive(rag):
    assert formula("cost = hours × rate − discount")[1]["tree"][0] == "-"
    assert formula("ధర సమానం గంటలు గుణించు రేటు")[1]["tree"][0] == "*"
    for text in ["a = abs(b)", "x = a.b", "y = 7 ** n", "z = (x, y)"]:
        with pytest.raises(ValueError):
            formula(text)
    for k in ["shortcut", "tool", "lead"]:
        asset = hatch(k, "<script>bad</script> project cost", rag)
        with ZipFile(io.BytesIO(asset.archive())) as z:
            assert z.read(asset.path).decode() == asset.content
        if k != "shortcut":
            assert "<script>bad" not in asset.content
    assert len(tiles(rag)) == 1
    hatch("shortcut", "Give me hooks for ECG", rag)
    assert route_command(tiles(rag)[0]["title"]) == Command("Give me hooks", "ECG")
    assert "Number pad" in hatch("tool", "budget", rag).content


def test_static_exports_and_privacy(tmp_path):
    build(tmp_path)
    for f in tmp_path.rglob("*"):
        if f.is_file():
            assert (
                ROOT / "docs" / f.relative_to(tmp_path)
            ).read_bytes() == f.read_bytes()
    assert (tmp_path / "laptop-kit.zip").read_bytes() == kit_zip()
    for path in [tmp_path / "voice.html", *(tmp_path / "tools").glob("*.html")]:
        soup = BeautifulSoup(path.read_text(), "html.parser")
        assert "checked" not in soup.select_one("#aiEnable").attrs
        assert "passwords" in soup.select_one("#aiNotice").text
        assert "noopener" in soup.select_one("#aiLaunch")["rel"]
        assert not soup.select("script[src]")
    assert "window.puter.ai.chat" in (tmp_path / "ai.html").read_text()
    home = (tmp_path / "index.html").read_text()
    for uri in ["tools/index.html", "ecg.html", "lead.html", "voice.html", "#services"]:
        assert uri in home


def test_command_ui():
    page = AppTest.from_file(str(ROOT / "app.py"), default_timeout=55).run()
    page.button(key="open_Command center").click().run()
    assert not page.error and not page.exception
    assert len([b for b in page.button if b.label == "Approve & Execute"]) == 3
    next(b for b in page.button if b.label == "Six thinking hats").click().run()
    assert "White" in page.session_state.answer and not page.exception
    page.button(key="open_Command center").click().run()
    next(b for b in page.button if b.label == "New tool").click().run()
    assert page.session_state.workspace == "Genesis"
    next(b for b in page.button if b.label == "New tool").click().run()
    assert (
        page.session_state.asset.path.startswith("docs/tools/") and not page.exception
    )
    page.session_state.workspace = "Shorts factory"
    page.run()
    next(b for b in page.button if b.label == "Rapid-fire mysteries").click().run()
    assert page.session_state.cinema_preset == "mystery" and not page.exception
    assert any("multi-platform" in b.label for b in page.get("download_button"))


def test_release_hygiene():
    banned = (
        "kit" + "chen",
        "fo" + "od",
        "calculate the mean and median of " + "12, " + "29, " + "31",
    )
    for p in ROOT.rglob("*"):
        if p.suffix not in {
            ".py",
            ".html",
            ".json",
            ".md",
            ".js",
            ".bat",
            ".toml",
            ".txt",
            ".yml",
            ".cjs",
        } or any(
            part.startswith(".") and part not in (".github", ".streamlit")
            for part in p.relative_to(ROOT).parts
        ):
            continue
        if p.name == "secrets.toml":
            continue
        text = p.read_text(encoding="utf-8")
        assert not any(x in text.casefold() for x in banned), p
        assert not re.search(r"\bTO" + r"DO\b", text), p
        if p.suffix == ".py":
            assert not any(
                isinstance(n, ast.Pass) for n in ast.walk(ast.parse(text))
            ), p


def test_bridge_reruns_single_pad_and_payer_isolation(headless_page):
    page = headless_page
    errors = []
    page.on("pageerror", lambda event: errors.append(str(event)))
    source = (ROOT / "components/voice_bridge.html").read_text()
    markup, js = source.split('<script type="module">')
    module = js.split("</script>")[0].replace(
        "export default function", "function"
    )
    page.set_content(
        markup
        + '<input type="text" id="test"><script>'
        + module
        + """window.SpeechRecognition=class {start(){this.onresult({results:[[{transcript:this.lang}]]});this.onend()}abort(){}};
        for(let i=0;i<6;i++)voice({parentElement:document,setTriggerValue:(_,text)=>window.transcript=text,data:{}})</script>"""
    )
    page.locator("#test").click()
    assert page.locator("aside").count() == 1
    page.get_by_role("button", name="z", exact=True).click()
    assert page.locator("#test").input_value() == "z"
    for label, language in [
        ("Speak Telugu", "te-IN"),
        ("Speak English", "en-IN"),
    ]:
        page.get_by_role("button", name=label).click()
        assert page.evaluate("window.transcript") == language
    page.goto("about:blank")
    page.set_content((ROOT / "docs/voice.html").read_text())
    assert page.locator("#decks button").count() == 9
    page.locator(".vb input").fill("Test phrase stays here")
    page.locator("#aiEnable").check()
    assert page.locator("#aiLaunch").get_attribute("href") == "ai.html#voice"
    assert page.locator("script[src]").count() == 0
    assert not errors, errors
