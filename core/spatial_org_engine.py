"""Interactive routing and an auditable structural critic. Scores do not assert factual accuracy."""

import hashlib
import json
import time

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


def evaluate(content):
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
    return sum(weight for weight, ok, _ in tests if ok), [
        label for _, ok, label in tests if not ok
    ]


def record(o, cmd, score, attempts, start):
    trace = [
        NODES[cmd.specialist],
        cmd.action,
        f"Structure {score}/100",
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
    for attempt in range(1, 4):
        result = await draft(o, cmd, feedback)
        score, feedback = evaluate(result)
        if score > best[0]:
            best = score, result
        if score >= 80:
            break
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
