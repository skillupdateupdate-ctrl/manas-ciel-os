import asyncio
import io
import math
import zipfile
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from agents import autonomous_biostats_scientist as bio
from agents import ops_and_defensive_swarm as ops
from agents.viral_media_swarm import (
    PROFILES,
    HookScorer,
    ViralMediaSwarm,
    bilingual_hooks,
)
from core import guided
from core.agent_orchestrator import HybridRAG, Lakehouse, ManasOrchestrator
from core.config import bounded
from pipelines.boot import install, refresh_public_feeds


@st.cache_resource
def resources() -> ManasOrchestrator:
    return ManasOrchestrator(HybridRAG(), Lakehouse())


@st.cache_data(max_entries=2, ttl=300)
def transform(data: bytes, name: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    return bio.clean(bio.read(data, name) if data else bio.sample())


def home(o: ManasOrchestrator) -> None:
    db = o.lake
    values = db.query(
        "SELECT (SELECT count(*) FROM etl_signals),(SELECT round(avg(score),1) FROM agent_runs),(SELECT coalesce(sum(net_inr),0) FROM online_revenue)"
    )[0]
    last = db.query(
        "SELECT provider,status FROM telemetry ORDER BY created_at DESC LIMIT 1"
    )
    health = (
        " · ".join(last[0])
        if last
        else ("Ready" if o.router.providers() else "Offline")
    )
    for col, label, v in zip(
        st.columns(5),
        ["Knowledge chunks", "ETL signals", "Avg critic", "Last route", "Online net"],
        [
            o.rag.count(),
            values[0],
            values[1] if values[1] is not None else "—",
            health,
            f"₹{values[2]}",
        ],
    ):
        col.metric(label, v)
    briefs = sorted(Path("outputs/daily").glob("*_briefing.md"))
    if briefs:
        with st.expander("Latest scheduled briefing"):
            st.code(briefs[-1].read_text("utf8"), language=None, wrap_lines=True)
    guided.start(o)
    with st.expander("Find clients · ఎక్కడ పోస్ట్ చేయాలి?"):
        guided.clients()
    with st.expander("Tools and sources · external references"):
        guided.resources(o)
    with st.expander("India and the world · income and currency"):
        from core.world import world

        world()
    st.subheader("Custom goal")
    with st.form("goal"):
        goal = st.text_area(
            "Objective",
            max_chars=4000,
            placeholder="Ask a question about your indexed notes",
        )
        submit = st.form_submit_button("Execute goal", type="primary")
    if submit:
        with st.status("Execution trace", expanded=True):
            state = asyncio.run(o.run(goal, st.text))
        if state.score < 80:
            st.warning("Below quality threshold. Review required.")
        st.code(state.output, language=None, wrap_lines=True)
        st.download_button(
            "Download run", state.model_dump_json(indent=2), "result.json"
        )


def vault(o: ManasOrchestrator) -> None:
    from core.hybrid_rag import DECK

    guided.catalog(o)
    with st.expander("MBBS · 15 active-recall cards", expanded=False):
        subject = st.radio(
            "Subject", list(dict.fromkeys(c.subject for c in DECK)), horizontal=True
        )
        cards = [c for c in DECK if c.subject == subject]
        index = st.select_slider("Card", range(1, len(cards) + 1))
        card = cards[index - 1]
        st.subheader(card.question)
        if st.button("Reveal answer"):
            st.success(card.answer)
            st.link_button("Check source", card.source)
    file = st.file_uploader("Index document", type=["pdf", "md", "txt", "json"])
    domain = st.text_input("Domain", "Notes")
    if st.button("Index", type="primary") and file:
        st.success(f"{o.rag.ingest(file.name, file.getvalue(), domain)} new chunks")
    q = st.text_input("Search the vault")
    if q:
        st.dataframe(
            [
                dict(
                    source=c.source_id,
                    chunk=c.chunk_index,
                    BM25=a,
                    TFIDF=b,
                    RRF=c.rrf_score,
                    excerpt=c.excerpt,
                )
                for c, a, b in o.rag.ranks(q)[:25]
            ]
        )
    with o.rag.lock:
        edges = o.rag.db.execute("select * from edges limit 60").fetchall()
    if edges:
        nodes = list(dict.fromkeys(v for a, _, b in edges for v in (a, b)))
        pos = {
            n: (
                math.cos(i * math.tau / len(nodes)),
                math.sin(i * math.tau / len(nodes)),
            )
            for i, n in enumerate(nodes)
        }
        fig = go.Figure()
        for a, r, b in edges:
            x, y = zip(pos[a], pos[b])
            fig.add_scatter(x=x, y=y, mode="lines", line_color="#10b981", name=r)
        x, y = zip(*pos.values())
        fig.add_scatter(
            x=x, y=y, text=nodes, mode="markers+text", textposition="top center"
        )
        fig.update_layout(showlegend=False, xaxis_visible=False, yaxis_visible=False)
        st.plotly_chart(fig)


def lab(o: ManasOrchestrator) -> None:
    st.warning("De-identified research only. Verify design and assumptions before use.")
    with st.expander("Night duty · educational reference only"):
        st.caption(
            "Verify with qualified staff and local protocol. Never program a pump from this output."
        )
        raw = st.text_input("pH, PaCO₂ (mmHg), HCO₃, Na, Cl (mmol/L), albumin (g/dL)")
        if st.button("Verify ABG"):
            st.json(bio.abg(*map(float, raw.split(","))))
        pump = st.text_input("Ordered mcg/kg/min, weight kg, total mg, final mL")
        if st.button("Verify arithmetic"):
            st.text(f"{bio.pump(*map(float, pump.split(','))):.6g} mL/h")
    with st.expander("Cochran precision and one-proportion power"):
        values = st.text_input(
            "Expected fraction, margin, attrition, power, alternative",
            "0.5,0.05,0.1,0.8,0.6",
        )
        if st.button("Estimate sample size"):
            st.json(bio.cochran(*map(float, values.split(","))))
    file = st.file_uploader("CSV or Excel", type=["csv", "xlsx", "xls"])
    if st.button("Load sample dirty hospital data"):
        st.session_state.sample = True
    if not file and not st.session_state.get("sample"):
        return
    if file and not file.size:
        raise ValueError("Empty upload")
    df, audit = transform(file.getvalue() if file else b"", file.name if file else "")
    st.dataframe(df.head(100))
    with st.expander(f"Hygiene report · {len(audit)} events"):
        st.dataframe(audit.head(200))
        st.download_button(
            "Download audit", audit.to_json(orient="records"), "audit.json"
        )
    x = st.selectbox("Group or predictor", list(df))
    y = st.selectbox("Outcome", list(df), index=len(df.columns) - 1)
    baseline = st.multiselect(
        "Baseline fields · exclude identifiers and outcomes",
        list(df),
        default=bio.demographics(df),
    )
    topic = st.text_input("Reference search topic")
    if st.button("Analyze and compile", type="primary"):
        info, fig = bio.analyze(df, x, y)
        st.json(info)
        st.plotly_chart(fig)
        st.download_button(
            "Download results chapter",
            bio.chapter(info, audit, o.rag, o.lake, topic, baseline),
            "results.docx",
        )


def feeds(o: ManasOrchestrator) -> None:
    rows, cached, stamp = refresh_public_feeds()
    if st.session_state.get("feed_stamp") != stamp:
        install(o.lake, rows)
        st.session_state.feed_stamp = stamp
        st.session_state.public_rows = rows
    if not rows:
        st.caption("Public feeds unavailable. Local tools still work.")
    else:
        st.caption(
            f"Public feed snapshot · {len(rows)} records · 30-minute refresh"
            + (" · Last good data: " + ", ".join(cached) if cached else "")
        )


def media(o: ManasOrchestrator) -> None:
    if st.button("Refresh public feeds"):
        refresh_public_feeds.clear()
        st.rerun()
    rows = o.lake.query(
        "select title from etl_signals order by created_at desc, velocity desc limit 60"
    )
    pick = st.selectbox("Today's signals", ["Custom topic"] + [r[0] for r in rows])
    title = st.text_input("Short topic") if pick == "Custom topic" else pick
    lang = st.radio(
        "Language",
        ["te_en", "English", "Telugu", "Tanglish"],
        format_func=lambda v: "తెలుగు + English" if v == "te_en" else v,
        horizontal=True,
    )
    profile = st.selectbox(
        "Voice profile", list(PROFILES), format_func=lambda key: PROFILES[key][0]
    )
    st.caption(PROFILES[profile][1])
    if title:
        if lang == "te_en":
            for hook in bilingual_hooks(title):
                st.write(hook)
        else:
            st.dataframe(HookScorer().hooks(title))
    if st.button("Build short", type="primary"):
        if not title.strip():
            st.warning("Enter a topic first.")
            return
        for kind, headline, source, body, _ in st.session_state.get("public_rows", []):
            if title == headline:
                o.rag.ingest(source, (headline + "\n" + body).encode(), kind)
        pack = asyncio.run(
            ViralMediaSwarm(o.rag, o.lake, o.router).build(
                title, lang=lang, profile=profile
            )
        )
        st.session_state.captions = "\n".join(
            line.split("] ", 1)[-1] for line in pack["script"].splitlines()
        )
        st.session_state.last_pack = pack
    if "last_pack" in st.session_state:
        pack = st.session_state.last_pack
        st.caption("Last built script · build again after changing the topic.")
        st.text(f"{pack['seconds']}s timeline · {pack['speech_seconds']}s at 150 WPM")
        st.code(pack["script"], wrap_lines=True)
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            for name, key in [
                ("captions.srt", "srt"),
                ("prompts.txt", "prompts"),
                ("assemble.sh", "bash"),
                ("script.txt", "script"),
                ("voice.txt", "voice"),
            ]:
                z.writestr(name, pack[key])
            z.writestr("sources.txt", "\n".join(pack["sources"]))
        st.download_button("Download production pack", buf.getvalue(), "short.zip")

    from core.studio import editor

    editor()


def operations(o: ManasOrchestrator) -> None:
    engine = ops.OnlineEmpireOps(o.lake)
    service = st.selectbox("Service", list(ops.SERVICES))
    issuer = st.text_input("Provider", "MANAS-CIEL")
    client = st.text_input("Client or prospect")
    with st.expander("Proposals and invoices", expanded=True):
        kind = st.radio("Document", ["Proposal", "Invoice"], horizontal=True)
        ref = st.text_input("Reference")
        currency = st.radio("Currency", ["INR", "USD"], horizontal=True)
        quantity = st.number_input("Units", min_value=1)
        price = st.number_input("Unit price", min_value=0.0)
        issued = st.date_input("Issued on")
        due = st.date_input(
            "Due or valid through", value=date.today() + timedelta(days=14)
        )
        terms = st.text_area("Scope, milestones and payment terms")
        st.caption(
            "Commercial draft. Check taxes, identifiers and required terms before sending."
        )
        if (
            client.strip()
            and ref.strip()
            and issuer.strip()
            and price > 0
            and due >= issued
        ):
            files = engine.compile_document(
                kind,
                service,
                issuer,
                client,
                ref,
                currency,
                quantity,
                str(price),
                issued,
                due,
                terms,
            )
            for col, (ext, data) in zip(st.columns(3), files.items()):
                col.download_button(
                    "Download " + ext.upper(),
                    data,
                    kind + "." + ext,
                    {
                        "md": "text/markdown",
                        "html": "text/html",
                        "pdf": "application/pdf",
                    }[ext],
                )
    with st.expander("Payout estimate and online ledger"):
        platform = st.selectbox("Platform", list(ops.FEES))
        unit, p, f = ops.FEES[platform]
        gross = st.number_input("Gross " + unit, min_value=0.0)
        fx = st.number_input(
            "INR per USD · enter verified rate", min_value=0.0, format="%.6f"
        )
        pct = st.number_input(
            "Platform and processing %", 0.0, 100.0, float(p), key=platform + "rate"
        )
        fixed = st.number_input(
            "Fixed fee " + unit, min_value=0.0, value=float(f), key=platform + "fixed"
        )
        costs = st.number_input("Other direct costs " + unit, min_value=0.0)
        tax = st.number_input("Tax on fees %", 0.0, 100.0)
        spread = (
            st.number_input("Additional FX deduction %", 0.0, 99.99)
            if unit == "USD"
            else 0.0
        )
        st.caption(
            "Editable estimates. Use zero FX deduction when the settlement rate includes it. No payment is processed."
        )
        tx = st.text_input("Unique receipt ID")
        product = st.checkbox("Digital product")
        if gross and fx:
            entry = engine.payout(
                platform, *map(str, [gross, fx, pct, fixed, costs, tax, spread])
            )
            st.text(
                f"Fees {unit} {entry.fees} · Net INR {entry.net_inr} / USD {entry.net_usd}"
            )
            if st.button(
                "Record settled revenue", disabled=not (tx.strip() and client.strip())
            ):
                if engine.record(
                    tx, client, "Digital product" if product else service, entry
                ):
                    st.success("Recorded")
                else:
                    st.warning("Receipt already recorded")
        rows = o.lake.query("SELECT * FROM online_revenue ORDER BY created_at DESC")
        if rows:
            frame = pd.DataFrame(
                rows,
                columns=[
                    "Receipt",
                    "Client",
                    "Service",
                    "Platform",
                    "Currency",
                    "Gross",
                    "Fees",
                    "Costs",
                    "FX",
                    "INR",
                    "USD",
                    "Recorded",
                ],
            )
            st.dataframe(frame)
            st.download_button(
                "Export ledger JSON",
                frame.to_json(orient="records", date_format="iso"),
                "revenue.json",
            )
    with st.expander("Outreach and portfolio"):
        for channel, copy in engine.outreach(service, client, issuer).items():
            st.text(channel)
            st.code(copy, language=None, wrap_lines=True)
        contact = st.text_input(
            "Public inquiry email · optional", engine.public_config()["email"]
        )
        st.caption(
            "With an email address, the page opens an addressed draft. Otherwise it downloads a private brief."
        )
        st.download_button(
            "Download portfolio page",
            engine.landing(contact),
            "index.html",
            "text/html",
        )
    with st.expander("Defensive review · your own files"):
        file = st.file_uploader(
            "Decoded manifest, text or photo", type=["xml", "txt", "png", "jpg", "jpeg"]
        )
        vector = st.text_input(
            "CVSS 3.1 vector", "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H"
        )
        if st.button("Review"):
            findings = []
            if file:
                data = bounded(file.getvalue())
                if file.name.lower().endswith(".xml"):
                    findings = ops.manifest(data)
                elif file.name.lower().endswith(".txt"):
                    findings = ops.secrets(data.decode())
                else:
                    st.download_button("Clean image", ops.strip_exif(data), "clean.png")
            score, md, page = ops.audit(findings, vector)
            st.text(md)
            st.download_button("HTML", page, "review.html")
            st.download_button("Markdown", md, "review.md")
    with st.expander("India · procedural reference"):
        st.caption(
            "NI Act 138/142 · assumes valid presentation, service and continuing nonpayment. Confirm dates with counsel."
        )
        dates = [
            st.date_input(label)
            for label in [
                "Bank information received",
                "Notice dispatched",
                "Notice served",
            ]
        ]
        if st.button("Calculate ordinary dates"):
            st.json(ops.timeline(*dates))
        st.download_button("BNSS and CPC checklists", ops.CHECKLIST, "checklists.txt")


def main() -> None:
    st.set_page_config(page_title="MANAS-CIEL", layout="wide")
    st.markdown(
        "<style>div[data-testid=stMetric]{background:#111827;padding:14px;border-top:2px solid #10b981;border-radius:10px}div[data-testid=stMetricValue]{font-size:1.35rem}</style>",
        unsafe_allow_html=True,
    )
    st.sidebar.title("MANAS-CIEL")
    views = {
        "Command center": home,
        "Knowledge vault": vault,
        "Thesis lab": lab,
        "Shorts factory": media,
        "Online services & ops": operations,
    }
    view = st.sidebar.radio("Workspace", list(views), key="workspace")
    st.sidebar.caption(
        "Owner mode uses configured providers for objectives and retrieved context. Demo sessions run without model keys."
    )
    st.title(view)
    try:
        import hmac
        import os

        password = os.getenv("MANAS_OWNER_PASSWORD", "")
        if not password and Path(".streamlit/secrets.toml").exists():
            import tomllib

            password = str(
                tomllib.loads(Path(".streamlit/secrets.toml").read_text("utf8")).get(
                    "MANAS_OWNER_PASSWORD", ""
                )
            )
        if password:
            key = st.sidebar.text_input("Owner password", type="password")
            if not hmac.compare_digest(key.encode(), password.encode()):
                st.info("Enter the owner password to open this workspace.")
                return
            engine = resources()
        else:
            st.sidebar.caption(
                "Demo · isolated session. Export records before closing."
            )
            if "demo" not in st.session_state:
                from core.config import Settings
                from core.llm_router import LLMRouter

                lake = Lakehouse(":memory:")
                local = Settings(**{k: "" for k in Settings.model_fields})
                st.session_state.demo = ManasOrchestrator(
                    HybridRAG(":memory:"), lake, LLMRouter(lake, local)
                )
            engine = st.session_state.demo
        if view in ("Command center", "Shorts factory"):
            feeds(engine)
        views[view](engine)
    except Exception as err:
        st.error(
            f"Unable to complete ({type(err).__name__}). Check input format, data variation and configuration."
        )


if __name__ == "__main__":
    main()
