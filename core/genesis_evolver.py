"""Local drafts and exports. A spoken idea is always data, never executable code."""

import ast
import hashlib
import html
import io
import json
import re
from dataclasses import dataclass
from datetime import date
from zipfile import ZIP_DEFLATED, ZipFile

from agents.viral_media_swarm import lead_page
from core.hybrid_rag import HybridRAG
from core.lakehouse import Lakehouse

REFERENCE = [
    (
        "Reference",
        "How to check blood pressure measurement technique",
        "https://www.cdc.gov/high-blood-pressure/measure/index.html",
        "Educational walkthrough",
        0,
    ),
    (
        "Reference",
        "Making web forms accessible without typing",
        "https://www.w3.org/WAI/tutorials/forms/",
        "Accessibility checklist",
        0,
    ),
    (
        "Reference",
        "Using a checklist for complete observational study reporting",
        "https://www.strobe-statement.org/checklists/",
        "Research checklist",
        0,
    ),
]


@dataclass(frozen=True)
class Mission:
    title: str
    topic: str
    source: str
    command: str
    reason: str


def missions(lake: Lakehouse, day: date | None = None) -> list[Mission]:
    rows = lake.query("""SELECT kind,title,source FROM etl_signals
        WHERE starts_with(source, 'https://') AND length(title) >= 15
        ORDER BY kind='Reference', starts_with(kind, 'Archive '), row_number() OVER (PARTITION BY kind ORDER BY created_at DESC,velocity DESC,title), velocity DESC, title LIMIT 30""")
    if not rows:
        rows = [row[:3] for row in REFERENCE]
    history = lake.query(
        "SELECT trace, score FROM agent_runs ORDER BY created_at DESC LIMIT 24"
    )
    options = [
        (
            "Pitch a captioned explainer",
            "Give me hooks",
            "Offer two opening lines for editorial review.",
        ),
        (
            "Prepare a one-page teaching asset",
            "Lead page",
            "Offer a shareable resource with a source check.",
        ),
        (
            "Scope a paid pilot",
            "Proposal",
            "Ask a prospective reviewer to choose a sample and delivery window.",
        ),
        (
            "Storyboard a product demo",
            "Storyboard",
            "Prepare a demo for a creator to review.",
        ),
        (
            "Audit the evidence",
            "Source audit",
            "Offer an annotated evidence checklist for an editor.",
        ),
    ]

    def rank(item):
        prior = [s for t, s in history if item[1].casefold() in t.casefold()]
        # Prefer underused formats. Put a verification task first after a weak run.
        if history and history[0][1] < 80 and item[1] == "Source audit":
            return -1
        return len(prior)

    result = []
    for i, (label, action, benefit) in enumerate(sorted(options, key=rank)[:3]):
        kind, signal, source = rows[
            (i + ((day or date.today()).toordinal() % min(3, len(rows)))) % len(rows)
        ]
        result.append(
            Mission(
                label,
                " ".join(signal.split())[:220],
                source,
                action,
                f"{kind} · {benefit} Based on {len(history)} recent runs.",
            )
        )
    return result


def daily_html(lake: Lakehouse, day: date) -> str:
    parts = [
        f'<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>MANAS · {day}</title><style>body{{background:#081320;color:#efefff;font:18px/1.6 system-ui;margin:6% auto;width:88%;max-width:800px}}article{{padding:20px;margin-bottom:16px;border:1px solid #275367;border-radius:16px}}a{{color:#62e9c6}}</style><h1>Daily missions · {day}</h1><p>Review the source before using a draft. No outreach has been sent.</p>'
    ]
    for m in missions(lake, day):
        parts.append(
            f'<article><h2>{m.title}</h2><p>{html.escape(m.topic)}</p><p>{m.reason}</p><a href="{html.escape(m.source, quote=True)}">Review source</a> · In the voice deck say “{m.command}”</article>'
        )
    return "".join(parts) + "</html>"


def save_tile(rag: HybridRAG, idea: str) -> dict:
    title = clean(idea)
    tile = dict(
        title=title,
        prompt="Complete this task — " + title,
        id=hashlib.sha256(title.encode()).hexdigest()[:16],
    )
    with rag.lock, rag.db:
        rag.db.execute(
            "CREATE TABLE IF NOT EXISTS shortcuts(id TEXT PRIMARY KEY, definition TEXT NOT NULL)"
        )
        rag.db.execute(
            "INSERT OR REPLACE INTO shortcuts VALUES(?,?)",
            (tile["id"], json.dumps(tile, ensure_ascii=False)),
        )
    return tile


def tiles(rag: HybridRAG) -> list[dict]:
    with rag.lock:
        if not rag.db.execute(
            "SELECT 1 FROM sqlite_master WHERE name='shortcuts'"
        ).fetchone():
            return []
        return [
            json.loads(r[0])
            for r in rag.db.execute(
                "SELECT definition FROM shortcuts ORDER BY rowid DESC LIMIT 100"
            )
        ]


def clean(idea: str) -> str:
    title = " ".join(idea.split())
    if not 1 <= len(title) <= 300:
        raise ValueError("Use a title or formula of up to 300 characters.")
    return title


def formula(idea: str) -> tuple[str, dict]:
    expr = re.split(r"\s*(?:=| equals | సమానం )\s*", idea.casefold(), maxsplit=1)
    if len(expr) == 1:
        for words, rule in [
            ("margin|profit|లాభం", "(revenue-cost)/revenue*100"),
            ("percent|conversion|శాతం", "part/total*100"),
            ("discount|తగ్గింపు", "price*(1-discount/100)"),
            ("distance|speed|వేగం", "distance/hours"),
            ("time|duration|సమయం", "minutes*repetitions/60"),
            ("budget|balance|మిగులు", "income-expenses"),
            ("average|సగటు", "total/count"),
            ("area|వైశాల్యం", "length*width"),
            ("cost|price|quote|ధర", "units*rate+expenses"),
        ]:
            if re.search(words, idea, re.IGNORECASE):
                return formula(idea + "=" + rule)
        return formula(idea + "=quantity*unit_value")
    raw = expr[1].translate(str.maketrans("−×÷", "-*/"))
    for phrase, symbol in [
        ("divided by", "/"),
        ("multiplied by", "*"),
        ("times", "*"),
        ("plus", "+"),
        ("minus", "-"),
        ("into", "*"),
        ("గుణించు", "*"),
        ("కూడిక", "+"),
        ("మైనస్", "-"),
        ("భాగించు", "/"),
    ]:
        raw = raw.replace(" " + phrase + " ", symbol)
    ops = {ast.Add: "+", ast.Sub: "-", ast.Mult: "*", ast.Div: "/"}
    labels = {}

    def encode(node):
        if isinstance(node, ast.Name):
            if node.id not in labels:
                labels[node.id] = len(labels)
            return ["v", labels[node.id]]
        if (
            isinstance(node, ast.Constant)
            and type(node.value) in (float, int)
            and abs(node.value) < 1e12
        ):
            return ["n", node.value]
        if isinstance(node, ast.BinOp) and type(node.op) in ops:
            return [ops[type(node.op)], encode(node.left), encode(node.right)]
        raise ValueError("Use named inputs and only + − × ÷ arithmetic.")

    try:
        tree = encode(ast.parse(raw.strip(), mode="eval").body)
    except (SyntaxError, RecursionError) as exc:
        raise ValueError(
            "Try saying Project cost equals hours times rate plus fees."
        ) from exc
    if not 1 <= len(labels) <= 8:
        raise ValueError("Include one to eight named inputs.")
    return raw, {"tree": tree, "labels": list(labels)}


def micro_tool(idea: str) -> str:
    idea = clean(idea)
    expr, plan = formula(idea)
    title = html.escape(re.split("=| equals | సమానం ", idea, flags=re.IGNORECASE)[0])
    return (
        """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>"""
        + title
        + """</title><style>
    body{margin:8vh auto;width:min(90%,580px);background:#081320;color:#f2faff;font:18px/1.6 system-ui;overflow-wrap:anywhere}label{display:block;margin:1em 0}button,input{font:inherit;background:#173243;color:white;border:1px solid #357166;padding:10px;border-radius:10px}input{width:40%;text-align:center}output{display:block;font-size:2rem;color:#6dfacf}button{cursor:pointer;min-width:48px}</style>
    <small>MANAS-CIEL / LOCAL CALCULATOR</small><h1>"""
        + title
        + """</h1><code>"""
        + html.escape(expr)
        + """</code><main></main><output aria-live="polite"></output><button onclick="print()">Print / PDF</button><script>
    const plan="""
        + json.dumps(plan)
        + """, fields=[];
    function calc(t){let [op,a,b]=t;if(op==='v')return fields[a].valueAsNumber;if(op==='n')return a;let x=calc(a),y=calc(b);if(op==='+')return x+y;if(op==='-')return x-y;if(op==='*')return x*y;return y?x/y:NaN}
    function render(){let n=calc(plan.tree);document.querySelector('output').textContent=Number.isFinite(n)?n.toLocaleString('en-IN',{maximumFractionDigits:6}):'Check inputs and divisors'}
    plan.labels.forEach(name=>{
      const row=document.createElement('div'),f=document.createElement('input'),label=document.createElement('label');
      label.textContent=name.replaceAll('_',' '); label.htmlFor=f.id='value'+fields.length;
      row.append(label);fields.push(f);f.type='number';f.step='any';f.value=1;f.oninput=render;
      for(const d of [-10,-1,1,10]){
        let b=document.createElement('button');b.textContent=d>0?'+'+d:d;
        b.onclick=()=>{f.value=Number((Number(f.value)+d).toFixed(8));render()};if(d===1)row.append(f);row.append(b)
      }
      const keys=document.createElement('details'),summary=document.createElement('summary');
      summary.textContent="Number pad";summary.style.cursor="pointer";keys.append(summary);
      let raw="";
      for(const key of [..."1234567890.","±","⌫","Clear"]){
        const b=document.createElement('button');b.textContent=key;
        b.onclick=()=>{if(key==="Clear")raw="";else if(key==="⌫")raw=raw.slice(0,-1);
          else if(key==="±")raw=raw.startsWith('-')?raw.slice(1):'-'+raw;
          else if(key!=='.'||!raw.includes('.'))raw+=key;
          summary.textContent="Number pad · "+raw;f.value=raw?Number.parseFloat(raw)||0:0;render()};
        keys.append(b)
      }
      row.append(keys);document.querySelector('main').append(row)
    });render()
    </script></html>"""
    )


@dataclass(frozen=True)
class Asset:
    path: str
    content: str

    def archive(self) -> bytes:
        blob = io.BytesIO()
        with ZipFile(blob, "w", ZIP_DEFLATED) as z:
            z.writestr(self.path, self.content)
        return blob.getvalue()


def hatch(kind: str, idea: str, rag: HybridRAG) -> Asset:
    title = clean(idea)
    name = hashlib.sha256(title.encode()).hexdigest()[:12]
    if kind == "shortcut":
        payload = json.dumps(save_tile(rag, title), ensure_ascii=False, indent=2)
        return Asset(f"data/tiles/{name}.json", payload)
    if kind == "tool":
        return Asset(f"docs/tools/{name}.html", micro_tool(title))
    if kind == "lead":
        return Asset(f"docs/lead-{name}.html", lead_page(title))
    raise ValueError("Choose tool, shortcut or lead.")


def daily_gate(rag: HybridRAG, day: date, choice: str = "") -> tuple[str, str]:
    """Keep a single editable decision per local day. Store no project details."""
    choices = {
        "Continue": "Ignore yesterday’s cost. Spend 20 minutes on one verifiable outcome, then compare it with your next best use of time.",
        "Change course": "Replace familiar polishing with one test that could disprove the idea. Ask a reviewer to repeat the task unaided.",
        "Stop": "Archive the draft. Give the next 20 minutes to a different mission with a clearer benefit.",
    }
    with rag.lock, rag.db:
        rag.db.execute(
            "CREATE TABLE IF NOT EXISTS decision_gate(day TEXT PRIMARY KEY,choice TEXT NOT NULL)"
        )
        if choice:
            if choice not in choices:
                raise ValueError("Unknown decision.")
            rag.db.execute(
                "INSERT OR REPLACE INTO decision_gate VALUES(?,?)",
                (day.isoformat(), choice),
            )
        row = rag.db.execute(
            "SELECT choice FROM decision_gate WHERE day=?", (day.isoformat(),)
        ).fetchone()
    return (row[0], choices[row[0]]) if row else ("", "")
