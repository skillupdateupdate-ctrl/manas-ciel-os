import io

import httpx
import pytest
from reportlab.pdfgen.canvas import Canvas

from core.agent_orchestrator import ManasOrchestrator
from core.hybrid_rag import HybridRAG
from core.llm_router import Lakehouse, LLMRouter, Settings


async def test_router(lake: Lakehouse) -> None:
    calls = []

    def reply(r: httpx.Request) -> httpx.Response:
        calls.append(r.url.host)
        if "google" in r.url.host:
            return httpx.Response(429)
        if "groq" in r.url.host:
            return httpx.Response(500)
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "content": '{"summary":"yes","actions":[],"keywords":[]}'
                        }
                    }
                ]
            },
        )

    router = LLMRouter(
        lake,
        Settings(GEMINI_API_KEY="a", GROQ_API_KEY="b", OPENROUTER_API_KEY="c"),
        httpx.MockTransport(reply),
    )
    assert (await router.generate("x")).summary == "yes"
    assert len(calls) == 5
    await router.generate("x")
    assert len(calls) == 6
    assert (await LLMRouter(lake).generate("local local")).keywords == ["local"]


def test_pdf(rag: HybridRAG) -> None:
    f = io.BytesIO()
    c = Canvas(f)
    c.drawString(50, 700, "clinical trial aspirin")
    c.save()
    assert rag.ingest("a.pdf", f.getvalue()) == 1
    assert rag.ingest("b.txt", b"clinical trial aspirin") == 0
    rag.ingest("other.md", b"trial duration")
    hit = rag.search("aspirin")[0]
    assert hit.source_id == "a.pdf" and hit.rrf_score == pytest.approx(2 / 61)
    rag.link("trial", "studies", "aspirin")


def test_parquet() -> None:
    l = Lakehouse()
    l.add("business_ledger", "cash", 42, "one")
    l.parquet("business_ledger", "a.parquet")
    l.close()
    l = Lakehouse()
    assert l.query("select amount from business_ledger") == [(42,)]
    l.query("delete from business_ledger")
    l.parquet("business_ledger", "a.parquet", True)
    assert l.query("select amount from business_ledger") == [(42,)]
    l.close()


async def test_loop(
    rag: HybridRAG, lake: Lakehouse, monkeypatch: pytest.MonkeyPatch
) -> None:
    o = ManasOrchestrator(rag, lake)
    original = o.critic.run
    monkeypatch.setattr(
        o.critic, "run", lambda s: 30 if s.iteration == 1 else original(s)
    )
    s = await o.run("mean 1 2 3")
    assert s.iteration == 2 and "mean=2" in s.output
    assert (await o.run("unknown")).iteration == 3


async def test_invalid_json_to_ollama(lake: Lakehouse) -> None:
    def answer(req: httpx.Request) -> httpx.Response:
        if "google" in req.url.host:
            return httpx.Response(
                200, json={"candidates": [{"content": {"parts": [{"text": "{}"}]}}]}
            )
        assert req.url.path == "/api/generate"
        return httpx.Response(
            200,
            json={
                "response": '{"summary":"local model","keywords":[],"actions":[]}',
                "eval_count": 25,
            },
        )

    router = LLMRouter(
        lake,
        Settings(GEMINI_API_KEY="a", OLLAMA_BASE_URL="http://127.0.0.1:11434"),
        httpx.MockTransport(answer),
    )
    assert (await router.generate("abc")).summary == "local model"
    assert lake.query("select tokens from telemetry where provider='Ollama'") == [(25,)]


def test_url_and_graph(rag: HybridRAG, monkeypatch: pytest.MonkeyPatch) -> None:
    import socket

    from core.hybrid_rag import download

    with pytest.raises(ValueError):
        download("http://127.0.0.1/private")
    monkeypatch.setattr(
        socket,
        "getaddrinfo",
        lambda *args, **kwargs: [(0, 0, 0, "", ("93.184.216.34", 443))],
    )
    real = httpx.Client

    def response(req: httpx.Request) -> httpx.Response:
        assert req.headers["host"] == "example.org"
        return httpx.Response(200, text="<main>Greek letters</main>")

    monkeypatch.setattr(
        httpx,
        "Client",
        lambda **kw: real(transport=httpx.MockTransport(response), **kw),
    )
    assert rag.ingest("https://example.org") == 1
    assert rag.search("Greek")[0].excerpt == "Greek letters"
    assert rag.ingest("doc.json", b'{"text":"Delta"}') == 1
    assert rag.search("Delta")[0].source_id == "doc.json"


async def test_tools_and_grounding(lake: Lakehouse, rag: HybridRAG) -> None:
    o = ManasOrchestrator(rag, lake)
    assert "Hook score" in (await o.run("hook how to check")).output
    assert "widths" in (await o.run("csv x,y\n1,2")).output
    rag.ingest("study.txt", b"Trial enrolled fifty people.")
    out = await o.run("Trial")
    assert "study.txt" in out.output and out.score >= 80
    assert "unavailable" in (await o.run("unrelated")).output
