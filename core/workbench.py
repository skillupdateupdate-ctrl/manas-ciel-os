import asyncio
import csv
import io
from datetime import date, timedelta

import streamlit as st

from core.agent_orchestrator import ManasOrchestrator
from core.discovery import review_steps


def calendar(topic: str, first: date) -> str:
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(
        ["Date", "Day", "Topic", "Review", "Recall score / 5", "Next change"]
    )
    for day in range(1, 31):
        writer.writerow(
            [
                first + timedelta(days=day - 1),
                day,
                topic,
                "Closed-book recall" if day in (1, 3, 7, 21) else "Practice",
                "",
                "",
            ]
        )
    return out.getvalue()


def brief(title: str, action: str, output: str) -> str:
    return "\n".join(
        [title, "", action, "Deliverable — " + output, "", "Review"]
        + [f"{hat} — {step}" for hat, step in review_steps(output).items()]
        + [
            "",
            "Four moves",
            "1. Build a small example.",
            "2. Ask a reviewer what was unclear.",
            "3. Record the effect of the correction.",
            "4. Keep, revise or retire the example based on feedback.",
        ]
    )


def run_card(
    o: ManasOrchestrator, title: str, action: str, output: str, ident: str
) -> None:
    plan = brief(title, action, output)
    if ident in {"046", "109"}:
        first = st.date_input("First review date", date.today())
        st.download_button(
            "Get 30-day workbook", calendar(title, first), "recall.csv", "text/csv"
        )
    if ident == "110":
        for step in (
            "Choose one question",
            "Build a sample",
            "Export a copy",
            "Review errors",
            "Collect feedback",
        ):
            st.checkbox(step, key="sprint-" + step)
    if ident == "106":
        total = st.number_input("Total points", 1, 10000, 100)
        st.write([total * p / 100 for p in (55, 30, 15)])
    if ident == "043":
        from core.guided import sample_questions

        st.download_button(
            "Five practice questions", sample_questions(), "questions.txt"
        )
    st.download_button("Download task sheet", plan, "task.txt", key="plan-" + ident)
    if st.button("Build a guided draft", key="run-" + ident):
        hits = o.rag.search(title, 3)
        evidence = "\n".join(
            h.source_id for h in hits if h.source_id.startswith(("Node ", "MBBS-"))
        )
        prompt = (
            "Write a short educational planning draft. Include a verification checklist and distinguish external steps. Avoid patient care, financial advice and intrusive testing.\n"
            + plan
        )
        if o.router.providers():
            draft = asyncio.run(o.router.generate(prompt))
            result = draft.summary + "\n" + "\n".join(draft.actions)
        else:
            result = plan
        st.session_state["draft-" + ident] = (
            title,
            result + "\n\nRelated vault entries\n" + evidence,
        )
    saved = st.session_state.get("draft-" + ident)
    if saved and saved[0] == title:
        st.code(saved[1], language=None, wrap_lines=True)
        st.download_button(
            "Save reviewed copy",
            saved[1],
            "guided-draft.txt",
            key="draft-copy-" + ident,
        )
    st.caption(
        "Demo builds a local plan. Configured owner mode can use an AI provider. External tools stay separate."
    )
