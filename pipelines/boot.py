"""Only public feed material can enter the process-wide cache."""

import asyncio
import html
import re
import ssl
from pathlib import Path
import os
import threading
import time

import httpx
import streamlit as st

from core.lakehouse import Lakehouse
from pipelines.etl_intelligence import Intelligence


class Collector(Intelligence):
    def __init__(self, client: httpx.AsyncClient) -> None:
        self.client = client
        self.items: list[tuple[str, str, str, str, float]] = []

    def save(
        self, kind: str, title: str, source: str, body: str, velocity: float = 0
    ) -> None:
        if source.startswith("https://") and title.strip():
            self.items.append((kind, title[:350], source[:1000], body[:4500], velocity))


async def fetch(transport: httpx.AsyncBaseTransport | None = None) -> list[tuple]:
    async with httpx.AsyncClient(
        transport=transport,
        timeout=4,
        trust_env=True,
        verify=ssl.create_default_context(),
    ) as client:
        collector = Collector(client)
        try:
            async with asyncio.timeout(7):
                await asyncio.gather(
                    collector.pubmed(),
                    collector.rss(),
                    collector.kev(),
                    return_exceptions=True,
                )
        except TimeoutError:
            return collector.items
        return collector.items


class Snapshot:
    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.entries: dict[str, tuple[float, list[tuple]]] = {}

    def merge(self, items: list[tuple]) -> tuple[list[tuple], list[str]]:
        with self.lock:
            now = time.time()
            for kind in {r[0] for r in items}:
                self.entries[kind] = (now, [r for r in items if r[0] == kind])
            cached = [k for k, (stamp, _) in self.entries.items() if stamp != now]
            return [r for _, rows in self.entries.values() for r in rows], cached


@st.cache_resource
def snapshot() -> Snapshot:
    return Snapshot()


def daily_snapshot() -> list[tuple]:
    """Use only dated source links from the last committed public briefings."""
    daily = Path(__file__).resolve().parents[1] / "outputs" / "daily"
    saved = {}
    for path in sorted(daily.glob("*_briefing.md"), reverse=True)[:4]:
        try:
            text = path.read_text(encoding="utf8")
        except OSError:
            continue
        for title, source in re.findall(
            r"^    ([^\n]+)\n\n    (https://[^\s]+)$", text, re.M
        ):
            title, source = html.unescape(title), html.unescape(source)
            if not re.match(
                r"https://(?:pubmed.ncbi.nlm.nih.gov|(?:www[.])?bbc[.](?:co[.]uk|com)|nvd[.]nist[.]gov)/",
                source,
            ):
                continue
            saved.setdefault(
                source,
                ("Archive " + path.stem[:10], title[:350], source[:1000], title, 0.0),
            )
    return list(saved.values())


@st.cache_data(ttl=1800, max_entries=1, show_spinner=False)
def refresh_public_feeds() -> tuple[list[tuple], list[str], float]:
    rows = [] if os.environ.get("MANAS_OFFLINE") == "1" else asyncio.run(fetch())
    merged, cached = snapshot().merge(rows)
    if not merged:
        archive = daily_snapshot()
        if len(archive) >= 3:
            return archive, ["Daily archive · dated references"], time.time()
        from core.genesis_evolver import REFERENCE

        return (
            REFERENCE,
            ["Built-in reference material · no live connection"],
            time.time(),
        )
    return merged, cached, time.time()


def install(lake: Lakehouse, rows: list[tuple]) -> None:
    import hashlib

    for kind, title, source, _, velocity in rows:
        key = hashlib.sha256((kind + source + title).encode()).hexdigest()
        lake.add("etl_signals", key, kind, title, source, velocity)
