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
    if action in CARDS or cmd.topic:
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
        score, _ = org.evaluate(asset.content)
        org.record(o, cmd, score, 1, start)
    elif action == "Ask":
        result = asyncio.run(o.run(topic))
        state.answer = reading.clean_output(result.output)
        state.score = result.score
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
                    " · Structural check " + str(state.score) + "/100"
                    if "score" in state
                    else ""
                )
            )
            st.text(state.answer)
            if state.get("score", 100) < 80:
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
    for col, action in zip(
        st.columns(4),
        ("Voice shortcuts", "Six thinking hats", "4D chessboard", "New tool"),
    ):
        col.button(
            action, on_click=queue, args=(action,), width="stretch", key="fast" + action
        )
    for col, target in zip(
        st.columns(4), ("Sales desk", "Specialists", "X-ray lab", "NEET PG")
    ):
        col.button(target, on_click=queue, args=(target,), width="stretch")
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


def laptop(o):
    st.subheader("Windows · Owner Local Mode")
    st.write(
        "Extract the ZIP, then double-click START_VOICE_LAPTOP.bat. The voice pad runs on your Windows laptop. Check its status and task history there."
    )
    st.link_button("Open local voice pad ↗", "http://127.0.0.1:8765")
    st.caption(
        "A cloud session cannot inspect your desktop. Local dictation, clipboard and screenshots stay under the control of the installed kit."
    )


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
        else inline_scores((ROOT / "docs" / path).read_text("utf8"))
        .replace('href="../ai.html#', 'href="' + BASE + "ai.html#"),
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
        key = st.sidebar.text_input("Owner password", type="password")
        if not hmac.compare_digest(key.encode(), password.encode()):
            st.info(
                "Owner access required. Use your password manager or the mouse pad."
            )
            bridge("")
            return None
        st.sidebar.caption(
            "Owner workspace · prompts and retrieved material may be sent to configured providers."
        )
        return resources()
    st.sidebar.caption(
        "Isolated session · export drafts before leaving. Use de-identified or synthetic data."
    )
    if "demo" not in state:
        lake = Lakehouse(":memory:")
        settings = Settings(**{k: "" for k in Settings.model_fields})
        state.demo = ManasOrchestrator(
            HybridRAG(":memory:"), lake, LLMRouter(lake, settings)
        )
    return state.demo


def main():
    st.set_page_config(
        page_title="MANAS-CIEL · Genesis Apex 5.2", layout="wide", page_icon="◈"
    )
    st.markdown(
        """<style>
    .stMainBlockContainer{max-width:1370px;padding-top:3.5rem}
    [data-testid=stMetric]{background:#101d2d;color:#eaf5fa;padding:12px;border-top:2px solid #43c7ac;border-radius:10px}
    [data-testid=stMetric] *{color:#eaf5fa!important}
    [data-testid=stMetricValue]{font-size:1.32rem} .stButton button,.stDownloadButton button{min-height:44px}
    h1{font-size:1.8rem!important;letter-spacing:-.04em} h3{font-size:1.22rem!important}
    </style>""",
        unsafe_allow_html=True,
    )
    st.sidebar.title("◈ MANAS-CIEL")
    engine = authenticate()
    if not engine:
        return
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
    view = st.sidebar.radio(
        "Workspace", list(views), key="workspace", on_change=clear_answer
    )
    st.sidebar.link_button("Public hub ↗", BASE)
    brand, kit = st.columns([1.2, 1])
    brand.markdown(
        "**◈ &nbsp; MANAS-CIEL OS** &nbsp; / &nbsp; v5.2 &nbsp; · &nbsp; GENESIS APEX"
    )
    kit.download_button(
        "📥 Download Laptop Voice & Autopilot Kit (ZIP)",
        kit_zip(),
        "manas-laptop-kit.zip",
        "application/zip",
        on_click="ignore",
        width="stretch",
    )
    ready, total = engine.router.availability()
    label = f"{ready}/{total} online routes available" if total else "Keyless mode"
    st.progress(
        (ready + 1) / (total + 1),
        text=f"Quota Shield  ·  Local ready  ·  {label}  ·  Route availability",
    )
    spoken = bridge(state.get("answer", ""))
    if spoken:
        run_tile(spoken)
        st.rerun()
    with st.expander("Audio upload · Groq Whisper  /  activity log"):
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
            st.caption(
                "Audio upload needs Groq in the private owner workspace. The mouse deck runs locally."
            )
        for row in engine.lake.query(
            "SELECT provider,status,round(latency_ms) FROM telemetry ORDER BY created_at DESC LIMIT 8"
        ):
            st.text(f"{row[0]} · {row[1]} · {row[2]:.0f} ms")
    answer_panel()
    st.title(view)
    if view in ("Command center", "Shorts factory") or "feed_stamp" not in state:
        feeds(engine)
    try:
        views[view](engine)
    except WorkflowPaused as err:
        st.warning(str(err))


if __name__ == "__main__":
    main()
