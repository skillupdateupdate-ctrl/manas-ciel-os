import asyncio
import json
import re
import time
from collections import Counter
from typing import Any, TypeVar

import httpx
from pydantic import BaseModel

from core.config import Settings
from core.lakehouse import Lakehouse

T = TypeVar("T", bound=BaseModel)


class Analysis(BaseModel):
    summary: str
    keywords: list[str]
    actions: list[str]


class LLMRouter:
    def __init__(
        self,
        lake: Lakehouse,
        settings: Settings | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.lake = lake
        self.record_telemetry = True
        self.cfg = settings or Settings.load()
        self.transport = transport
        self.cool: dict[str, float] = {}

    def providers(self) -> list[tuple[str, str, str, str]]:
        c = self.cfg
        return [
            p
            for p in [
                (
                    "Gemini",
                    c.GEMINI_API_KEY,
                    "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent",
                    "gemini-2.5-flash",
                ),
                (
                    "Groq",
                    c.GROQ_API_KEY,
                    "https://api.groq.com/openai/v1/chat/completions",
                    "llama-3.3-70b-versatile",
                ),
                (
                    "OpenRouter",
                    c.OPENROUTER_API_KEY,
                    "https://openrouter.ai/api/v1/chat/completions",
                    "meta-llama/llama-3.3-70b-instruct:free",
                ),
                (
                    "Ollama",
                    c.OLLAMA_BASE_URL,
                    c.OLLAMA_BASE_URL.rstrip("/") + "/api/generate",
                    "llama3.2",
                ),
            ]
            if p[1]
        ]

    async def generate_structured(
        self, prompt: str, response_model: type[T], fallback: T | None = None
    ) -> T:
        schema = response_model.model_json_schema()
        message = prompt[:16000] + "\nReturn only JSON matching " + json.dumps(schema)
        async with httpx.AsyncClient(
            timeout=18, transport=self.transport, trust_env=False
        ) as client:
            for name, key, url, model in self.providers():
                if self.cool.get(name, 0) > time.monotonic():
                    continue
                headers = {}
                body: dict[str, Any] = {}
                if name == "Gemini":
                    headers = {"x-goog-api-key": key}
                    body = {
                        "contents": [{"parts": [{"text": message}]}],
                        "generationConfig": {"responseMimeType": "application/json"},
                    }
                elif name == "Ollama":
                    body = {
                        "model": model,
                        "prompt": message,
                        "format": schema,
                        "stream": False,
                    }
                else:
                    headers = {"Authorization": "Bearer " + key}
                    body = {
                        "model": model,
                        "messages": [{"role": "user", "content": message}],
                    }
                for i in range(3):
                    start = time.monotonic()
                    status = "invalid"
                    tokens = 0
                    retry = False
                    try:
                        r = await client.post(url, json=body, headers=headers)
                        status = str(r.status_code)
                        retry = r.status_code >= 500
                        if r.is_success:
                            d = r.json()
                            tokens = int(
                                d.get("usage", {}).get("total_tokens")
                                or d.get("usageMetadata", {}).get("totalTokenCount")
                                or d.get("eval_count", 0)
                            )
                            raw = (
                                d["candidates"][0]["content"]["parts"][0]["text"]
                                if name == "Gemini"
                                else d["response"]
                                if name == "Ollama"
                                else d["choices"][0]["message"]["content"]
                            )
                            result = response_model.model_validate_json(raw)
                            status = "ok"
                            return result
                    except httpx.HTTPError:
                        status = "network"
                        retry = True
                    except (
                        ValueError,
                        TypeError,
                        IndexError,
                        KeyError,
                        AttributeError,
                    ):
                        status = "invalid"
                    finally:
                        if self.record_telemetry:
                            self.lake.add(
                                "telemetry",
                                name,
                                status,
                                tokens,
                                (time.monotonic() - start) * 1000,
                            )
                    if not retry or i == 2:
                        break
                    await asyncio.sleep(0.15 * 2**i)
                self.cool[name] = time.monotonic() + 60
        if self.record_telemetry:
            self.lake.add("telemetry", "offline", "local", 0, 0)
        if fallback is not None:
            return response_model.model_validate(fallback)
        words = Counter(re.findall(r"\w{3,}", prompt.lower()))
        return response_model.model_validate(
            {
                "summary": prompt[:600],
                "keywords": [k for k, _ in words.most_common(6)],
                "actions": [
                    "Verify cited extracts before use",
                    "Collect missing primary evidence",
                ],
            }
        )

    async def generate(self, prompt: str) -> Analysis:
        return await self.generate_structured(prompt, Analysis)
