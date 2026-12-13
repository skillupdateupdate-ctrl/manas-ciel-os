import sys
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import argparse
import asyncio
import html
import json
from typing import Any

import httpx

from agents.ops_and_defensive_swarm import OnlineEmpireOps
from agents.viral_media_swarm import HookScorer
from core.agent_orchestrator import HybridRAG, Lakehouse, ManasOrchestrator
from core.config import Settings


def digest(lake: Lakehouse) -> str:
    rows = lake.query(
        "SELECT title,kind FROM etl_signals ORDER BY created_at DESC,velocity DESC LIMIT 30"
    )
    lines = ["<b>MANAS-CIEL · Morning brief</b>"]
    top = next((title for title, kind in rows if kind in ("PubMed", "KEV")), None)
    if top:
        lines.append("Watch · " + html.escape(top[:180]))
    hooks = sorted([HookScorer().hooks(t)[0] for t, _ in rows], reverse=True)
    lines.extend(f"{s}/100 · {html.escape(h)}" for s, h in hooks[:2] if s > 80)
    if not rows:
        lines.append("No indexed signals yet.")
    net = lake.query("SELECT coalesce(sum(net_inr),0) FROM online_revenue")[0][0]
    n, q = lake.query("SELECT count(*),round(avg(score),1) FROM agent_runs")[0]
    lines.append(f"Net ₹{net} · {n} tasks · quality {q if q is not None else '—'}")
    return "\n".join(lines)


class Telegram:
    def __init__(
        self, lake: Lakehouse, rag: HybridRAG, cfg: Settings, client: httpx.AsyncClient
    ) -> None:
        self.lake, self.rag, self.cfg, self.client = lake, rag, cfg, client
        self.engine = ManasOrchestrator(rag, lake)

    async def request(self, method: str, **payload: Any) -> Any:
        res = await self.client.post(
            f"https://api.telegram.org/bot{self.cfg.TELEGRAM_BOT_TOKEN}/{method}",
            json=payload,
            timeout=40,
        )
        data = res.raise_for_status().json()
        if not data["ok"]:
            raise ValueError("Telegram rejected request")
        return data["result"]

    async def send_daily_briefing(self) -> bool:
        if not self.cfg.TELEGRAM_CHAT_ID or not self.cfg.TELEGRAM_BOT_TOKEN:
            return False
        await self.request(
            "sendMessage",
            chat_id=self.cfg.TELEGRAM_CHAT_ID,
            text=digest(self.lake),
            parse_mode="HTML",
        )
        return True

    async def command(self, text: str, uid: int) -> str:
        cmd, _, arg = text.partition(" ")
        if cmd == "/ask":
            return (await self.engine.run(arg)).model_dump_json()[:3800]
        if cmd == "/hook":
            return "\n".join(f"{s} {h}" for s, h in HookScorer().hooks(arg))
        if cmd == "/abg":
            from agents.autonomous_biostats_scientist import abg

            ph, pco, bic = map(float, arg.split())
            return json.dumps(abg(ph, pco, bic))
        if cmd == "/sales":
            parts = arg.split()
            if len(parts) != 2:
                return "Use /sales INR_amount INR_per_USD"
            arg = parts[0]
            if float(arg) <= 0:
                raise ValueError("Sales must be positive")
            engine = OnlineEmpireOps(self.lake)
            if not engine.record(
                f"tg-{uid}",
                "Telegram",
                "Digital product",
                engine.payout("Direct", arg, parts[1]),
            ):
                return "Receipt already recorded"
            return "Online receipt recorded"
        return "/ask goal · /hook topic · /abg pH PaCO2 HCO3 · /sales INR_amount INR_per_USD"

    async def run_polling_listener(self) -> None:
        if not self.cfg.TELEGRAM_CHAT_ID or not self.cfg.TELEGRAM_BOT_TOKEN:
            raise SystemExit("Configure bot and private chat first")
        offset = 0
        while True:
            try:
                for item in await self.request("getUpdates", offset=offset, timeout=25):
                    uid = item["update_id"]
                    offset = uid + 1
                    msg = item.get("message", {})
                    chat = msg.get("chat", {})
                    if (
                        chat.get("type") != "private"
                        or str(chat.get("id")) != self.cfg.TELEGRAM_CHAT_ID
                    ):
                        continue
                    try:
                        reply = await self.command(msg.get("text", ""), uid)
                    except Exception:
                        reply = "Could not process. Check command and units."
                    await self.request("sendMessage", chat_id=chat["id"], text=reply)
            except (ValueError, httpx.HTTPError, KeyError):
                await asyncio.sleep(5)


async def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--listen", action="store_true")
    args = parser.parse_args()
    async with httpx.AsyncClient(trust_env=False) as client:
        bot = Telegram(Lakehouse(), HybridRAG(), Settings.load(), client)
        if args.listen:
            await bot.run_polling_listener()
        else:
            await bot.send_daily_briefing()


if __name__ == "__main__":
    asyncio.run(main())
