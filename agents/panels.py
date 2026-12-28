"""Click-first specialist panels. Uploaded data and working drafts stay in this session."""

import asyncio
import hashlib
import io
import json
import zipfile
from datetime import date, datetime, timedelta
from pathlib import Path
from xml.etree.ElementTree import ParseError
from zoneinfo import ZoneInfo

import pandas as pd
import streamlit as st
from openpyxl.utils.exceptions import InvalidFileException
from PIL import Image

from agents import autonomous_biostats_scientist as bio
from agents import ops_and_defensive_swarm as ops
from agents import viral_media_swarm as media
from agents.viral_media_swarm import (
    PROFILES,
    HookScorer,
    ViralMediaSwarm,
    bilingual_hooks,
)
from core import reading
from core.agent_orchestrator import HybridRAG, Lakehouse, ManasOrchestrator
from core.config import bounded
from creator_studio.hub import calculate_revenue_allocation
from pipelines.boot import refresh_public_feeds


def _engine(o: ManasOrchestrator | None) -> ManasOrchestrator:
    if o is not None:
        return o
    if "_panel_engine" not in st.session_state:
        st.session_state._panel_engine = ManasOrchestrator(
            HybridRAG(":memory:"), Lakehouse(":memory:")
        )
    return st.session_state._panel_engine


def _today() -> date:
    return datetime.now(ZoneInfo("Asia/Kolkata")).date()


def _reference() -> None:
    with st.expander("QTc, ABG & ICU reference · విద్య కోసం మాత్రమే"):
        st.caption(
            "For education only. These are mathematical examples. Confirm clinical decisions with qualified staff."
        )
        mode = st.radio("Reference", ["QTc", "Blood gas", "ICU"], horizontal=True)
        try:
            if mode == "QTc":
                st.caption(
                    "Use the same beat for QT and preceding RR. Bazett divides by √RR and Fridericia divides by ∛RR, with RR in seconds. Both depend on rate and rhythm."
                )
                c1, c2 = st.columns(2)
                qt = c1.number_input("QT · ms", 1, 2000, 380, 5)
                rr = c2.number_input("RR · ms", 1, 5000, 800, 10)
                values = bio.qtc(qt, rr)
            elif mode == "Blood gas":
                st.caption(
                    "Winter’s formula estimates expected PaCO₂ in primary metabolic acidosis as 1.5 × bicarbonate + 8 ± 2 mmHg."
                )
                c1, c2, c3 = st.columns(3)
                values = bio.abg(
                    c1.number_input("pH", 6.01, 7.99, 7.28, 0.01),
                    c2.number_input("PaCO₂ · mmHg", 1, 299, 28),
                    c3.number_input("HCO₃⁻ · mmol/L", 1, 99, 13),
                    c1.number_input("Na⁺ · mmol/L", 1, 249, 140),
                    c2.number_input("Cl⁻ · mmol/L", 1, 199, 104),
                    c3.number_input("Albumin · g/dL", 0.1, 9.9, 4.0, 0.1),
                )
            else:
                st.caption(
                    "At a regular resting pulse, estimate MAP as diastolic pressure plus one third of pulse pressure. P/F divides PaO₂ by the inspired oxygen fraction."
                )
                c1, c2 = st.columns(2)
                values = bio.icu_reference(
                    c1.number_input("Systolic · mmHg", 1, 399, 120),
                    c2.number_input("Diastolic · mmHg", 1, 399, 80),
                    c1.number_input("PaO₂ · mmHg", 1, 760, 80),
                    c2.number_input("FiO₂ · %", 21, 100, 40),
                )
            reading.show_fields(values)
        except ValueError as exc:
            st.warning(str(exc))


def _mcq(topic: str) -> None:
    with st.expander(
        "EdTech clinical vignette MCQ builder",
        expanded=st.session_state.get("action") == "Clinical vignette"
        or "mcq" in topic.casefold(),
    ):
        st.caption(
            "Synthetic educational cases. Have a subject expert verify the answer key before teaching."
        )
        default = next(
            (
                i
                for i, label in enumerate(bio.VIGNETTES)
                if label.casefold() in topic.casefold()
            ),
            0,
        )
        subject = st.selectbox("Subject", bio.VIGNETTES, index=default)
        variant = (
            st.slider(
                "Case number", 1, 100 if subject in ("ABG", "QTc", "ICU") else 2, 1
            )
            - 1
        )
        case = bio.vignette(subject, variant)
        if st.checkbox("Customize the vignette"):
            case["case"] = st.text_area(
                "Case and question", case["case"], max_chars=1200
            ).strip()
            columns = st.columns(2)
            case["options"] = [
                columns[i % 2]
                .text_input("Choice " + "ABCD"[i], choice, max_chars=200)
                .strip()
                for i, choice in enumerate(case["options"])
            ]
            case["answer"] = st.radio(
                "Correct choice",
                list("ABCD"),
                index="ABCD".index(case["answer"]),
                horizontal=True,
            )
            case["explanation"] = st.text_area(
                "Rationale and source", case["explanation"], max_chars=1200
            ).strip()
            if (
                not case["case"]
                or not case["explanation"]
                or not all(case["options"])
                or len({answer.casefold() for answer in case["options"]}) != 4
            ):
                st.warning(
                    "Complete the case, four distinct choices and rationale before exporting."
                )
                return
        st.text(case["case"])
        choices = [
            f"{letter}. {choice}" for letter, choice in zip("ABCD", case["options"])
        ]
        guess = st.radio(
            "Choose an answer", choices, index=None, key=f"case-{subject}-{variant}"
        )
        key = f"Answer {case['answer']} · {case['explanation']}"
        if guess:
            st.text(("Correct. " if guess[0] == case["answer"] else "Review. ") + key)
        pack = "\n\n".join([subject, case["case"], "\n".join(choices), key])
        st.download_button(
            "Download question & key",
            reading.word(pack),
            "clinical-vignette.docx",
            on_click="ignore",
        )


def _size() -> None:
    with st.expander(
        "Cochran sample size · proportion and precision",
        expanded=st.session_state.get("action") == "Sample size",
    ):
        c1, c2, c3 = st.columns(3)
        p = c1.slider("Prevalence · %", 1, 99, 50)
        margin = c2.slider("Margin · percentage points", 1, 25, 5)
        attrition = c3.slider("Expected loss · %", 0, 95, 0)
        args = {}
        if st.checkbox("Also estimate one-proportion power"):
            alt = c1.slider("Alternative prevalence · %", 1, 99, 60)
            power = c2.slider("Power · %", 51, 99, 80)
            if alt == p:
                st.warning("Choose a different alternative prevalence.")
            else:
                args = {"alternative": alt / 100, "power": power / 100}
        sizes = bio.cochran(p / 100, margin / 100, attrition / 100, **args)
        st.write(
            f"Recruit {sizes['precision_n']:,} for the specified precision at 95% confidence, assuming simple random sampling in a large population."
        )
        if args:
            st.write(
                f"The approximate two-sided power calculation gives {sizes['one_proportion_power_n']:,} participants at α = .05."
            )


def render_clinical(topic: str, o: ManasOrchestrator | None = None) -> None:
    st.subheader("Thesis biostatistics · పరిశోధన")
    st.caption(
        "This server receives uploads. Use authorized, de-identified data only. Review assumptions, units and outliers before interpreting any results."
    )
    _reference()
    _mcq(topic)
    _size()
    file = st.file_uploader(
        "CSV or Excel · up to 25 MiB", type=["csv", "xlsx", "xls"], key="clinical_file"
    )
    if st.button("Load sample dirty hospital data", type="primary"):
        st.session_state.clinical_sample = True
    if not file and not st.session_state.get("clinical_sample"):
        return
    if file:
        data, name = file.getvalue(), file.name
    else:
        st.caption(
            "Synthetic cohort · 120 observations with inconsistent units, missing values and deliberate outliers."
        )
        data, name = bio.sample().to_csv(index=False).encode(), "sample.csv"
        st.download_button(
            "Save sample dirty hospital data", data, name, on_click="ignore"
        )
    source = (hashlib.sha256(data).hexdigest(), Path(name).suffix.lower())
    if st.session_state.get("clinical_source") != source:
        try:
            df, events = bio.clean(bio.read(data, name))
        except (
            ValueError,
            OSError,
            zipfile.BadZipFile,
            KeyError,
            ParseError,
            InvalidFileException,
            IndexError,
            TypeError,
            EOFError,
        ):
            st.warning(
                "Unable to clean the data. Use a valid UTF-8 CSV or Excel file with consistent units and up to one million cells."
            )
            return
        st.session_state.clinical_data = df, events
        st.session_state.clinical_source = source
        st.session_state.pop("clinical_results", None)
    df, events = st.session_state.clinical_data
    st.write(
        f"{len(df):,} records · {len(df.columns)} variables · {len(events):,} cleaning events"
    )
    st.dataframe(df.head(100))
    with st.expander("See changes and retained outliers"):
        st.caption(
            "Missing values remain missing. Units are stripped only when consistent. Review pressure splits, outlier flags and category case changes."
        )
        st.dataframe(events.head(200))
        st.download_button(
            "Download audit",
            events.to_json(orient="records", force_ascii=False),
            "audit.json",
            on_click="ignore",
        )
        st.download_button(
            "Save cleaned data",
            df.to_json(orient="records", force_ascii=False),
            "cleaned.json",
            on_click="ignore",
        )
    if len(df.columns) < 2:
        st.info("Select a dataset with at least two variables to compare.")
        return
    c1, c2 = st.columns(2)
    x = c1.selectbox("Group or predictor", list(df))
    y = c2.selectbox(
        "Outcome", [col for col in df if col != x], index=len(df.columns) - 2
    )
    categorical = st.multiselect(
        "Treat numeric codes as categories", list(df.select_dtypes("number").columns)
    )
    base = st.multiselect(
        "Baseline fields · exclude identifiers and outcomes",
        list(df),
        default=bio.demographics(df),
    )
    st.caption(
        "Independent observations only. The automatic test is exploratory. Review the study design before using the chapter."
    )
    request = source, x, y, tuple(categorical), tuple(base), topic
    if st.button("Analyze and compile", type="primary"):
        st.session_state.pop("clinical_results", None)
        try:
            work = df.astype({c: "string" for c in categorical}) if categorical else df
            info, chart = bio.analyze(work, x, y)
            engine = _engine(o)
            chapter = bio.chapter(info, events, engine.rag, engine.lake, topic, base)
            st.session_state.clinical_results = request, dict(info), chart, chapter
        except (ValueError, TypeError, OverflowError, ArithmeticError) as exc:
            st.warning(f"Check the grouping and data type. {exc}")
            return
    result = st.session_state.get("clinical_results")
    if result and result[0] == request:
        _, result_info, chart, chapter = result
        st.write(
            f"{result_info['test']} · n = {result_info['n']} · p = {result_info['p']:.5g}"
        )
        st.download_button(
            "Download results chapter", chapter, "results.docx", on_click="ignore"
        )
        st.plotly_chart(chart)
        with st.expander("Inspect assumptions and statistics"):
            reading.show_fields(result_info)


def _campaign(title: str, bilingual: bool) -> None:
    action = st.session_state.get("action")
    with st.expander(
        "YouTube Open Calls · before & after", expanded=action != "Arrow breakdown"
    ):
        st.caption(
            "Draft only. Replace proposed comparison copy with observed results from your own demonstration. Sponsorship and paid reuse require separate approval."
        )
        c1, c2 = st.columns(2)
        brand = c1.text_input("Brand", "MANAS-CIEL", max_chars=100)
        start = c2.date_input("Proposed ad license start", value=_today())
        before = c1.text_input(
            "Before the change",
            "the source and revision sit on separate screens",
            max_chars=180,
        )
        after = c2.text_input(
            "After the change", "both versions appear side by side", max_chars=180
        )
        language = "Telugu + English" if bilingual else "English"
        try:
            script = media.open_call(
                title, language, brand=brand, before=before, after=after, start=start
            )
            st.download_button(
                "Save Open Calls script", script, "open-call.txt", on_click="ignore"
            )
            if st.checkbox(
                "Show script and licensing checklist",
                value=action == "Open call script",
            ):
                st.text(script)
        except ValueError as exc:
            st.warning(str(exc))

    with st.expander(
        "Frame-by-frame breakdown & editor kit", expanded=action == "Arrow breakdown"
    ):
        st.caption(
            "Plan arrow positions at a fixed frame rate. Check every suggested coordinate against your own footage."
        )
        mode = st.radio("Breakdown", ["Clinical", "Tech"], horizontal=True)
        frame_rate = st.radio(
            "Frames per second", [24, 25, 30, 60], index=2, horizontal=True
        )
        edits = media.breakdown_edl(title, mode, frame_rate)
        st.code(edits, language=None, wrap_lines=True)
        st.download_button(
            "Download arrow-annotated EDL", edits, "breakdown.edl", on_click="ignore"
        )
        st.download_button(
            "Download offline arrow editor · HTML",
            media.annotation_page(title, mode, frame_rate),
            "arrow-editor.html",
            "text/html",
            on_click="ignore",
        )
        st.caption(
            "Save and open the editor to preview the first 20 seconds of your own local footage, move arrows by clicking, then export the revised edit list."
        )
        notes = st.file_uploader(
            "Optional reference measurements from Creator Studio", type="json"
        )
        try:
            if notes and notes.size > 8_000_000:
                raise ValueError("Reference measurements must be under 8 MB.")
            observations = json.loads(notes.getvalue()) if notes else None
            skill = media.editor_skill(title, observations)
            if not observations:
                st.caption(
                    "Base editing guide. Add measured references to include their actual timing."
                )
            st.download_button(
                "Download AGENTS.md", skill, "AGENTS.md", on_click="ignore"
            )
        except (ValueError, TypeError, UnicodeError, RecursionError):
            st.warning(
                "Use a valid measurements.json with one to five references and numeric timestamps."
            )
        st.markdown("#### sliick.co · 3D mockup launch checklist")
        done = sum(
            st.checkbox(task, key=f"mockup-{index}")
            for index, task in enumerate(media.MOCKUP_CHECKLIST)
        )
        st.progress(
            done / len(media.MOCKUP_CHECKLIST),
            f"{done} of {len(media.MOCKUP_CHECKLIST)} checks completed",
        )
        st.download_button(
            "Save launch checklist",
            "\n".join(
                f"- [{'x' if st.session_state[f'mockup-{i}'] else ' '}] {line}"
                for i, line in enumerate(media.MOCKUP_CHECKLIST)
            ),
            "launch.md",
            on_click="ignore",
        )

    with st.expander("Comment KEYWORD · static lead page"):
        st.caption(
            "A single HTML file for GitHub Pages, Surge or Cloudflare Pages. Visitors get direct access, with no automated messaging or data collection."
        )
        keyword = st.text_input("Comment keyword", "GUIDE", max_chars=32)
        url = st.selectbox(
            "Free resource",
            ["tools/", "ecg.html", "sample.html", "voice.html", "Custom HTTPS link"],
        )
        destination = (
            st.text_input("Resource link", media.PUBLIC_BASE + "tools/")
            if url == "Custom HTTPS link"
            else media.PUBLIC_BASE + url
        )
        try:
            page = media.lead_page(title, keyword, destination)
            st.download_button(
                "Download lead page", page, "lead.html", "text/html", on_click="ignore"
            )
        except ValueError as exc:
            st.warning(str(exc))


def render_media(topic: str, o: ManasOrchestrator | None = None) -> None:
    o = _engine(o)
    st.subheader("Shorts & sponsorships · వీడియో స్టూడియో")
    if st.button("Refresh public feeds"):
        refresh_public_feeds.clear()
        st.rerun()
    rows = o.lake.query(
        "select title from etl_signals order by created_at desc, velocity desc limit 60"
    )
    pick = st.selectbox("Today's signals", ["Custom topic"] + [r[0] for r in rows])
    seed = " ".join(topic.split()) or "Compare a source with its revision"
    title = (
        st.text_input("Short topic", seed[:180], max_chars=180)
        if pick == "Custom topic"
        else pick[:180]
    )
    lang = st.radio(
        "Language",
        ["te_en", "English", "Telugu", "Tanglish"],
        format_func=lambda v: "తెలుగు + English" if v == "te_en" else v,
        horizontal=True,
    )
    if title.strip():
        _campaign(title, lang in ("te_en", "Telugu", "Tanglish"))
    profile = st.selectbox(
        "Voice profile", list(PROFILES), format_func=lambda key: PROFILES[key][0]
    )
    st.caption(PROFILES[profile][1])
    if title:
        if lang == "te_en":
            for hook in bilingual_hooks(title):
                st.text(hook)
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
        st.subheader("Narration · చదవడానికి")
        for beat in pack["script"].splitlines():
            st.text(beat.split("] ", 1)[-1])
        with st.expander("Camera directions and timing"):
            st.text(pack["script"])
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


def _deals(topic: str, currency: str) -> None:
    with st.expander("UGC deal tracker · 20% commission"):
        st.caption(
            "Negotiate the creator’s net first. A 20% commission on the client fee means dividing the agreed net by 0.8, before taxes and expenses."
        )
        crm = st.session_state.setdefault("ugc_campaigns", {})
        load = st.file_uploader("Restore exported campaigns", type="json")
        if load and st.button("Merge campaigns"):
            try:
                if load.size > 1_000_000:
                    raise ValueError("Use a file smaller than 1 MB.")
                source = json.loads(load.getvalue())
                if not isinstance(source, list) or len(source) > 500:
                    raise ValueError("Use an exported campaign list.")
                checked = {}
                for deal in source:
                    entry = ops.ugc_quote(
                        deal["campaign"],
                        deal["creator_net"],
                        deal["currency"],
                        deal["stage"],
                    )
                    checked[entry["campaign"]] = entry
                crm.update(checked)
                st.success(f"Imported {len(checked)} campaigns")
            except (
                ValueError,
                KeyError,
                TypeError,
                AttributeError,
                ArithmeticError,
                RecursionError,
            ):
                st.warning("Use a valid campaign export with up to 500 entries.")
        selected = st.selectbox("Campaign", ["New deal", *crm])
        previous = crm.get(selected, {})
        campaign = previous.get("campaign") or st.text_input(
            "Campaign label",
            " ".join(topic.split())[:120] or "Shorts production",
            max_chars=120,
        )
        c1, c2 = st.columns(2)
        unit = previous.get("currency", currency)
        rate = c1.number_input(
            f"Creator net · {unit}",
            0.01,
            10_000_000.0,
            float(previous.get("creator_net", 4000 if unit == "INR" else 50)),
            step=1.0,
            key=f"rate-{selected}-{unit}",
        )
        stage = c2.selectbox(
            "Deal stage",
            ops.STAGES,
            index=ops.STAGES.index(previous.get("stage", ops.STAGES[0])),
            key=f"stage-{selected}",
        )
        if campaign.strip():
            entry = ops.ugc_quote(campaign, str(rate), unit, stage)
            st.write(
                f"Client fee {unit} {entry['client_fee']} · Commission {unit} {entry['commission_20pct']}"
            )
            if st.button("Save deal"):
                if selected == "New deal" and entry["campaign"] in crm:
                    st.warning("Choose the saved campaign above to update it.")
                elif entry["campaign"] == "New deal":
                    st.warning("Choose a different campaign label.")
                else:
                    crm[entry["campaign"]] = entry
                    st.success("Saved for this session")
        if crm:
            st.dataframe(list(crm.values()))
            st.download_button(
                "Export campaign tracker",
                json.dumps(list(crm.values()), ensure_ascii=False, indent=2),
                "campaigns.json",
                "application/json",
                on_click="ignore",
            )


def _review_rows() -> None:
    with st.expander("Re-verify confidence below 0.75"):
        st.caption(
            "Scores use fractions or explicit percentages. Blank, invalid and out-of-range values also require review. No row is overwritten."
        )
        file = st.file_uploader(
            "Scored CSV or Excel", type=["csv", "xls", "xlsx"], key="score_rows"
        )
        if not file:
            return
        try:
            frame = bio.read(file.getvalue(), file.name)
            names = list(frame)
            default = next(
                (i for i, k in enumerate(names) if "confidence" in str(k).lower()), 0
            )
            column = st.selectbox("Confidence column", names, index=default)
            flags = ops.reverify(frame, column)
            st.write(f"{len(flags):,} of {len(frame):,} rows need review")
            st.dataframe(flags.head(100))
            st.download_button(
                "Download review rows",
                flags.to_json(orient="records", force_ascii=False),
                "review-rows.json",
                on_click="ignore",
            )
        except (
            ValueError,
            OSError,
            zipfile.BadZipFile,
            KeyError,
            ParseError,
            InvalidFileException,
            IndexError,
            TypeError,
            EOFError,
        ):
            st.warning("Use a valid UTF-8 CSV or Excel file up to one million cells.")


def _allocation() -> None:
    with st.expander("Debt-first allocator · five streams"):
        st.caption(
            "Use settled net amounts after costs and taxes. Adjust obligations for your own situation. This planning worksheet does not transfer funds."
        )
        columns = st.columns(2)
        streams = [
            columns[i % 2].number_input(f"{stream} · INR", 0.0, 1e10, 0.0, step=100.0)
            for i, stream in enumerate(
                ["Open Calls", "Affiliates", "Sponsors", "Client services", "Ads"]
            )
        ]
        share = st.slider("Debt and obligations · %", 0, 100, 50)
        plan = calculate_revenue_allocation(*streams, share)
        st.write(f"Distributable total ₹{plan['total_monthly_inr']:,.2f}")
        for line, value in plan["allocation"].items():
            st.text(f"{line} · ₹{value:,.2f}")
        st.download_button(
            "Save allocation",
            json.dumps(plan, indent=2),
            "allocation.json",
            "application/json",
            on_click="ignore",
        )


def _defensive_review() -> None:
    with st.expander("Authorized AppSec review & EXIF removal"):
        st.caption(
            "Only inspect supplied files you own or have permission to review. Uploads go to the server. Do not upload live secrets or sensitive photos. Clear metadata before sharing, then inspect visible content."
        )
        file = st.file_uploader(
            "Decoded AndroidManifest.xml, sample text or photo",
            type=["xml", "txt", "png", "jpg", "jpeg"],
        )
        st.markdown(
            "[FIRST CVSS v3.1 base metrics](https://www.first.org/cvss/calculator/3.1)"
        )
        st.caption(
            "Select metrics for an already documented finding. A file flag alone cannot establish severity."
        )
        columns = st.columns(2)
        values = {}
        for i, (key, (label, choices)) in enumerate(ops.CVSS_METRICS.items()):
            values[key] = columns[i % 2].selectbox(
                label, list(choices), format_func=choices.get, key=f"cvss-{key}"
            )
        vector = ops.cvss_vector(values)
        score, _, _ = ops.audit([], vector)
        st.text(f"Base score {score} / 10 · {vector}")
        if st.button("Review authorized file", disabled=not file) and file:
            try:
                data = bounded(file.getvalue())
                suffix = Path(file.name).suffix.lower()
                if suffix in (".png", ".jpg", ".jpeg"):
                    st.download_button(
                        "Download stripped PNG",
                        ops.strip_exif(data),
                        "clean.png",
                        "image/png",
                        on_click="ignore",
                    )
                else:
                    findings = (
                        ops.manifest(data)
                        if suffix == ".xml"
                        else ops.secrets(data.decode("utf-8-sig"))
                    )
                    _, md, page = ops.audit(findings, vector)
                    st.text(
                        f"{len(findings)} review flags. This limited screen cannot rule out other issues."
                    )
                    st.text(md)
                    st.download_button(
                        "Report HTML", page, "review.html", on_click="ignore"
                    )
                    st.download_button(
                        "Report Markdown", md, "review.md", on_click="ignore"
                    )
            except (ValueError, OSError, ParseError, Image.DecompressionBombError):
                st.warning(
                    "Check the file type, structure and size. Photos must be at most 16 megapixels."
                )


def _law() -> None:
    with st.expander("Indian statutory dates · India"):
        st.caption(
            "Educational calendar only. Verify amendments, service, jurisdiction, court closures and exceptions with counsel."
        )
        procedure = st.radio(
            "Procedure", ["NI Act 138 / 142", "BNSS 175(3)", "CPC Order 39"]
        )
        sent = served = None
        if procedure.startswith("NI"):
            st.caption("Assumes valid presentation, notice and continuing nonpayment.")
            event = st.date_input("Bank information received", value=_today())
            sent = st.date_input("Notice dispatched", value=event)
            served = st.date_input("Notice served", value=sent)
        elif procedure.startswith("BNSS"):
            event = st.date_input("Written escalation to SP", value=_today())
        else:
            event = st.date_input("Date ex parte injunction granted", value=_today())
        try:
            dates = ops.statutory_dates(procedure, event, sent, served)
            reading.show_fields(dates)
            copy = "\n".join(f"{k} · {v}" for k, v in dates.items())
            st.download_button(
                "Save dates & procedural notes",
                procedure + "\n" + copy + "\n\n" + ops.CHECKLIST,
                "checklists.txt",
                on_click="ignore",
            )
        except ValueError as exc:
            st.warning(str(exc))


def render_ops(topic: str, o: ManasOrchestrator | None = None) -> None:
    o = _engine(o)
    st.subheader("Revenue & operations · ఆదాయ నిర్వహణ")
    st.caption(
        "Export your records before leaving. Review all draft names, fees, rates and dates before use."
    )
    engine = ops.OnlineEmpireOps(o.lake)
    service = st.selectbox("Service", list(ops.SERVICES))
    issuer = st.text_input("Provider", "MANAS-CIEL")
    client = st.text_input("Client or prospect", "Prospective client")
    with st.expander("Proposals and invoices", expanded=True):
        kind = st.radio(
            "Document",
            ["Proposal", "Invoice"],
            index=1 if st.session_state.get("action") == "Invoice" else 0,
            horizontal=True,
        )
        ref = st.text_input(
            "Reference",
            f"{kind[:3].upper()}-{_today():%Y%m%d}-{o.lake.query('SELECT count(*) FROM online_revenue')[0][0] + 1:03}",
        )
        currency = st.radio("Currency", ["INR", "USD"], horizontal=True)
        quantity = st.number_input("Units", min_value=1, max_value=10000)
        price = st.number_input(
            "Unit price",
            min_value=0.0,
            max_value=1e8,
            value=5000.0 if currency == "INR" else 60.0,
            step=1.0,
        )
        issued = st.date_input("Issued on", value=_today())
        due = st.date_input("Due or valid through", value=issued + timedelta(days=14))
        terms = st.text_area(
            "Scope, milestones and payment terms",
            "Agree on the scope, delivery date and taxes in writing before work begins.",
        )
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
            if any(not v.isascii() for v in (issuer, client, ref, terms)):
                # Browser print retains complex-script shaping absent from core PDF fonts.
                files.pop("pdf")
                st.caption(
                    "For multilingual PDF output, open the HTML and use Print → Save as PDF."
                )
            for col, (ext, data) in zip(st.columns(len(files)), files.items()):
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
        gross = st.number_input("Gross " + unit, min_value=0.0, max_value=1e8)
        fx = st.number_input(
            "INR per USD · enter verified rate",
            min_value=0.0,
            max_value=1e5,
            format="%.6f",
        )
        pct = st.number_input(
            "Platform and processing %", 0.0, 100.0, float(p), key=platform + "rate"
        )
        fixed = st.number_input(
            "Fixed fee " + unit,
            min_value=0.0,
            max_value=1e8,
            value=float(f),
            key=platform + "fixed",
        )
        costs = st.number_input(
            "Other direct costs " + unit, min_value=0.0, max_value=1e8
        )
        tax = st.number_input("Tax on fees %", 0.0, 100.0)
        spread = (
            st.number_input("Additional FX deduction %", 0.0, 99.99)
            if unit == "USD"
            else 0.0
        )
        st.caption(
            "Editable estimates. Use zero FX deduction when the settlement rate includes it. No payment is processed."
        )
        tx = st.text_input("Unique receipt ID", ref)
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
        try:
            st.download_button(
                "Download portfolio page",
                engine.landing(contact),
                "index.html",
                "text/html",
                on_click="ignore",
            )
        except ValueError as exc:
            st.warning(str(exc))
    _deals(topic, currency)
    _review_rows()
    _allocation()
    with st.expander("Telugu AI voice agent blueprint"):
        provider = st.radio("Blueprint target", ["Outpero", "Retell"], horizontal=True)
        config = ops.voice_blueprint(provider, service)
        st.caption(config["deployment"])
        st.json(config, expanded=False)
        st.download_button(
            "Save inbound voice blueprint",
            json.dumps(config, ensure_ascii=False, indent=2),
            "voice-blueprint.json",
            "application/json",
            on_click="ignore",
        )
    _defensive_review()
    _law()


def sales_desk(o):
    desk = ops.SalesDesk(o.lake)
    st.subheader("Sales desk · four agents")
    st.caption(
        "Use aliases and public ad notes only. A score ranks fit for a small pilot. It cannot predict replies or income. Nothing sends automatically."
    )
    presets = {
        "PG thesis": (
            "Research team",
            "missing-data audit for a PG thesis",
            "See a worked sample of a missing-data audit",
            "Book a 20 minute methods review for a PG thesis",
        ),
        "EdTech SME": (
            "Revision team",
            "NEET PG revision questions",
            "Join a 90 minute NEET PG revision session for ₹99",
            "Try three sample NEET PG revision questions with explanations",
        ),
        "Instagram brand": (
            "Product team",
            "captioned product demo",
            "Request a product demo with two openings",
            "See a sample captioned product demo with a silent cut",
        ),
    }
    segment = st.radio(
        "1 · Lead Finder & Scorer", list(presets), horizontal=True, index=1
    )
    sample, topic, g, m = presets[segment]
    a, b = st.columns(2)
    alias = a.text_input("Lead alias", sample, key="alias" + segment, max_chars=75)
    need = b.text_input("Specific need", topic, key="need" + segment, max_chars=220)
    followers = (
        st.number_input(
            "Instagram followers · target 10K–60K", 0, 100000000, 20000, 1000
        )
        if segment == "Instagram brand"
        else 0
    )
    channel = st.radio("Channel", ops.CHANNELS, horizontal=True)
    key = hashlib.sha256(
        json.dumps([alias, need, segment, followers, channel]).encode()
    ).hexdigest()
    a, b = st.columns(2)
    lead = ops.Lead(
        alias,
        segment,
        need,
        followers,
        a.checkbox("Permission for this channel", key="consent" + key),
        b.checkbox("Budget confirmed", key="budget" + key),
        a.checkbox("Decision maker identified", key="decision" + key),
        b.checkbox("Deadline agreed", key="deadline" + key),
    )
    try:
        score, factors = lead.grade()
    except ValueError as err:
        st.warning(str(err))
        return
    st.progress(score, text=f"Lead fit · {score}/100")
    st.caption(
        " · ".join(f"{name} +{value}" for name, value in factors.items())
        if score
        else "Outside the selected audience."
    )
    st.markdown("**2 · Competitor & Creative Rater**")
    st.caption(
        "Illustrative starting notes. Replace with your observations. No scraping or live performance data."
    )
    a, b = st.columns(2)
    a.link_button(
        "Google Ads Transparency Center ↗", "https://adstransparency.google.com/"
    )
    b.link_button("Meta Ad Library ↗", "https://www.facebook.com/ads/library/")
    google = a.text_area("Google notes", g, key="google" + segment, max_chars=800)
    meta = b.text_area("Meta notes", m, key="meta" + segment, max_chars=800)
    st.markdown("**3 · Outreach & Voice Script Agent**")
    st.caption(
        "One initial message and two suggested follow-ups. Choose Voice for English and Telugu call scripts."
    )
    day = st.date_input("Proposed first contact", _today())
    signature = (lead, google, meta, channel, day)
    if st.button("Compare ads & draft sequence", type="primary"):
        st.session_state.pop("sales_preview", None)
        try:
            st.session_state.sales_preview = (signature, desk.prepare(*signature))
        except ValueError as err:
            st.warning(str(err))
    previous, draft = st.session_state.get("sales_preview", (None, None))
    if previous == signature and draft:
        for col, (source, rating) in zip(
            st.columns(2), draft["ads"]["ratings"].items()
        ):
            col.metric(source + " · creative", f"{rating['score']}/100")
            col.caption(
                " · ".join(f"{k} {v:+}" for k, v in rating["reason"].items() if v)
                or "No positive signals"
            )
        st.info(
            f"Angle to test · {draft['ads']['angle']} · {draft['ads']['source']}. Compare replies for similar leads before scaling."
        )
        if draft["issues"]:
            st.warning("Hold · " + " · ".join(draft["issues"]))
    st.markdown("**4 · CRM & Loop Dashboard**")
    rows = desk.rows()
    if not rows:
        st.caption(
            "The Human Approval Gate opens for eligible drafts. Record real contacts and payments only after they happen."
        )
        return
    st.caption(
        "  →  ".join(f"{s} ({sum(r[6] == s for r in rows)})" for s in ops.SALES_STAGES)
    )
    options = {r[0]: r for r in rows}
    case = st.selectbox(
        "Saved private cases",
        list(options),
        key="case" + str(len(rows)),
        format_func=lambda k: (
            f"{options[k][1]} · {options[k][4]} · {options[k][6]} · {k[:6]}"
        ),
    )
    (
        _,
        who,
        group,
        quality,
        medium,
        approved,
        stage,
        replied,
        invoice,
        ccy,
        amt,
        fx,
        stopped,
        cost,
    ) = options[case]
    st.markdown("**Human Approval Gate**")
    st.text(f"{who} · {group} · {medium} · {quality}/100 · {stage}")
    st.caption(
        "Approval applies only to this saved draft. Changes above require a new review."
    )
    try:
        if not stopped and not replied and stage in ops.SALES_STAGES[:2]:
            reviewed = desk.ready(case, False)
            for row in reviewed["messages"]:
                st.text(row["day"] + " · " + row["message"])
            if not approved and st.button(
                "Approve this sequence", key="accept" + case, type="primary"
            ):
                desk.approve(case)
                st.rerun()
            if approved:
                st.download_button(
                    "Export approved draft",
                    desk.release(case),
                    "outreach.txt",
                    "text/plain",
                )
        else:
            st.caption("Sequence stopped. No further follow-ups.")
    except ValueError as err:
        st.warning(str(err))
    if not stopped and st.button("Stop outreach · opt out", key="optout" + case):
        desk.stop(case)
        st.rerun()
    if approved:
        if invoice:
            st.text(
                f"Invoice {invoice} · {ccy} {amt} · ₹{ops.money(amt * fx)} gross · {stage}"
            )
        if stage != "Paid" and (not stopped or stage == "Approved"):
            upcoming = ops.SALES_STAGES[ops.SALES_STAGES.index(stage) + 1]
            kwargs = {}
            if upcoming == "Approved":
                a, b = st.columns(2)
                kwargs["invoice"] = a.text_input(
                    "CRM invoice reference", "INV-" + case[:8].upper(), key="inv" + case
                )
                kwargs["currency"] = b.radio("Bill in", ["INR", "USD"], horizontal=True)
                kwargs["amount"] = a.number_input(
                    "Invoiced gross",
                    0.0,
                    1e9,
                    step=100.0,
                    key="gross" + case + kwargs["currency"],
                )
                if kwargs["currency"] == "USD":
                    kwargs["fx"] = b.number_input(
                        "Confirmed INR for one USD",
                        0.0,
                        10000.0,
                        step=0.1,
                        format="%.4f",
                        key="fx" + case,
                    )
            try:
                a, b = st.columns(2)
                if a.button("Record " + upcoming, key="stage" + case + upcoming):
                    desk.advance(case, upcoming, **kwargs)
                    st.rerun()
                if (
                    stage != "New"
                    and not replied
                    and not stopped
                    and b.button("Log reply & stop follow-ups", key="reply" + case)
                ):
                    desk.advance(case, stage, reply=True)
                    st.rerun()
            except ValueError as err:
                st.warning(str(err))
    if approved and stage != "New":
        with st.form("case_cost" + case):
            total = st.number_input(
                "Total direct costs for this case in INR",
                0.0,
                1e9,
                float(cost),
                10.0,
                key="cost" + case,
            )
            st.caption(
                "Include fees and delivery costs once. Saving replaces the previous total."
            )
            if st.form_submit_button("Save case costs"):
                try:
                    desk.set_cost(case, total)
                    st.rerun()
                except ValueError as err:
                    st.warning(str(err))
    st.caption(
        "Approved means client acceptance. Paid means verified receipt. Gross attribution is separate from the settled net ledger."
    )
    csv_data, html_data = desk.export()
    a, b = st.columns(2)
    a.download_button("CRM CSV", csv_data, "pipeline.csv", "text/csv")
    b.download_button("CRM HTML", html_data, "pipeline.html", "text/html")
