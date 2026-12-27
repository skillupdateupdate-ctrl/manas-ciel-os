import asyncio
import json
import re
import time
from collections import Counter
from threading import RLock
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


class QuotaCascadeRouter:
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
        self.cool: dict[tuple[str, str, str], float] = {}
        self.cursor: Counter[str] = Counter()
        self.lock = RLock()

    def _keys(self, provider: str, rotate: bool = False) -> list[str]:
        aliases = {
            "CLOUDFLARE": self.cfg.CLOUDFLARE_API_TOKEN,
            "NVIDIA": self.cfg.NVIDIA_NIM_API_KEY,
        }
        raw = (
            getattr(self.cfg, provider + "_API_KEYS", "")
            or getattr(self.cfg, provider + "_API_KEY", "")
            or aliases.get(provider, "")
        )
        keys = list(dict.fromkeys(x.strip() for x in raw.split(",") if x.strip()))
        if not keys or not rotate:
            return keys
        with self.lock:
            i = self.cursor[provider] % len(keys)
            self.cursor[provider] += 1
            return keys[i:] + keys[:i]

    def providers(self, rotate: bool = False) -> list[tuple[str, str, str, str]]:
        routes = [
            (
                "Gemini",
                key,
                (
                    "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"
                    if self.cfg.GEMINI_API_KEYS
                    else "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent"
                ),
                "gemini-2.5-flash",
            )
            for key in self._keys("GEMINI", rotate)
        ]
        routes.extend(
            (
                "Groq",
                key,
                "https://api.groq.com/openai/v1/chat/completions",
                "llama-3.3-70b-versatile",
            )
            for key in self._keys("GROQ", rotate)
        )
        if self.cfg.OPENROUTER_API_KEY:
            for model in ("meta-llama/llama-3.3-70b-instruct:free", "openrouter/free"):
                routes.append(
                    (
                        "OpenRouter",
                        self.cfg.OPENROUTER_API_KEY,
                        "https://openrouter.ai/api/v1/chat/completions",
                        model,
                    )
                )
        cfg = self.cfg
        account = cfg.CLOUDFLARE_ACCOUNT_ID.strip()
        if re.fullmatch(r"[A-Za-z0-9_-]{1,80}", account):
            routes.extend(
                (
                    "Cloudflare Workers AI",
                    key,
                    f"https://api.cloudflare.com/client/v4/accounts/{account}/ai/v1/chat/completions",
                    cfg.CLOUDFLARE_MODEL or "@cf/google/gemma-4-26b-a4b-it",
                )
                for key in self._keys("CLOUDFLARE", rotate)
            )
        routes.extend(
            (
                "SambaNova",
                key,
                "https://api.sambanova.ai/v1/chat/completions",
                cfg.SAMBANOVA_MODEL or "Meta-Llama-3.3-70B-Instruct",
            )
            for key in self._keys("SAMBANOVA", rotate)
        )
        routes.extend(
            (
                "NVIDIA NIM",
                key,
                "https://integrate.api.nvidia.com/v1/chat/completions",
                cfg.NVIDIA_NIM_MODEL or "meta/llama-3.3-70b-instruct",
            )
            for key in self._keys("NVIDIA", rotate)
        )
        url = cfg.OLLAMA_BASE_URL.rstrip("/")
        if not url and cfg.OLLAMA_ENABLED.lower() in {"1", "true", "yes"}:
            url = "http://127.0.0.1:11434"
        if re.fullmatch(
            r"http://(?:127[.]0[.]0[.]1|localhost|\[::1\])(?::[0-9]{1,5})?", url
        ):
            routes.append(
                ("Ollama", url, url + "/api/generate", cfg.OLLAMA_MODEL or "llama3.2")
            )
        return routes

    def availability(self) -> tuple[int, int]:
        routes = self.providers()
        ready = sum(
            self.cool.get((name, key, model), 0) <= time.monotonic()
            for name, key, _, model in routes
        )
        return ready, len(routes)

    async def transcribe(self, audio: bytes, suffix: str, language: str = "te") -> str:
        """Explicit uploads only. Never store audio, transcript, HTTP payloads or keys."""
        if (
            not 0 < len(audio) <= 25 * 1024**2
            or language not in ("te", "en")
            or suffix not in ("wav", "mp3", "m4a", "ogg", "webm", "flac", "mp4")
        ):
            raise ValueError("Choose a supported audio file up to 25 MiB.")
        keys = self._keys("GROQ", True)
        async with httpx.AsyncClient(
            timeout=30, transport=self.transport, trust_env=False
        ) as client:
            for model in ("whisper-large-v3", "whisper-large-v3-turbo"):
                for key in keys:
                    slot = ("Whisper", key, model)
                    start = time.monotonic()
                    if self.cool.get(slot, 0) > start:
                        continue
                    status = "invalid"
                    try:
                        response = await client.post(
                            "https://api.groq.com/openai/v1/audio/transcriptions",
                            headers={"Authorization": "Bearer " + key},
                            data={"model": model, "language": language},
                            files={
                                "file": (
                                    "voice." + suffix,
                                    audio,
                                    "application/octet-stream",
                                )
                            },
                        )
                        status = str(response.status_code)
                        if response.is_success:
                            status = "invalid"
                            result = response.json()["text"].strip()
                            if result:
                                status = "ok"
                                return result[:4000]
                    except httpx.HTTPError:
                        status = "network"
                    except (ValueError, TypeError, KeyError, AttributeError):
                        status = "invalid"
                    finally:
                        if self.record_telemetry:
                            self.lake.add(
                                "telemetry",
                                "Whisper",
                                status,
                                0,
                                (time.monotonic() - start) * 1000,
                            )
                    self.cool[slot] = time.monotonic() + 60
        raise ValueError("Whisper unavailable. Use browser speech or a shortcut.")

    async def generate_structured(
        self, prompt: str, response_model: type[T], fallback: T | None = None
    ) -> T:
        schema = response_model.model_json_schema()
        message = prompt[:16000] + "\nReturn only JSON matching " + json.dumps(schema)
        async with httpx.AsyncClient(
            timeout=httpx.Timeout(18, connect=5),
            transport=self.transport,
            trust_env=False,
        ) as client:
            routes = self.providers(rotate=True)
            for name, key, url, model in routes:
                slot = (name, key, model)
                if self.cool.get(slot, 0) > time.monotonic():
                    continue
                headers = {}
                body: dict[str, Any] = {}
                if name == "Gemini" and url.endswith(":generateContent"):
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
                                if name == "Gemini" and "candidates" in d
                                else d["response"]
                                if name == "Ollama"
                                else d["choices"][0]["message"]["content"]
                            )
                            if isinstance(raw, str) and raw.strip().startswith("```"):
                                raw = re.sub(
                                    r"^```(?:json)?\s*|\s*```$",
                                    "",
                                    raw.strip(),
                                    flags=re.I,
                                )
                            result = response_model.model_validate_json(raw)
                            status = "ok"
                            return result
                    except httpx.HTTPError:
                        status = "network"
                        retry = len(routes) == 1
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
                self.cool[slot] = time.monotonic() + 60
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
