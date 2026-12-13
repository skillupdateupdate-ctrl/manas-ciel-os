import httpx
import pytest
from streamlit.testing.v1 import AppTest

from core import discovery as d


def test_links() -> None:
    assert len(d.TOPICS) == 11
    assert all(
        row["url"] == "https://github.com/topics/" + slug
        for slug, row in d.TOPICS.items()
    )
    assert any(r.get("repo") == "VoltAgent/awesome-codex-subagents" for r in d.SOURCES)
    assert len(d.review_steps("Review sample")) == 6
    with pytest.raises(ValueError):
        d.discover("unknown")


def test_discover() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.host == "api.github.com"
        assert request.url.params["q"] == "topic:ai-agents archived:false"
        return httpx.Response(
            200,
            json={
                "items": [
                    {"full_name": name, "pushed_at": "2026-10-11T00:00:00Z"}
                    for name in (
                        "demo/test",
                        "evil.example/../a",
                        "demo/..",
                        "https://other.org",
                    )
                ]
            },
        )

    assert d.discover("ai-agents", httpx.MockTransport(handler)) == [
        ("demo/test", "2026-10-11")
    ]
    for status, expected in [(200, []), (403, None), (429, None)]:
        assert (
            d.discover(
                "ai-agents",
                httpx.MockTransport(
                    lambda req, status=status: httpx.Response(
                        status, json={"items": []}
                    )
                ),
            )
            == expected
        )


def test_panel(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(d, "latest", lambda t: [("demo/example", "2026-11-01")])
    at = AppTest.from_string(
        "from core.guided import resources\nresources()", default_timeout=30
    ).run()
    assert len(at.selectbox[0].options) == 12
    at.button[0].click().run()
    assert not at.exception and at.selectbox[1].value == "demo/example"
    at.text_input[0].input("Editor").run()
    assert at.selectbox[1].value == "demo/example"
    at.selectbox[0].select(d.TOPICS["codex"]).run()
    assert len(at.selectbox) == 1 and not at.exception
