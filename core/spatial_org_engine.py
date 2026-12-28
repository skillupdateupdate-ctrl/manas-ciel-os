"""Interactive routing and a topic and structure check. Scores do not assert factual accuracy."""

import hashlib
import json
import time
from pathlib import Path
from core.execution import Run, ROLES
from core.voice_command_brain import CARDS, research, relevance_grade

import plotly.graph_objects as go

from core.voice_command_brain import Command, draft

NODES = (
    "Voice Commander",
    "Clinical & 3D ECG Lab",
    "Viral Media & Open-Calls Studio",
    "Micro-Tool SEO Factory",
    "Revenue & AppSec Ops",
    "Genesis Self-Evolver",
)
DESTINATIONS = (
    "Voice shortcuts",
    "Heart & ECG",
    "Shorts factory",
    "Micro tools",
    "Online services & ops",
    "Genesis",
)


def evaluate(content, request):
    tests = [
        (40, len(content.strip()) >= 60, "Expand the draft to a usable length."),
        (20, len(content.splitlines()) >= 2, "Separate the result and next step."),
        (
            20,
            not any(
                token in content.lower()
                for token in ("{topic}", "[insert", "undefined", "lorem ipsum")
            ),
            "Resolve template fields.",
        ),
        (
            20,
            any(x in content for x in (".", "?", "·", "లో", "!", "—")),
            "Provide a complete sentence or labeled result.",
        ),
    ]
    score = sum(weight for weight, ok, _ in tests if ok)
    feedback = [label for _, ok, label in tests if not ok]
    score = relevance_grade(request, content, score)
    if score <= 20:
        feedback.append(
            "No clear match. Address the requested topic directly or supply a source."
        )
    return score, feedback


def record(o, cmd, score, attempts, start):
    trace = [
        NODES[cmd.specialist],
        cmd.action,
        f"Topic and format {score}/100",
        f"{attempts} attempt(s)",
    ]
    o.lake.add(
        "agent_runs",
        hashlib.sha256(cmd.topic.encode()).hexdigest(),
        json.dumps(trace, ensure_ascii=False),
        score,
        attempts - 1,
        (time.monotonic() - start) * 1000,
    )


async def execute(o, cmd: Command):
    start = time.monotonic()
    feedback = []
    best = (-1, "")
    card = CARDS[cmd.action]
    category = "Outreach" if card["deck"] == "Outreach/Email" else "Content"
    with Run(o.lake, category, cmd.action) as run:
        with run.step(1, "Select shortcut and topic") as step:
            step.check(cmd.topic.strip() and "{topic}" in card["prompt"])
        with run.step(2, "Look up supporting material") as step:
            evidence = research(o, cmd.topic)
            step.label = f"{card['deck']} · {len(evidence.splitlines())} related lines"
            step.check(
                evidence or card["deck"] != "MBBS Clinical", "No clinical sources found"
            )
        for attempt in range(1, 4):
            with run.step(3, f"Compose draft {attempt}") as step:
                answer = await draft(o, cmd, feedback, evidence)
                step.check(answer.strip())
            with run.step(4, "Normalize draft and check template") as step:
                result = answer.replace("\r\n", "\n").strip()
                step.check(result and "{topic}" not in result)
            with run.step(5, "Check topic and format") as step:
                score, feedback = evaluate(result, cmd.topic)
                step.label = (
                    f"Topic and format {score}/100 · {len(feedback)} review notes"
                )
                step.check(score >= 80)
            if score > best[0]:
                best = score, result
            if score >= 80 or (score <= 20 and o.router.providers()):
                break
        with run.step(6, "Review best draft") as step:
            step.check(
                best[0] >= 80
                and all(x[2] for x in run.events[:2])
                and "{topic}" not in best[1],
                "Keep as draft · review input, evidence or result",
            )
    record(o, cmd, best[0], attempt, start)
    return best


def events(lake):
    rows = lake.query(
        "SELECT trace,score,created_at FROM agent_runs ORDER BY created_at DESC LIMIT 18"
    )
    status = ["Ready"] * len(NODES)
    ticker = []
    for trace, score, stamp in rows:
        info = json.loads(trace)
        name = info[0] if info and info[0] in NODES else NODES[0]
        idx = NODES.index(name)
        if status[idx] == "Ready":
            status[idx] = ("Checked" if score >= 80 else "Review") + f" · {score}"
        ticker.append(
            f"{stamp:%H:%M:%S}  {name}  /  {info[1] if len(info) > 1 else 'Run'}  /  {score} of 100"
        )
    return status, ticker


def chart(status):
    x, y = [0, -1, 0, 1, -0.9, 0.9], [1, 0, 0, 0, -1, -1]
    fig = go.Figure()
    for src, dst in [(0, 1), (0, 2), (0, 3), (1, 4), (2, 4), (2, 5), (3, 5), (4, 5)]:
        fig.add_scatter(
            x=[x[src], x[dst]],
            y=[y[src], y[dst]],
            line_color="#31546a",
            line_width=2,
            mode="lines",
            hoverinfo="skip",
        )
    short = ["Voice", "Clinical", "Media", "Tools", "Revenue", "Genesis"]
    fig.add_scatter(
        x=x,
        y=y,
        mode="markers+text",
        customdata=list(range(6)),
        text=[f"<b>{t}</b><br>{s}" for t, s in zip(short, status)],
        textposition="middle center",
        textfont=dict(color="#f2fbff", size=12),
        marker=dict(
            size=88,
            symbol="square",
            color=[
                "#14364b"
                if s == "Ready"
                else "#145549"
                if s.startswith("Checked")
                else "#764126"
                for s in status
            ],
            line=dict(color="#4bb59e", width=1),
        ),
        hovertext=NODES,
        hovertemplate="%{hovertext}<extra>Click to open</extra>",
    )
    fig.update_layout(
        height=344,
        margin=dict(l=0, r=0, t=0, b=0),
        showlegend=False,
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
        xaxis=dict(visible=False, range=[-1.6, 1.6], fixedrange=True),
        yaxis=dict(visible=False, range=[-1.56, 1.56], fixedrange=True),
    )
    return fig


def trace_view(lake, run_id=None, autoplay=False):
    data = json.dumps(
        dict(roles=ROLES, events=lake.replay(run_id), autoplay=autoplay),
        ensure_ascii=False,
    )
    return (
        Path(__file__)
        .with_name("trace.html")
        .read_text("utf8")
        .replace("@@DATA@@", data.replace("<", "\\u003c"))
    )


def build_asset(o, cmd):
    from core.genesis_evolver import hatch, clean
    from core.voice_command_brain import HATCH
    from zipfile import ZipFile
    from io import BytesIO

    with Run(
        o.lake, "Micro-tools" if cmd.action == "New tool" else "Content", cmd.action
    ) as run:
        with run.step(1, "Select asset kind") as step:
            kind = HATCH[cmd.action]
            step.check(kind)
        with run.step(2, "Validate idea and length") as step:
            topic = clean(cmd.topic[: 180 if kind == "lead" else 300])
            step.check(topic)
        with run.step(3, "Build " + kind) as step:
            asset = hatch(kind, topic, o.rag)
            step.check(asset.content)
        with run.step(4, "Package repository export") as step:
            archive = asset.archive()
            step.check(archive.startswith(b"PK"))
        with run.step(5, "Reopen archive and compare contents") as step:
            with ZipFile(BytesIO(archive)) as z:
                step.check(z.read(asset.path).decode() == asset.content)
        with run.step(6, "Review export structure") as step:
            step.check(
                (kind == "shortcut" and json.loads(asset.content).get("title"))
                or "<title>" in asset.content.lower()
            )
    return asset


def review_tool(lake, slug):
    from core.tool_website_factory import TOOLS, render, DOCS

    with Run(lake, "Micro-tools", "Calculator · " + slug) as run:
        with run.step(1, "Select utility") as step:
            step.check(slug in TOOLS)
        with run.step(2, "Check localized labels") as step:
            step.check(len(TOOLS[slug][0].split("|")) == 4)
        with run.step(3, "Render browser calculator") as step:
            markup = render(slug)
            step.check("<script" in markup)
        with run.step(4, "Read packaged version") as step:
            page = (DOCS / "tools" / (slug + ".html")).read_text("utf8")
            step.check("<title>" in page)
        with run.step(5, "Compare generated file") as step:
            step.check(markup == page)
        with run.step(6, "Check optional AI privacy notice") as step:
            step.check("aiNotice" in page and "private" in page)
    return run.passed


def thesis_sample(o):
    """Trace the synthetic demonstration without recording uploaded clinical data."""
    from io import BytesIO
    from zipfile import ZipFile
    from agents import autonomous_biostats_scientist as bio

    with Run(o.lake, "Analysis", "Thesis report") as run:
        with run.step(1, "Select grouping and outcome variables") as step:
            variables = ("arm", "response")
            step.check(len(set(variables)) == 2)
        with run.step(2, "Load synthetic cohort") as step:
            sample = bio.sample()
            step.check(len(sample))
        with run.step(3, "Clean data and create audit log") as step:
            df, log = bio.clean(sample)
            step.check(set(variables).issubset(df.columns))
        with run.step(4, "Analyze independent groups") as step:
            info, _ = bio.analyze(df, *variables)
            step.check(0 < info["n"] <= len(df) and 0 <= info["p"] <= 1)
        with run.step(5, "Generate results and check complete cases") as step:
            word = bio.chapter(info, log, o.rag, o.lake)
            step.check(
                word.startswith(b"PK") and info["n"] + info["excluded"] == len(df)
            )
        with run.step(6, "Reopen document and verify embedded chart") as step:
            with ZipFile(BytesIO(word)) as z:
                step.check(
                    z.testzip() is None
                    and "word/document.xml" in z.namelist()
                    and any(name.startswith("word/media/") for name in z.namelist())
                )
    return info, word
