"""Read-only GitHub topic discovery and locally generated review plans."""

import json
import re
from pathlib import Path

import httpx
import streamlit as st

SOURCES = json.loads(Path(__file__).with_name("sources.json").read_text("utf8"))
TOPICS = {row["topic"]: row for row in SOURCES if row.get("topic")}


def discover(
    topic: str, transport: httpx.BaseTransport | None = None
) -> list[tuple[str, str]] | None:
    """Differentiate failed searches from successful empty searches."""
    if topic not in TOPICS:
        raise ValueError("Unknown topic")
    try:
        with httpx.Client(transport=transport, timeout=5, trust_env=False) as client:
            response = client.get(
                "https://api.github.com/search/repositories",
                params={
                    "q": f"topic:{topic} archived:false",
                    "sort": "updated",
                    "order": "desc",
                    "per_page": 5,
                },
            )
            items = response.raise_for_status().json()["items"]
        if not isinstance(items, list):
            return None
        result = []
        for item in items[:5]:
            if not isinstance(item, dict):
                continue
            name, date = item.get("full_name"), item.get("pushed_at")
            if (
                isinstance(name, str)
                and re.fullmatch(r"[\w-]+/[\w.-]+", name, re.ASCII)
                and name.split("/")[1] not in {".", ".."}
                and isinstance(date, str)
                and re.match(r"^\d{4}-\d\d-\d\dT", date)
            ):
                result.append((name, date[:10]))
        return result if result or not items else None
    except (httpx.HTTPError, ValueError, KeyError, TypeError):
        return None


@st.cache_data(ttl=900, max_entries=11, show_spinner="Checking GitHub…")
def latest(topic: str) -> list[tuple[str, str]] | None:
    return discover(topic)


def topic_panel(topic: str) -> str:
    """Keep a selected public reference available while the plan is edited."""
    if st.button("Find recent projects · GitHub", key="lookup_" + topic):
        st.session_state["active_topic"] = topic
    if st.session_state.get("active_topic") != topic:
        return ""
    results = latest(topic)
    if results is None:
        st.info(
            "GitHub search unavailable. Use Open resource or continue with the topic plan."
        )
    elif not results:
        st.info("No matching projects. Try a related topic such as ai-agents.")
    else:
        st.caption(
            "Up to five recent matches · last push date · cached for 15 minutes. Projects are unreviewed."
        )
        dates = dict(results)
        name = st.selectbox(
            "Pick a project for your plan",
            list(dates),
            format_func=lambda n: f"{n} · {dates[n]}",
            key="repo_" + topic,
        )
        url = "https://github.com/" + name
        st.link_button("Read project on GitHub", url)
        return url
    return ""


def review_steps(offer: str) -> dict[str, str]:
    return {
        "White": "Researcher — document the source, license, version and limits.",
        "Red": "Reader — record what a first-time user finds confusing.",
        "Black": "Reviewer — check accuracy, permissions and privacy using synthetic data.",
        "Yellow": offer,
        "Green": "Writer — make a one-page preview and suggest a second format.",
        "Blue": "Editor — compare both versions, record corrections and obtain review before sharing.",
    }
