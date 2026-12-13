import io
import json
import zipfile
from datetime import date, timedelta

import httpx
import streamlit as st
from cvss.exceptions import CVSS3Error

from agents import autonomous_biostats_scientist as bio
from agents import ops_and_defensive_swarm as ops
from agents.viral_media_swarm import bilingual_hooks
from core.agent_orchestrator import ManasOrchestrator
from core.discovery import SOURCES, review_steps, topic_panel
from core.hybrid_rag import CATALOG, DECK

PRESETS = [
    "Audit messy clinical dataset & generate thesis results summary",
    "Generate 5 high-retention Telugu+English medical thriller Short hooks",
    "Draft DFY thesis biostatistics proposal & invoice for ₹5,000",
    "Audit AndroidManifest.xml & generate CVSS v3.1 security report",
    "Calculate NI Act Sec 138 statutory cheque bounce deadlines",
]
PORTFOLIO = "https://skillupdateupdate-ctrl.github.io/manas-ciel-os/"


def documents(o: ManasOrchestrator, client: str, sender: str, reference: str) -> bytes:
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for kind in ["Proposal", "Invoice"]:
            files = ops.OnlineEmpireOps.compile_document(
                kind,
                next(iter(ops.SERVICES)),
                sender,
                client,
                reference,
                "INR",
                1,
                "5000",
                date.today(),
                date.today() + timedelta(days=14),
                "Draft for review. Confirm the dataset, scope, delivery date and applicable taxes before issuing.",
            )
            for ext, data in files.items():
                z.writestr(kind + "." + ext, data)
    return out.getvalue()


def clinical(o: ManasOrchestrator) -> None:
    st.caption("మొదట sample తో ప్రయత్నించండి. Use only de-identified research data.")
    file = st.file_uploader("Optional CSV or Excel", type=["csv", "xlsx", "xls"])
    df, log = bio.clean(bio.read(file.getvalue(), file.name) if file else bio.sample())
    if len(df.columns) < 2:
        st.warning("Select a file with at least two columns.")
        return
    if file:
        x = st.selectbox("Group or predictor", list(df))
        y = st.selectbox("Outcome", [c for c in df if c != x])
    else:
        x, y = "arm", "response"
    if st.button("Audit dataset", type="primary"):
        st.write(f"{len(df)} rows · {len(log)} cleaning events")
        st.download_button(
            "Download private cleaning log",
            log.to_json(orient="records"),
            "cleaning.json",
        )
        try:
            info, fig = bio.analyze(df, x, y)
        except ValueError:
            st.warning(
                "Check the chosen columns for missing data, variation and valid group sizes. The cleaning log is available above."
            )
            return
        st.write(f"{info['test']} · n = {info['n']} · p = {info['p']:.5g}")
        st.plotly_chart(fig)
        st.download_button(
            "Download Word results",
            bio.chapter(info, log, o.rag, o.lake),
            "results.docx",
        )
        st.caption(
            "Exploratory draft. Confirm study design and assumptions with a qualified reviewer."
        )


def start(o: ManasOrchestrator) -> None:
    st.subheader("Choose a task · పని ఎంచుకోండి")
    job = st.selectbox("What do you want to do?", PRESETS)
    if job == PRESETS[0]:
        clinical(o)
    elif job == PRESETS[1]:
        title = st.text_input("Medical topic", "ACE inhibitors and dry cough")
        if st.button("Generate hooks", type="primary") and title.strip():
            lines = bilingual_hooks(title)
            st.session_state.saved_hooks = lines
            st.session_state.hook_subject = title.strip()
            st.session_state.pop("reading_result", None)
        if st.session_state.get(
            "hook_subject"
        ) == title.strip() and st.session_state.get("saved_hooks"):
            lines = st.session_state.saved_hooks
            for i, line in enumerate(lines, 1):
                st.text(f"{i}. {line}")
            if st.button("Write article from these hooks", type="primary"):
                from core.reading import execute

                execute(o, "Write a full article about " + title.strip(), lines)
            st.download_button("Save five hooks", "\n".join(lines), "hooks.txt")
            st.caption(
                "Open Shorts factory for a timed script. Retention depends on your audience."
            )
    elif job == PRESETS[2]:
        st.caption("INR 5,000 · Draft only · 14-day terms · Nothing is sent.")
        client = st.text_input("Client name", "Example client")
        sender = st.text_input("Provider name", "MANAS-CIEL")
        ref = st.text_input("Your reference", "DRAFT-" + date.today().isoformat())
        if client.strip() and sender.strip() and ref.strip():
            st.download_button(
                "Prepare documents · download ZIP",
                documents(o, client, sender, ref),
                "thesis-5000.zip",
                "application/zip",
                type="primary",
            )
    elif job == PRESETS[3]:
        st.caption(
            "Only review your own or authorized decoded XML. Supply the vector for a documented finding. Flags alone cannot determine severity."
        )
        xml = st.file_uploader("AndroidManifest.xml", type=["xml"])
        vector = st.text_input("CVSS v3.1 vector supplied by reviewer")
        if st.button("Review manifest", type="primary", disabled=not xml):
            flags = ops.manifest(xml.getvalue())
            st.text(
                "\n".join(flags) or "No flagged settings found in this limited check."
            )
            if vector:
                try:
                    score, md, page = ops.audit(flags, vector.strip())
                except (ValueError, CVSS3Error):
                    st.warning("Enter a valid CVSS:3.1 vector.")
                    return
                st.metric("Supplied vector · base score", score)
                st.download_button("Download review", page, "report.html")
                st.download_button("Save Markdown", md, "report.md")
            else:
                st.info("Enter the reviewer’s vector to include a CVSS score.")
    else:
        st.caption(
            "India · ordinary dates only. Assumes valid cheque presentation, actual service and continued nonpayment. Check court closures and exceptions with counsel."
        )
        dates = [
            st.date_input(s, value=None)
            for s in (
                "Bank information received",
                "Notice sent",
                "Notice received by drawer",
            )
        ]
        if st.button("Calculate deadlines", type="primary", disabled=None in dates):
            try:
                result = ops.timeline(*dates)
            except ValueError as e:
                st.warning(str(e))
                return
            for label, value in result.items():
                st.write(label.capitalize(), value)
            st.download_button(
                "Save dates", json.dumps(result, indent=2), "timeline.json"
            )


def sample_questions() -> str:
    indices = [1, 4, 6, 8, 11]
    alternatives = [
        [
            "Reduced bradykinin breakdown",
            "Increased bradykinin breakdown",
            "Increased aldosterone secretion",
            "Direct histamine receptor blockade",
        ],
        [
            "Afferent arteriole",
            "Efferent arteriole",
            "Renal vein",
            "Glomerular basement membrane",
        ],
        ["Caseous", "Fat", "Liquefactive", "Fibrinoid"],
        ["Coagulative", "Fat", "Caseous", "Liquefactive"],
        ["IgM", "IgA", "IgE", "IgG"],
    ]
    stems = [
        "A patient reports a dry cough after starting an ACE inhibitor. Which mechanism best explains the symptom?",
        "A student reviews renal effects of ACE inhibition. Which structure preferentially dilates?",
        "A pathology slide shows an established cerebral infarct. Which pattern of necrosis is expected?",
        "Pancreatic enzymes damage surrounding adipose tissue. Which type of necrosis is most likely?",
        "A newborn has passively acquired antibodies transferred across the placenta. Which class is involved?",
    ]
    parts = ["Original educational draft · independent faculty review required"]
    for n, (i, options, stem, key) in enumerate(
        zip(indices, alternatives, stems, "ABCBD"), 1
    ):
        c = DECK[i]
        parts.append(
            f"{n}. {stem}\n"
            + "\n".join(f"{letter}. {v}" for letter, v in zip("ABCD", options))
            + f"\nAnswer {key}. {c.answer}\nReading: {c.source}"
        )
    return "\n\n".join(parts)


def clients() -> None:
    st.subheader("Find clients · ఎక్కడ పోస్ట్ చేయాలి?")
    st.caption("Start with a practice sample · ముందుగా నమూనా తయారు చేయండి")
    st.download_button(
        "Download practice pack · 5 MCQs + review checklist",
        sample_questions()
        + "\n\n"
        + "\n".join(
            f"{hat} — {step}"
            for hat, step in review_steps(
                "Check the five answers against the linked readings."
            ).items()
        ),
        "practice-review.txt",
    )
    st.caption(
        "Gumroad requires a legal guardian on accounts for ages 13–17. No account or payout details are collected here."
    )
    st.link_button(
        "Gumroad eligibility",
        "https://gumroad.com/help/article/260-your-payout-settings-page",
    )
    audience = st.radio(
        "Choose your first offer", ["EdTech", "PG research"], horizontal=True
    )
    if audience == "EdTech":
        st.write(
            "1. Download the sample. Check every answer and adapt it in your own words."
        )
        st.download_button(
            "Download sample · 5 MCQs", sample_questions(), "vignettes.txt"
        )
        st.write(
            "2. Check eligibility on the official careers page. On LinkedIn search for medical content developer or question bank reviewer."
        )
        st.link_button("PrepLadder careers", "https://www.prepladder.com/careers")
        message = f"Subject: Clinical vignette MCQ curation for medical education\n\nHello, I prepare original CBME-style practice questions in pharmacology, pathology and microbiology with explanations and reference links. Are you accepting freelance question writers or reviewers? I can share five sample questions for feedback.\nPortfolio: {PORTFOLIO}"
    else:
        st.write(
            "1. Run the sample dataset above and review the Word report. Use synthetic examples only."
        )
        st.write(
            "2. Share once on your LinkedIn profile or in a PG research group with moderator permission. Do not request patient records through chat."
        )
        message = f"Hello Doctor, I offer support with de-identified MD/MS research data, cleaning logs, statistical checks and formatted results tables. I can show a synthetic example first. Share only the study design and variable names to discuss scope and timing. Please keep patient records out of messages.\nPortfolio: {PORTFOLIO}"
    st.code(message, language=None, wrap_lines=True)
    st.link_button("Open LinkedIn · Start a post", "https://www.linkedin.com/feed/")
    st.caption(
        "Copy, personalize and review before posting. No messages are sent automatically. Only claim qualifications you hold."
    )


def open_view(name: str) -> None:
    st.session_state.workspace = name


def catalog(o: ManasOrchestrator) -> None:
    rows = list(CATALOG.values()) + [
        {
            "id": f"MBBS-{i:02}",
            "category": c.subject,
            "title": c.question,
            "tool": c.answer,
            "use_case": c.source,
        }
        for i, c in enumerate(DECK, 1)
    ]
    category = st.selectbox(
        "Category", ["All", *dict.fromkeys(r["category"] for r in rows)]
    )
    q = st.text_input("Find a node or card · ID, topic or tool").strip().casefold()
    visible = [
        r
        for r in rows
        if (category == "All" or category == r["category"])
        and all(t in " ".join(r.values()).casefold() for t in q.split())
    ]
    st.caption(f"{len(visible)} of 125 starter items · 110 guides + 15 cards")
    if visible:
        item = st.selectbox(
            "Open a guide", visible, format_func=lambda r: r["id"] + " · " + r["title"]
        )
        st.text(item["tool"])
        st.write(item["use_case"])
        if item["id"].isdigit():
            from core.workbench import run_card

            key = item["id"]
            n = int(key)
            view = (
                "Shorts factory"
                if 11 <= n <= 20 or n in (48, 66, 67)
                else "Thesis lab"
                if n in (37, 38, 41, 42)
                else "Online services & ops"
                if n in (50, 51, 72, 73, 87, 90, 103, 107)
                else "Command center"
            )
            st.button("Open " + view, on_click=open_view, args=(view,))
            run_card(o, item["title"], item["tool"], item["use_case"], key)
        st.dataframe(
            [{k: r[k] for k in ["id", "category", "title"]} for r in visible],
            hide_index=True,
        )
    st.download_button(
        "Save catalog",
        json.dumps(CATALOG, ensure_ascii=False, indent=2),
        "nodes_110_master.json",
    )


@st.cache_data(ttl=3600, show_spinner=False)
def version(repo: str) -> str:
    try:
        r = httpx.get(
            "https://api.github.com/repos/" + repo + "/commits/main",
            timeout=5,
            trust_env=False,
        )
        c = r.raise_for_status().json()
        return c["sha"][:8] + " · " + c["commit"]["committer"]["date"][:10]
    except (ValueError, KeyError, TypeError, httpx.HTTPError):
        return "Update check unavailable. Use the project link."


def resources(o: ManasOrchestrator | None = None) -> None:
    group = st.radio("Browse by", ["AI topics", "All resources"], horizontal=True)
    sources = (
        [
            x
            for x in SOURCES
            if x.get("topic") or x.get("repo") == "VoltAgent/awesome-codex-subagents"
        ]
        if group == "AI topics"
        else SOURCES
    )
    selected = st.selectbox(
        "Select a resource", sources, format_func=lambda x: x["title"]
    )
    st.write(selected["use"])
    st.caption(
        "External reference only. Nothing is installed or run. Verify license, cost, eligibility and privacy first."
    )
    if selected.get("url"):
        st.link_button("Open resource", selected["url"])
    if selected.get("repo") and st.button("Check latest main revision"):
        st.text(version(selected["repo"]))
    project = topic_panel(selected["topic"]) if selected.get("topic") else ""
    if selected.get("url") and not selected["title"].startswith("Gumroad"):
        if o is not None:
            from core.workbench import run_card

            run_card(
                o,
                selected["title"],
                selected["use"],
                "Example and verification log",
                "resource",
            )
        with st.expander("Plan one sample · Six Hats"):
            steps = review_steps(selected["use"])
            for label, step in steps.items():
                st.text(label + " · " + step)
            st.caption("Four planning questions")
            plan = {
                "Resource": selected["title"],
                "Source": selected["url"],
                "Project": project,
                "Offer": selected["use"],
                "Review": steps,
            }
            for question in [
                "Who would review it?",
                "How much time can you spend?",
                "Which tools or costs are required?",
                "What is the backup if the work is declined?",
            ]:
                plan[question] = st.text_input(
                    question, key=question + selected["title"] + project
                )
            lines = [selected["title"], project or selected["url"], "", "Six Hats"]
            lines.extend(f"{hat} — {step}" for hat, step in steps.items())
            lines.extend(["", "My decisions"])
            for key, answer in plan.items():
                if key.endswith("?"):
                    lines.extend([key, answer or "Undecided", ""])
            st.download_button(
                "Download readable plan", "\n".join(lines), "review-plan.txt"
            )
            st.download_button(
                "Download my plan",
                json.dumps(plan, indent=2, ensure_ascii=False),
                "sample-plan.json",
            )
