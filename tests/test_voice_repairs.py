"""Checks for the four-tab voice UI, transcript relevance, and Windows actions."""

import http.client
import json
import os
import secrets
import threading
from pathlib import Path

import httpx
import pytest
from streamlit.testing.v1 import AppTest

from core.agent_orchestrator import AgentState, CriticNode, ManasOrchestrator
from core.llm_router import Analysis, LLMRouter, Settings
from core.spatial_org_engine import evaluate
from core.voice_command_brain import route_command, relevance
from laptop_kit import laptop_voice_bridge as bridge, windows_input as desktop

ROOT = Path(__file__).resolve().parents[1]
CHECK = "వింటున్నావా హలో ఆర్ యు లిజనింగ్"
WRONG = "[Node 014 · తెలుగు + English localization #0] Choose a language and read every line.\nVerify the timing and the source."


@pytest.mark.parametrize(
    "phrase",
    [CHECK, "వింటున్నావా హలో ఆర్ యు లిసనింగ్?", "Hello, are you listening?", "Can you hear me?"],
)
async def test_presence_check_never_searches_vault(phrase, rag, lake, monkeypatch):
    monkeypatch.setattr(rag, "ranks", lambda q: pytest.fail("Unexpected vault lookup"))
    result = await ManasOrchestrator(rag, lake).run(phrase)
    assert "I received your message" in result.output
    assert "Offline" in result.output and "Node 014" not in result.output
    assert not result.evidence and result.score <= 20 and result.iteration == 0
    assert not lake.query("SELECT * FROM agent_runs")
    assert evaluate(WRONG, phrase)[0] <= 20


def test_off_topic_and_keyword_echo_are_not_evidence():
    for request, reply in [
        (CHECK, WRONG),
        ("ECG treatment", "ECG price is listed in a table."),
        ("heart rate", "No matching evidence about heart rate."),
        ("compare study costs", WRONG),
    ]:
        result = Analysis(
            summary=reply, keywords=request.split(), actions=[request]
        ).model_dump_json()
        state = AgentState(goal=request, output=result)
        assert CriticNode().run(state) <= 20
        assert evaluate(reply, request)[0] <= 20
    assert relevance("గుండె గురించి చెప్పు", "The heart pumps blood.") == 1
    assert relevance("గుండె గురించి చెప్పు", "గుడి వద్ద ఉన్న సమాచారం.") == 0


def test_four_tabs_session_isolation_and_no_grade_for_greeting():
    ui = AppTest.from_file(str(ROOT / "app.py"), default_timeout=35).run()
    assert [t.label for t in ui.tabs] == [
        "Voice & Shortcuts",
        "Medical Labs",
        "Study & Thesis",
        "Laptop & Settings",
    ]
    assert not ui.sidebar.radio and not ui.metric
    assert [x.label for x in ui.expander] == ["Advanced Tools"]
    assert ui.session_state.advanced is False
    ui.session_state.queued = route_command(CHECK)
    ui.run()
    assert "మీ సందేశం అందింది" in ui.session_state.answer
    assert "Node 014" not in ui.session_state.answer
    assert "score" not in ui.session_state and not ui.exception
    ui.session_state.queued = route_command("unindexedzztrial request")
    ui.run()
    assert ui.session_state.score <= 20 and ui.warning
    ui.session_state.workspace = "Laptop"
    ui.run()
    value = secrets.token_urlsafe(25)
    ui.radio[0].set_value("Groq").run()
    ui.text_input(key="pending_key").set_value(value)
    next(b for b in ui.button if b.label == "Use for this session").click().run()
    assert not ui.exception
    assert ui.session_state.session_engine.router.cfg.GROQ_API_KEY == value
    assert not ui.session_state.demo.router.providers()
    assert not ui.text_input(key="pending_key").value
    assert not Path(".env").exists()
    next(b for b in ui.button if b.label == "Forget session keys").click().run()
    assert (
        "provider_keys" not in ui.session_state
        and "session_engine" not in ui.session_state
    )


@pytest.mark.parametrize("provider", ["GEMINI", "GROQ"])
async def test_session_provider_answers_without_retrieval(provider, rag, lake):
    key = secrets.token_urlsafe(18)

    def reply(req):
        assert key in str(dict(req.headers))
        content = Analysis(
            summary="Raindrops refract light to form rainbows.", keywords=[], actions=[]
        ).model_dump_json()
        return httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": content}}],
                "candidates": [{"content": {"parts": [{"text": content}]}}],
            },
        )

    router = LLMRouter(
        lake, Settings(**{provider + "_API_KEY": key}), httpx.MockTransport(reply)
    )
    result = await ManasOrchestrator(rag, lake, router).run("What are rainbows?")
    assert "refract" in result.output and 20 < result.score < 100
    assert key not in str(lake.query("SELECT * FROM telemetry"))


def test_localhost_launch_and_session_token(monkeypatch, tmp_path):
    monkeypatch.setenv("LOCALAPPDATA", os.fspath(tmp_path))
    monkeypatch.setattr(bridge.Owner, "start", lambda self: None)
    launched = []
    monkeypatch.setattr(bridge, "show_pad", launched.append)
    monkeypatch.setattr(bridge.LocalServer, "serve_forever", lambda self: None)
    bridge.main()
    assert len(launched) == 1 and launched[0].startswith("http://localhost:8765/#")
    assert "127.0.0.1" not in launched[0]


@pytest.mark.parametrize(
    "phrase,expected",
    [
        ("open Google Chrome", ("open", "chrome")),
        ("ఎడ్జ్ ఓపెన్ చెయ్యి", ("open", "edge")),
        ("నోట్‌ప్యాడ్ తెరువు", ("open", "notepad")),
        ("launch File Explorer", ("open", "explorer")),
        ("యూట్యూబ్ ఓపెన్ చేయి", ("open", "youtube")),
        ("open Chat GPT", ("open", "chatgpt")),
        ("scroll down", ("down", None)),
        ("పైకి", ("up", None)),
        ("press enter", ("enter", None)),
        ("వెనక్కి", ("back", None)),
        ("switch tab", ("switch tab", None)),
        ("close tab", ("close tab", None)),
        ("కాపీ చెయ్", ("copy", None)),
        ("paste", ("paste", None)),
        ("undo", ("undo", None)),
        ("click Save as", ("label", "save as")),
        ("గ్రిడ్ చూపించు", ("show grid", None)),
        ("click 6", ("cell", 6)),
        ("క్లిక్ ఆరు", ("cell", 6)),
        ("౧౬ క్లిక్ చేయి", ("cell", 16)),
    ],
)
def test_spoken_commands(phrase, expected):
    assert desktop.parse_command(phrase) == expected


def test_grid_geometry_and_refusals():
    assert [desktop.grid_point(n, (0, 0, 1600, 800)) for n in range(1, 17)] == [
        (x, y) for y in (100, 300, 500, 700) for x in (200, 600, 1000, 1400)
    ]
    assert desktop.grid_point(6, (-1000, 40, 600, 840)) == (-400, 340)
    for n in (0, 17, -1):
        with pytest.raises(ValueError):
            desktop.grid_point(n, (10, 20, 30, 40))
    for phrase in (
        "click 0",
        "click seventeen hundred\x00",
        "open cmd",
        "open https://example.org",
        "open notepad && dir",
        "close all tabs",
        "click 17",
    ):
        with pytest.raises(ValueError):
            desktop.parse_command(phrase)


def test_desktop_input_only_targets_selected_window(monkeypatch):
    d = desktop.Desktop("test")
    d.target, d.pad, d.active = (30, 90, "chrome.exe"), 17, True
    sent = []
    monkeypatch.setattr(d, "_is_pad", lambda hwnd: hwnd == 17)
    monkeypatch.setattr(d, "_identity", lambda hwnd: d.target)
    monkeypatch.setattr(d, "current", lambda: 30, raising=False)

    def receive(count, items, size):
        sent.extend((e.data.keyboard.vk, e.data.keyboard.flags) for e in items)
        return count

    monkeypatch.setattr(d, "send", receive, raising=False)
    for phrase, target in [
        ("enter", None),
        ("click 6", list(d.target)),
        ("close tab", [99, 90, "chrome.exe"]),
    ]:
        with pytest.raises(ValueError):
            d.control(phrase, target)
    assert not sent
    d.control("switch tab", list(d.target))
    assert sent == [(17, 0), (9, 0), (9, 2), (17, 2)]


def test_explicit_groq_request_and_token_boundary(monkeypatch, tmp_path):
    owner = bridge.Owner(tmp_path)
    secret = secrets.token_urlsafe(24)
    owner.action({"action": "groq-key", "text": secret})
    assert secret not in json.dumps(owner.action({"action": "status"}))

    class Groq:
        def __init__(self, host, timeout):
            assert host == "api.groq.com"

        def request(self, method, path, body, headers):
            assert method == "POST" and path == "/openai/v1/audio/transcriptions"
            assert headers["Authorization"] == "Bearer " + secret
            assert (
                b"whisper-large-v3" in body
                and b"\r\nte\r\n" in body
                and secret.encode() not in body
            )

        def getresponse(self):
            return Transcript()

        def close(self):
            return None

    class Transcript:
        status = 200

        def read(self, n):
            return json.dumps({"text": CHECK}).encode()

    monkeypatch.setattr(http.client, "HTTPSConnection", Groq)
    with bridge.LocalServer(owner, 0) as server:
        thread = threading.Thread(target=server.serve_forever, args=(0.01,))
        thread.start()
        try:
            with httpx.Client(
                trust_env=False, base_url="http://" + server.authority
            ) as client:
                headers = {
                    "Origin": "http://" + server.authority,
                    "Content-Type": "audio/webm",
                    "X-Language": "te",
                }
                clip = b"\x1aE\xdf\xa3sample"
                assert (
                    client.post("/whisper", headers=headers, content=clip).status_code
                    == 403
                )
                headers["X-Owner-Key"] = owner.token
                assert (
                    client.post("/whisper", headers=headers, content=b"bad").status_code
                    == 400
                )
                assert client.post(
                    "/whisper", headers=headers, content=clip
                ).json() == {"result": CHECK}
                assert (
                    client.post(
                        "/whisper",
                        headers={**headers, "Origin": "https://example.org"},
                        content=clip,
                    ).status_code
                    == 403
                )
        finally:
            server.shutdown()
            thread.join()
    assert not [p for p in tmp_path.rglob("*") if p.is_file()]
