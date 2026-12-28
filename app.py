import asyncio
import hmac
import math
import os
import time
import tomllib
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import plotly.graph_objects as go
import streamlit as st
from dotenv import dotenv_values

# Community Cloud may retain old package attributes during a hot deployment.
# Resolve the current submodules directly, including the view entry points.
import core.creator as creator
import core.guided as guided
import core.reading as reading
import core.performance as performance
import core.specialists as specialists
import core.spatial_org_engine as org
from agents.medvisual_cinema_studio import render as render_cinema
from agents.panels import render_clinical, render_media, render_ops, sales_desk
from core.agent_orchestrator import HybridRAG, Lakehouse, ManasOrchestrator
from core.config import Settings
from core.execution import WorkflowPaused
from core.genesis_evolver import daily_gate, missions, tiles
from core.laptop_export import kit_zip
from core.llm_router import LLMRouter
from core.tool_website_factory import BASE, TOOLS, embedded_ecg, inline_scores
from core.voice_command_brain import (
    CARDS,
    DECKS,
    HATCH,
    ROOT,
    SHORTCUTS,
    Command,
    route_command,
    conversation_reply,
)
from core.voice_ui import bridge
from creator_studio.hub import render_earning_command_hub
from pipelines.boot import install, refresh_public_feeds

state = st.session_state


@st.cache_resource
def resources() -> ManasOrchestrator:
    return ManasOrchestrator(HybridRAG(), Lakehouse())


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
    command_center(o)
    briefs = sorted((ROOT / "outputs/daily").glob("*_briefing.md"))
    if briefs:
        with st.expander("Latest scheduled briefing"):
            st.code(briefs[-1].read_text("utf8"), language=None, wrap_lines=True)
    with st.expander("Guided projects · sample data and export"):
        guided.start(o)
    with st.expander("Spreadsheet review · Try a client sample"):
        from core.sheet_review import panel

        panel()
    performance.board(o.lake)
    reading.custom(o)
    with st.expander("Find clients · ఎక్కడ పోస్ట్ చేయాలి?"):
        guided.clients()
    with st.expander("Tools and sources · external references"):
        guided.resources(o)
    with st.expander("India and the world · income and currency"):
        from core.world import world

        world()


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
        from pypdf.errors import PyPdfError

        try:
            st.success(f"{o.rag.ingest(file.name, file.getvalue(), domain)} new chunks")
        except (ValueError, PyPdfError, OSError):
            st.warning("Use a readable, unencrypted PDF or a valid UTF-8 document.")
    q = st.text_input("Search the vault", value=state.get("query", ""))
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


def feeds(o: ManasOrchestrator) -> None:
    rows, cached, stamp = refresh_public_feeds()
    if st.session_state.get("feed_stamp") != stamp:
        install(o.lake, rows)
        st.session_state.feed_stamp = stamp
        st.session_state.public_rows = rows
    state.feed_note = (
        f"Public feeds · {len(rows)} signals · refreshed every 30 minutes"
        + (" · Cached: " + ", ".join(cached) if cached else "")
    )


def dispatch(o, cmd):
    """All entry points converge here. Generated artifacts remain private until downloaded."""
    action = cmd.action
    if action in HATCH and not cmd.topic.strip():
        clear_answer()
        state.workspace = "Genesis"
        state.topic = {
            "New tool": "Project cost = hours × rate + fees",
            "New shortcut": "Six thinking hats for a study planner",
            "Lead page": "Study planner checklist",
        }[action]
        return
    topic = (cmd.topic or state.get("topic") or missions(o.lake)[0].topic).strip()
    cmd = Command(action, topic)
    if not (action == "Ask" and conversation_reply(topic, False)):
        state.topic = topic[:300]
    state.workspace = cmd.view
    state.action = action
    state.pop("sample_word", None)
    state.pop("asset", None)
    state.pop("answer", None)
    state.pop("score", None)
    if action in HATCH:
        start = time.monotonic()
        asset = org.build_asset(o, cmd)
        state.asset = asset
        state.answer = "Created " + asset.path + " · " + topic
        score, _ = org.evaluate(asset.content, topic)
        org.record(o, cmd, score, 1, start)
    elif action == "Ask":
        reply = conversation_reply(topic, not bool(o.router.providers()))
        if reply:
            state.answer = reply
            return
        result = asyncio.run(o.run(topic))
        state.answer = reading.clean_output(result.output)
        if result.tool in ("synthesis", "article"):
            state.score = result.score
        if result.tool == "synthesis" and result.score <= 20:
            state.answer = (
                (
                    "తగిన ఆధారం దొరకలేదు. ప్రశ్నను మరింత స్పష్టంగా అడగండి.\n"
                    if any("ఀ" <= c <= "౿" for c in topic)
                    else ""
                )
                + "I couldn’t match an answer to your question. Try a more specific topic or check your AI connection in Laptop & Settings."
            )
    elif action == "Knowledge vault":
        state.query = topic
    elif action == "Thesis report":
        start = time.monotonic()
        state.clinical_sample = True
        info, state.sample_word = org.thesis_sample(o)
        state.answer = f"Synthetic cohort · {info['test']} · n = {info['n']} · p = {info['p']:.5g}. Review assumptions in Thesis lab."
        org.record(o, cmd, 100 if state.sample_word.startswith(b"PK") else 0, 1, start)
    elif action in CARDS and action not in (
        "Laptop status",
        "Daily missions",
        "ECG practice",
    ):
        state.score, state.answer = asyncio.run(org.execute(o, cmd))
    if action == "ABG review":
        state.calculator = "abg"


def queue(action, topic=""):
    state.queued = Command(action, topic)


def run_tile(text):
    try:
        state.queued = route_command(text)
    except ValueError as exc:
        state.voice_alert = str(exc)


def answer_panel():
    if state.get("answer"):
        with st.container(border=True):
            st.caption(
                state.action
                + (
                    " · Topic and format match " + str(state.score) + "/100"
                    if "score" in state
                    else ""
                )
            )
            st.text(state.answer)
            if state.get("score", 100) <= 20:
                st.warning(
                    "Low relevance. This reply may miss your question. Please rephrase it or add a source."
                )
            elif state.get("score", 100) < 80:
                st.warning(
                    "Review the result and add stronger sources before using it."
                )
            if "asset" in state:
                asset = state.asset
                a, b = st.columns(2)
                a.download_button(
                    "Download " + Path(asset.path).name,
                    asset.content,
                    Path(asset.path).name,
                    on_click="ignore",
                )
                b.download_button(
                    "Export repository ZIP",
                    asset.archive(),
                    "genesis-export.zip",
                    on_click="ignore",
                )
                if asset.path.startswith("docs/tools/"):
                    st.iframe(asset.content, height=470, alt="Calculator preview")
            elif state.action == "Thesis report":
                st.download_button(
                    "Download synthetic Results chapter",
                    state.sample_word,
                    "sample-results.docx",
                    on_click="ignore",
                )
            else:
                st.download_button(
                    "Save result", state.answer, "result.txt", on_click="ignore"
                )
            st.button("Dismiss", on_click=clear_answer)


def clear_answer():
    for key in ("answer", "score", "asset", "sample_word", "action"):
        state.pop(key, None)


def deck(o):
    st.subheader("100 shortcuts · ఒక్క క్లిక్")
    st.caption(
        "Run a tile with the current topic. Speak a command followed by your topic to change it."
    )
    topic = st.text_input(
        "Working topic", state.get("topic") or missions(o.lake)[0].topic, max_chars=300
    )
    chosen = (
        st.pills(
            "Choose a deck",
            DECKS,
            default=DECKS[0],
            key="deck",
            label_visibility="collapsed",
        )
        or DECKS[0]
    )
    cols = st.columns(3)
    for i, card in enumerate(c for c in SHORTCUTS if c["deck"] == chosen):
        cols[i % 3].button(
            f"{card['id']:02d}  {card['title']} · {card['aliases'][1]}",
            key=f"tile{card['id']}",
            on_click=queue,
            args=(card["title"], topic),
            width="stretch",
            help=card["prompt"].replace("{topic}", topic),
        )


def gate_card(o):
    day = datetime.now(ZoneInfo("Asia/Kolkata")).date()
    with st.container(border=True):
        st.markdown("**Daily Sunk-Cost & Comfort-Trap Gate**")
        st.caption(
            f"{day} IST · Would I choose this again today? Am I avoiding a useful test by repeating easy work?"
        )
        selected = ""
        for col, name in zip(st.columns(3), ["Continue", "Change course", "Stop"]):
            if col.button(name, key="gate_" + name, width="stretch"):
                selected = name
        choice, advice = daily_gate(o.rag, day, selected)
        if choice:
            st.caption(choice + " · " + advice)


def media(o):
    render_cinema(
        state.get("topic", "") if state.get("action") == "Medical cinema" else "",
        o.lake,
    )
    render_media(state.get("topic", ""), o)


def genesis(o):
    gate_card(o)
    st.caption(
        "Say “New tool project cost equals hours times rate plus fees” or “కొత్త షార్ట్‌కట్” followed by your idea."
    )
    idea = st.text_input("Idea or formula", state.get("topic", ""), max_chars=300)
    st.caption(
        "Use up to eight named inputs with + − × ÷. A title alone selects a matching formula or quantity × unit value. Check the displayed equation before use."
    )
    for col, action in zip(st.columns(3), HATCH):
        col.button(action, on_click=queue, args=(action, idea), width="stretch")
    specialists.resources()
    st.subheader("Saved shortcuts")
    for tile in tiles(o.rag):
        st.button(
            tile["title"],
            key="saved" + tile["id"],
            on_click=run_tile,
            args=(tile["title"],),
        )
    st.caption(
        "Owner tiles persist in SQLite. Export demo tiles before leaving this session."
    )


def command_center(o):
    st.caption(state.feed_note)
    left, right = st.columns([1.05, 1], gap="large")
    with left:
        performance.trace(o.lake)
        st.subheader("Agent map")
        st.caption(
            "Click a node to open its workspace. Scores check structure, not factual accuracy."
        )
        status, events = org.events(o.lake)
        selected = st.plotly_chart(
            org.chart(status),
            key="agents" + str(state.get("chart_id", 0)),
            on_select="rerun",
            selection_mode="points",
            config={"displayModeBar": False},
        )
        if selected.selection.points:
            idx = selected.selection.points[-1].get("customdata")
            if isinstance(idx, int) and 0 <= idx < 6:
                state.chart_id = state.get("chart_id", 0) + 1
                state.next_view = org.DESTINATIONS[idx]
                st.rerun()
        st.caption("Activity · latest 18 runs")
        with st.container(height=120):
            for row in events or [
                "Listening for your first command · 6 specialists ready"
            ]:
                st.text(row)
        gate_card(o)
    with right:
        st.subheader("Today’s missions")
        st.caption("Approve to generate a draft. Nothing is posted or sent.")
        for i, m in enumerate(
            missions(o.lake, datetime.now(ZoneInfo("Asia/Kolkata")).date())
        ):
            with st.container(border=True):
                st.markdown("**" + m.title + "**")
                st.text(m.topic)
                st.caption(m.reason)
                a, b = st.columns([2, 1])
                a.button(
                    "Approve & Execute",
                    key=f"approve{i}",
                    on_click=queue,
                    args=(m.command, m.topic),
                    width="stretch",
                )
                b.link_button("Source ↗", m.source, width="stretch")


def use_session_key(provider):
    secret = state.pop("pending_key", "").strip()
    if (
        not secret
        or not secret.isascii()
        or any(c.isspace() or c == "," for c in secret)
    ):
        state.voice_alert = "Paste a single API key without spaces."
        return
    state.provider_keys = {**state.get("provider_keys", {}), provider: secret}
    state.pop("session_engine", None)


def forget_keys():
    for name in ("provider_keys", "pending_key", "session_engine"):
        state.pop(name, None)


def session_engine(base):
    # Owner resources can be shared. Never mutate a cached router with a visitor's credentials.
    if not state.get("provider_keys"):
        return base
    if "session_engine" not in state or state.session_engine.lake is not base.lake:
        cfg = Settings(**{k: "" for k in Settings.model_fields})
        for name, key in state.provider_keys.items():
            setattr(cfg, name.upper() + "_API_KEY", key)
        state.session_engine = ManasOrchestrator(
            base.rag, base.lake, LLMRouter(base.lake, cfg)
        )
    return state.session_engine


def laptop(o):
    left, right = st.columns(2, gap="large")
    with left:
        st.subheader("Windows voice control")
        st.write(
            "Stop the old kit. Extract the ZIP and double-click START_VOICE_LAPTOP.bat. In the pad, choose Test Mic and check the level."
        )
        st.download_button(
            "Windows Laptop Kit ZIP",
            kit_zip(),
            "manas-laptop-kit.zip",
            "application/zip",
            on_click="ignore",
            width="stretch",
            icon=":material/download:",
        )
        st.caption(
            "The Windows pad opens at http://localhost:8765. Installing this Streamlit page only creates a web shortcut."
        )
        st.caption(
            "Windows Whisper needs its own Groq key in the pad. The web session never forwards your key to the laptop."
        )
    with right:
        st.subheader("AI connection")
        provider = st.radio("Provider", ["Gemini", "Groq"], horizontal=True)
        with st.form("provider-key", clear_on_submit=True):
            st.text_input(
                "Add Free Gemini or Groq API Key",
                type="password",
                key="pending_key",
                max_chars=512,
            )
            st.form_submit_button(
                "Use for this session",
                on_click=use_session_key,
                args=(provider,),
                type="primary",
            )
        if state.get("provider_keys"):
            st.caption(
                "Configured for this session · "
                + ", ".join(state.provider_keys)
                + ". The next AI request tests the key."
            )
            st.button("Forget session keys", on_click=forget_keys)
        st.caption(
            "Keys stay in this server session. AI requests send prompts and matching excerpts to the selected providers. Avoid sensitive data. Free tiers have limits."
        )
        st.markdown(
            "[Get a Gemini key ↗](https://aistudio.google.com/apikey) · [Get a Groq key ↗](https://console.groq.com/keys)"
        )
    with st.expander("Recording upload and recent requests"):
        recording(o)


def recording(engine):
    st.caption(
        "Browser speech may use an online recognition service. Avoid sensitive material. Uploaded audio goes to Groq only when you select Transcribe."
    )
    if engine.router.cfg.GROQ_API_KEYS or engine.router.cfg.GROQ_API_KEY:
        audio = st.file_uploader(
            "Speech recording",
            type=["wav", "mp3", "m4a", "ogg", "webm", "flac", "mp4"],
        )
        lang = st.radio("Recording language", ["te", "en"], horizontal=True)
        if st.button("Transcribe & run", disabled=not audio):
            try:
                run_tile(
                    asyncio.run(
                        engine.router.transcribe(
                            audio.getvalue(),
                            Path(audio.name).suffix[1:].lower(),
                            lang,
                        )
                    )
                )
                st.rerun()
            except ValueError as exc:
                st.warning(str(exc))
    else:
        st.caption("Add a Groq key above to transcribe recordings.")
    for row in engine.lake.query(
        "SELECT provider,status,round(latency_ms) FROM telemetry ORDER BY created_at DESC LIMIT 8"
    ):
        st.text(f"{row[0]} · {row[1]} · {row[2]:.0f} ms")


def tools(o):
    slug = (
        st.pills(
            "Calculator",
            list(TOOLS),
            format_func=lambda k: TOOLS[k][0].split("|")[0],
            default="abg",
            key="calculator",
        )
        or "abg"
    )
    if o.lake.paused("Micro-tools", "Calculator · " + slug):
        st.info("Paused · resume from the Command center.")
        return
    if st.button("Verify and track this calculator"):
        if org.review_tool(o.lake, slug):
            st.success(
                "Packaged file and language labels verified. Calculations stay in your browser."
            )
        else:
            st.warning("Review file integrity before use.")
    embed(f"tools/{slug}.html", 850)


def embed(path, height):
    st.link_button("Open full screen ↗", BASE + path)
    st.iframe(
        embedded_ecg()
        if path == "ecg.html"
        else inline_scores((ROOT / "docs" / path).read_text("utf8")).replace(
            'href="../ai.html#', 'href="' + BASE + "ai.html#"
        ),
        height=height,
        alt=path,
    )


def authenticate():
    password = os.getenv("MANAS_OWNER_PASSWORD", "")
    local = Path(".streamlit/secrets.toml")
    if not password and local.exists():
        password = str(
            tomllib.loads(local.read_text("utf8")).get("MANAS_OWNER_PASSWORD", "")
        )
    password = password or dotenv_values(".env", interpolate=False).get(
        "MANAS_OWNER_PASSWORD"
    )
    if password:
        key = st.text_input("Owner password", type="password")
        if not hmac.compare_digest(key.encode(), password.encode()):
            st.info(
                "Owner access required. Use your password manager or the mouse pad."
            )
            bridge("")
            return None
        return resources()
    if "demo" not in state:
        lake = Lakehouse(":memory:")
        settings = Settings(**{k: "" for k in Settings.model_fields})
        state.demo = ManasOrchestrator(
            HybridRAG(":memory:"), lake, LLMRouter(lake, settings)
        )
    return state.demo


SECTIONS = ("Voice & Shortcuts", "Medical Labs", "Study & Thesis", "Laptop & Settings")
LABS = {
    "Heart & ECG": "3D ECG",
    "X-ray lab": "X-Ray Lab",
    "NEET PG": "NEET PG Planner",
    "Shorts factory": "Shorts Studio",
}
STUDY = {"Thesis lab": "Thesis CSV/DOCX Lab", "Knowledge vault": "MBBS Vault"}
ADVANCED = {
    "Sales desk": "Sales Desk",
    "Specialists": "129 Specialists",
    "Genesis": "Genesis",
    "Online services & ops": "Ops",
    "Command center": "Activity & projects",
    "Micro tools": "Micro tools",
    "Creator Studio": "Creator Studio",
    "Video editor": "Video editor",
}


def navigate(view):
    clear_answer()
    state.workspace = view


def switch_section():
    navigate({SECTIONS[3]: "Laptop"}.get(state.section, "Start"))
    state.advanced = False


def buttons(options):
    columns = st.columns(min(len(options), 4))
    for i, (view, label) in enumerate(options.items()):
        columns[i % len(columns)].button(
            label, key="open_" + view, on_click=navigate, args=(view,), width="stretch"
        )


def main():
    st.set_page_config(
        page_title="MANAS-CIEL · Voice & Shortcuts", layout="wide", page_icon="◈"
    )
    st.markdown(
        """<style>
    .stMainBlockContainer{max-width:1150px;padding-top:3.7rem}
    .mc-brand{display:flex;align-items:center;justify-content:space-between;gap:12px;color:#f6f8fc}
    .mc-brand b{font:700 17px/1.3 system-ui;letter-spacing:.06em}.mc-brand span{color:#8aebcb}
    .mc-brand small{font:500 13px/1.35 system-ui;color:#b4c4d5;text-align:right}
    .st-key-section [role=tablist]{gap:clamp(1rem,4vw,3rem);margin-bottom:12px}
    .st-key-section [role=tab]{min-height:48px}.st-key-section [role=tab] p{font-size:1rem;font-weight:600}
    @media(max-width:660px){.st-key-section [role=tablist]{display:grid;grid-template-columns:1fr 1fr;gap:3px}
    .st-key-section [role=tab]{justify-content:center;min-height:40px}.st-key-section [role=tab] p{font-size:14px}
    .st-key-section [role=tab][aria-selected=true]{background:#16313b;border-radius:8px}
    .st-key-section [data-baseweb=tab-highlight]{display:none}.mc-brand small{font-size:11px}}
    [data-testid=stMetric]{background:#101d2d;color:#eaf5fa;padding:12px;border-top:2px solid #43c7ac;border-radius:10px}
    [data-testid=stMetric] *{color:#eaf5fa!important}
    [data-testid=stMetricValue]{font-size:1.32rem} .stButton button,.stDownloadButton button{min-height:44px}
    h1{font-size:1.8rem!important;letter-spacing:-.04em} h3{font-size:1.22rem!important}
    </style>""",
        unsafe_allow_html=True,
    )
    engine = authenticate()
    if not engine:
        return
    engine = session_engine(engine)
    if "voice_alert" in state:
        st.warning(state.pop("voice_alert"))
    # Public links may select a tile but never execute a tool or contact a provider.
    tile_id = st.query_params.get("tile", "")
    if (
        tile_id
        and tile_id != state.get("seen_tile")
        and tile_id in {str(c["id"]) for c in SHORTCUTS}
    ):
        state.seen_tile = tile_id
        state.workspace = "Voice shortcuts"
        state.deck = SHORTCUTS[int(tile_id) - 1]["deck"]
    if "queued" in state:
        try:
            with st.spinner("Working · సిద్ధం చేస్తున్నాం…"):
                dispatch(engine, state.pop("queued"))
                if state.workspace == "Command center" and state.action not in (
                    "Command center",
                    "Daily missions",
                ):
                    state.workspace = "Start"
        except ValueError as err:
            st.warning(str(err))
    if "next_view" in state:
        state.workspace = state.pop("next_view")
    views = {
        "Command center": home,
        "Voice shortcuts": deck,
        "Heart & ECG": lambda _: embed("ecg.html", 1130),
        "Micro tools": tools,
        "Sales desk": sales_desk,
        "Thesis lab": lambda o: render_clinical(state.get("topic", ""), o),
        "Shorts factory": media,
        "Online services & ops": lambda o: render_ops(state.get("topic", ""), o),
        "Genesis": genesis,
        "Knowledge vault": vault,
        "Laptop": laptop,
        "Specialists": specialists.screen,
        "X-ray lab": lambda _: embed("xray.html", 1150),
        "NEET PG": lambda _: embed("neet_pg.html", 1180),
        "Creator Studio": lambda _: render_earning_command_hub(),
        "Video editor": lambda _: creator.studio(),
    }
    # A public route may select a workspace once. It cannot execute or approve anything.
    route = st.query_params.get("view", "")
    links = {
        "sales": "Sales desk",
        "specialists": "Specialists",
        "media": "Shorts factory",
        "trace": "Command center",
    }
    if route in links and state.get("opened_view") != route and not tile_id:
        state.workspace = links[route]
        state.opened_view = route
    view = state.get("workspace", "Start")
    if view in LABS:
        state.section = SECTIONS[1]
    elif view in STUDY:
        state.section = SECTIONS[2]
    elif view == "Laptop":
        state.section = SECTIONS[3]
    elif view == "Voice shortcuts":
        state.section = SECTIONS[0]
    elif view in ADVANCED and state.get("active_view") != view:
        state.advanced = True
    elif state.get("answer") and view == "Start":
        state.section = SECTIONS[0]
    if state.get("active_view") in ADVANCED and view not in ADVANCED:
        state.advanced = False
    state.active_view = view
    ready, total = engine.router.availability()
    label = (
        ("AI configured" if ready else "AI temporarily unavailable")
        if total
        else "Offline · No AI key"
    )
    st.html(
        f'<div class="mc-brand"><b><span>◈</span> MANAS-CIEL</b><small>{label}</small></div>'
    )
    tabs = st.tabs(SECTIONS, key="section", on_change=switch_section)
    try:
        if tabs[0].open:
            with tabs[0]:
                spoken = bridge(state.get("answer", ""))
                if spoken:
                    run_tile(spoken)
                    st.rerun()
                if view not in ADVANCED:
                    answer_panel()
                st.markdown("**Quick shortcuts**")
                for col, action in zip(
                    st.columns(4),
                    (
                        "Voice shortcuts",
                        "Six thinking hats",
                        "Recall cards",
                        "Give me hooks",
                    ),
                ):
                    col.button(
                        "All 100 shortcuts" if action == "Voice shortcuts" else action,
                        on_click=queue,
                        args=(action,),
                        width="stretch",
                        key="fast" + action,
                    )
                if view == "Voice shortcuts":
                    deck(engine)
        for tab, options in zip(tabs[1:3], (LABS, STUDY)):
            if tab.open:
                with tab:
                    buttons(options)
                    if view in options:
                        if view == "Shorts factory" and "feed_stamp" not in state:
                            feeds(engine)
                        answer_panel()
                        views[view](engine)
        if tabs[3].open:
            with tabs[3]:
                laptop(engine)
        with st.expander(
            "Advanced Tools", key="advanced", on_change="rerun"
        ) as advanced:
            buttons(ADVANCED)
            if advanced.open and view in ADVANCED:
                if view == "Command center" or "feed_stamp" not in state:
                    feeds(engine)
                st.subheader(ADVANCED[view])
                answer_panel()
                if view == "Command center":
                    st.button("New tool", on_click=queue, args=("New tool",))
                views[view](engine)
    except WorkflowPaused as err:
        st.warning(str(err))


if __name__ == "__main__":
    main()
