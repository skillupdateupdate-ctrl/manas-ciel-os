import argparse
import asyncio
import json
import sys
from pathlib import Path

from agents.viral_media_swarm import HookScorer
from core.agent_orchestrator import HybridRAG, Lakehouse, ManasOrchestrator
from core.config import LIMIT, Settings


async def main() -> None:
    parser = argparse.ArgumentParser(prog="manas")
    commands = parser.add_subparsers(dest="cmd", required=True)
    commands.add_parser("doctor")
    commands.add_parser("ingest").add_argument("path", type=Path)
    commands.add_parser("ask").add_argument("goal")
    commands.add_parser("hook").add_argument("line")
    auto = commands.add_parser("autopilot")
    auto.add_argument("--offline", action="store_true")
    stats = commands.add_parser("biostats")
    stats.add_argument("path", type=Path)
    stats.add_argument("--out", type=Path, default=Path("report.docx"))
    stats.add_argument("--x")
    stats.add_argument("--y")
    args = parser.parse_args()
    lake = Lakehouse()
    rag = HybridRAG()
    try:
        o = ManasOrchestrator(rag, lake)
        match args.cmd:
            case "doctor":
                print(
                    json.dumps(
                        dict(
                            python=sys.version.split()[0],
                            supported=sys.version_info >= (3, 12),
                            duckdb=lake.query("SELECT version()")[0][0],
                            sqlite=rag.db.execute("pragma quick_check").fetchone()[0],
                            chunks=rag.count(),
                            configured={
                                k: bool(getattr(o.router.cfg, k))
                                for k in Settings.model_fields
                            },
                            offline=bool(
                                (
                                    await type(o.router)(
                                        lake,
                                        Settings(
                                            **{k: "" for k in Settings.model_fields}
                                        ),
                                    ).generate("local check")
                                ).keywords
                            ),
                        ),
                        indent=2,
                    )
                )
            case "hook":
                print(HookScorer().score(args.line))
            case "ask":
                print((await o.run(args.goal)).model_dump_json(indent=2))
            case "ingest":
                p = args.path
                if not p.exists():
                    raise FileNotFoundError(p)
                for f in sorted(p.rglob("*")) if p.is_dir() else [p]:
                    if f.is_file() and f.suffix.lower() in (
                        ".pdf",
                        ".txt",
                        ".md",
                        ".json",
                    ):
                        print(f, rag.ingest(str(f)))
            case "biostats":
                from agents import autonomous_biostats_scientist as bio

                with args.path.open("rb") as fp:
                    df, log = bio.clean(bio.read(fp.read(LIMIT + 1), args.path.name))
                nums = list(df.select_dtypes("number"))
                y = args.y or (nums[-1] if nums else df.columns[-1])
                choices = [
                    c
                    for c in df
                    if c != y and c not in nums and 2 <= df[c].nunique() <= 20
                ]
                x = args.x or (choices or [c for c in df if c != y])[0]
                info, fig = bio.analyze(df, x, y)
                out = args.out
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_bytes(bio.chapter(info, log, rag, lake))
                log.to_json(out.with_suffix(".audit.json"), orient="records")
                fig.write_html(out.with_suffix(".html"))
                print(x, y, info["test"], out)
            case "autopilot":
                from pipelines.run_daily_autopilot import run_daily

                print(await run_daily(lake, rag, args.offline))
    finally:
        lake.close()
        rag.db.close()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except Exception as exc:
        sys.exit(
            f"{type(exc).__name__}: check data, permissions, configuration and database locks"
        )
