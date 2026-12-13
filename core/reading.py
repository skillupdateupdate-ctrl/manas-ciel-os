"""Show session results as reading copy, without serializing execution state."""

import asyncio
import io
import json
import re
from typing import Any

import streamlit as st
from docx import Document

from core.agent_orchestrator import ManasOrchestrator


def clean_output(raw: str) -> str:
    text = raw.strip()
    try:
        data = json.loads(text)
    except ValueError:
        return text
    if isinstance(data, dict):
        if "output" in data and isinstance(data["output"], str):
            return clean_output(data["output"])
        if "summary" in data:
            actions = data.get("actions") or []
            parts = [str(data["summary"])]
            if actions:
                parts += [
                    "Next steps",
                    *(f"{i}. {a}" for i, a in enumerate(actions, 1)),
                ]
            return "\n\n".join(parts)
        if "widths" in data and "rows" in data:
            widths = data["widths"]
            return (
                f"Rows checked — {data['rows']}\n\nColumns per row — {', '.join(map(str, widths))}\n\n"
                + (
                    "Column counts match."
                    if len(set(widths)) == 1
                    else "Check rows with different column counts."
                )
            )
        return "\n\n".join(
            f"{k.replace('_', ' ').capitalize()} — {v}"
            for k, v in data.items()
            if k
            not in {
                "trace",
                "signals",
                "evidence",
                "feedback",
                "plan",
                "iteration",
                "score",
                "goal",
                "tool",
            }
        )
    return str(data) if not isinstance(data, list) else "\n\n".join(map(str, data))


def word(text: str) -> bytes:
    doc = Document()
    for i, block in enumerate(text.split("\n\n")):
        value = re.sub(r"[\x00-\x08\x0b-\x0c\x0e-\x1f]", "", block)
        if not i and len(value) < 180:
            doc.add_heading(value, 0)
        elif value in (
            "Sources",
            "Next steps",
            "Why timing matters",
            "One enzyme, two jobs",
        ):
            doc.add_heading(value, 2)
        else:
            doc.add_paragraph(value)
    out = io.BytesIO()
    doc.save(out)
    return out.getvalue()


def show_fields(values: dict[str, Any]) -> None:
    for key, value in values.items():
        st.caption(str(key).replace("_", " ").capitalize())
        if isinstance(value, dict):
            show_fields(value)
        elif isinstance(value, (list, tuple)):
            for item in value:
                if isinstance(item, dict):
                    show_fields(item)
                else:
                    st.text(str(item))
        else:
            st.text(str(value))


def read_hooks(raw: bytes) -> list[str]:
    if len(raw) > 16000:
        raise ValueError("Choose a short UTF-8 hooks.txt file under 16 KB.")
    try:
        lines = [s.strip() for s in raw.decode("utf-8-sig").splitlines() if s.strip()]
    except UnicodeDecodeError as exc:
        raise ValueError("Please upload a UTF-8 text file.") from exc
    if not 1 <= len(lines) <= 20 or any(len(x) > 300 for x in lines):
        raise ValueError("Use 1–20 hooks, one per line, up to 300 characters each.")
    return lines


def execute(o: ManasOrchestrator, goal: str, hooks: list[str]) -> None:
    st.session_state.pop("reading_result", None)
    if not goal.strip():
        st.warning("Enter a question or topic first.")
        return
    with st.spinner("Preparing your answer…"):
        state = asyncio.run(o.run(goal, hooks=hooks, record=False))
    if state.tool == "hooks":
        st.session_state.saved_hooks = state.hooks
        st.session_state.pop("hook_subject", None)
    st.session_state.reading_result = (state.tool, clean_output(state.output))


def display() -> None:
    result = st.session_state.get("reading_result")
    if not result:
        return
    tool, text = result
    if not text:
        st.info("No answer was returned. Try a more specific question.")
        return
    if text.startswith("I need a source"):
        st.info(text)
        return
    example = text.startswith("Built-in bilingual example")
    article = tool == "article" and not text.startswith("Reading notes")
    with st.container(border=True):
        st.subheader("Your article · మీ వ్యాసం" if article else "Your result · మీ సమాధానం")
        display_text = text
        if example:
            label, _, display_text = text.partition("\n\n")
            st.info(label)
        for i, block in enumerate(display_text.split("\n\n")):
            if article and i == 0:
                st.markdown("**" + re.sub(r"([\\*_\[\]<>])", r"\\\1", block) + "**")
            elif block in (
                "Sources",
                "Next steps",
                "Why timing matters",
                "One enzyme, two jobs",
            ):
                st.subheader(block)
            else:
                st.text(block)
        filename = "article" if article else "answer"
        st.download_button(
            "Save as Word",
            word(text),
            filename + ".docx",
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            on_click="ignore",
        )
        st.download_button(
            "Save as text", text, filename + ".txt", "text/plain", on_click="ignore"
        )
        if st.button("Clear result"):
            del st.session_state.reading_result
            st.rerun()


def custom(o: ManasOrchestrator) -> None:
    st.subheader("Ask or write · మీ ప్రశ్న")
    saved = st.session_state.get("saved_hooks", [])
    with st.expander("Use hooks from a file · optional"):
        upload = st.file_uploader("Open hooks.txt", type=["txt"], key="hook_input")
    invalid = False
    if upload is not None:
        try:
            saved = read_hooks(upload.getvalue())
        except ValueError as exc:
            st.warning(str(exc))
            invalid = True
    if saved:
        st.caption(
            f"{len(saved)} hooks available. Mention ‘saved hooks’ in an article request to use them."
        )
    with st.form("goal"):
        goal = st.text_area(
            "Objective",
            max_chars=4000,
            placeholder="Write an article using the saved hooks about ACE inhibitors and dry cough",
        )
        submit = st.form_submit_button("Show answer", type="primary", disabled=invalid)
    if submit:
        execute(
            o,
            goal,
            saved if re.search(r"hooks?|హుక్స్", goal, re.IGNORECASE) or upload else [],
        )
    display()
