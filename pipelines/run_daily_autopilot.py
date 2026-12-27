import sys
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import asyncio
import html
import os
import re
from datetime import datetime, timedelta, timezone

import httpx

from agents.viral_media_swarm import ViralMediaSwarm
from bot.telegram_gateway import Telegram
from core.config import Settings
from core.genesis_evolver import daily_html, missions
from core.llm_router import LLMRouter
from pipelines.etl_intelligence import RSS, HybridRAG, Intelligence, Lakehouse


async def run_daily(
    lake: Lakehouse,
    rag: HybridRAG,
    offline: bool = False,
    transport: httpx.AsyncBaseTransport | None = None,
    push: bool = True,
) -> Path:
    today = datetime.now(timezone(timedelta(hours=5, minutes=30))).date()
    target = Path(f"outputs/daily/{today}_briefing.md")
    target.parent.mkdir(exist_ok=True, parents=True)
    cfg = Settings.load()
    async with httpx.AsyncClient(
        timeout=18, transport=transport, trust_env=False
    ) as client:
        status = (
            {}
            if offline
            else await Intelligence(rag, lake, client).run(os.getenv("RSS_URL", RSS))
        )
        rows = lake.query(
            "SELECT title,source FROM etl_signals ORDER BY cast(created_at AS DATE) DESC, row_number() over(partition by kind order by velocity desc,created_at desc), case kind when 'PubMed' then 0 when 'RSS' then 1 else 2 end LIMIT 2"
        )
        lines = [
            f"# MANAS-CIEL · {today}",
            "Review before publication.",
            str(status) if status else "Offline · local index",
        ]
        if not rows:
            lines.append("No signals available. Evergreen drafts follow.")
            rows = [
                ("How to read a research abstract", "Local exercise"),
                ("Why software updates matter", "Local exercise"),
            ]
        router = LLMRouter(
            lake, Settings(**{k: "" for k in Settings.model_fields}) if offline else cfg
        )
        swarm = ViralMediaSwarm(rag, lake, router)
        for title, source in rows:
            pack = await swarm.build(title)
            lines.extend(
                [
                    f"## Hook · {pack['score']}/100",
                    "    " + html.escape(re.sub(r"[\r\n]+", " ", title)),
                    "    " + html.escape(source.replace("\n", " ")),
                    *[
                        "    " + html.escape(line)
                        for line in pack["script"].splitlines()
                    ],
                ]
            )
        lines += ["## Draft missions for review"] + [
            "    " + html.escape(f"{m.title} · {m.topic} · {m.source}")
            for m in missions(lake, today)
        ]
        Path("outputs/daily_suggestions.html").write_text(
            daily_html(lake, today), encoding="utf8"
        )
        target.write_text("\n\n".join(lines) + "\n", encoding="utf8")
        if push and not offline:
            try:
                await Telegram(lake, rag, cfg, client).send_daily_briefing()
            except (httpx.HTTPError, ValueError, KeyError):
                print("Telegram delivery failed. Check configuration.")
    return target


if __name__ == "__main__":
    print(asyncio.run(run_daily(Lakehouse(), HybridRAG())))
