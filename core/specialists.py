"""Local execution cards reuse Studio assets without loading third-party code."""

import csv
import io
import json
from functools import lru_cache
from zipfile import ZipFile, ZIP_DEFLATED
from pipelines.build_specialists import ROOT, directory
from core.execution import Run

CARDS = json.loads((ROOT / "data/specialists_129.json").read_text("utf8"))
RESOURCES = json.loads((ROOT / "data/builder_resources.json").read_text("utf8"))
catalog = lru_cache(maxsize=1)(directory)


def kit(lake, card, topic):
    label = card["id"] + " · " + card["name"]
    with Run(lake, "Content", label) as run:
        with run.step(1, "Define the pilot and buyer") as check:
            title = topic.strip()[:180] or card["sample"]
            check.check(card in CARDS and title)
        with run.step(2, "Read local directory and references") as check:
            domain = card["domain"]
            role = catalog()["roles"].get(domain)
            links = catalog()["shelf"].get(domain, [])
            check.check((role and links) or domain == "portfolio")
        with run.step(3, "Assemble role-specific test cases") as check:
            tasks = []
            if role:
                stage = card["stage"]
                if stage == 0:
                    tasks = [
                        (v, "Record the owner and permission for this input.")
                        for v in role["intake"]
                    ]
                elif stage <= 4:
                    tasks = [
                        (card["task"], card["acceptance"]),
                        ("Challenge the result", role["hats"][2]),
                        (
                            "Hand off to the next stage",
                            role["moves"][stage][1]
                            if stage < 4
                            else role["handoff"][0],
                        ),
                    ]
                elif stage == 5:
                    tasks = list(
                        zip(
                            (
                                "White · evidence",
                                "Red · reaction",
                                "Black · risk",
                                "Yellow · benefit",
                                "Green · alternatives",
                                "Blue · decision",
                            ),
                            role["hats"],
                        )
                    )
                elif stage == 6:
                    tasks = [
                        (f, "Reopen, check version and confirm recipient.")
                        for f in role["handoff"]
                    ]
                else:
                    tasks = [
                        (card["task"], card["acceptance"]),
                        ("Request one revision limit", card["fallback"]),
                        (
                            "Record paid acceptance",
                            "Reconcile effort and cost with the receipt.",
                        ),
                    ]
            else:
                tasks = [
                    (
                        r["module"],
                        f"{r['measured']} observed · {r['conversions']} converted · INR {r['net_inr']} net",
                    )
                    for r in lake.leaderboard()
                    if r["measured"]
                ]
                if not tasks:
                    tasks = [
                        (
                            "No measured outcomes",
                            "Record the first pilot before ranking.",
                        )
                    ]
            check.check(tasks)
        with run.step(4, "Write plan, evidence sheet and resource links") as check:
            summary = "\n\n".join(
                [
                    label,
                    title,
                    card["task"],
                    card["acceptance"],
                    "D1 · Ask " + card["buyer"] + " to nominate the reviewer.",
                    "D2 · Limit scope to "
                    + card["sample"]
                    + ". Estimate time, costs and approval rights.",
                    "D3 · Today record a baseline. On day 3 repeat the task. On day 7 compare "
                    + card["metric"]
                    + ".",
                    "D4 · " + card["fallback"],
                    role["te"]
                    if role
                    else "Do not count unpaid estimates as receipts.",
                    *[f"{a} — {b}" for a, b in tasks],
                ]
            )
            out = io.StringIO()
            w = csv.writer(out)
            w.writerow(
                [
                    "Task",
                    "Check",
                    "Owner",
                    "Baseline",
                    "Observed",
                    "Evidence",
                    "Decision",
                ]
            )
            for a, b in tasks:
                w.writerow([a, b, "", "", "", "", ""])
            buffer = io.BytesIO()
            with ZipFile(buffer, "w", ZIP_DEFLATED) as z:
                z.writestr("pilot.txt", summary)
                z.writestr("evidence.csv", out.getvalue())
                if links:
                    z.writestr(
                        "references.txt",
                        "Catalog snapshot · confirm purpose and license before use.\n"
                        + "\n".join(
                            f"https://github.com/{v[0]} · {v[-1]} · {v[3]}"
                            for v in links
                        ),
                    )
            check.check(buffer.tell() > 0)
        with run.step(5, "Test ZIP and worksheet") as check:
            with ZipFile(buffer) as z:
                check.check(
                    z.testzip() is None
                    and len(
                        list(csv.reader(io.StringIO(z.read("evidence.csv").decode())))
                    )
                    == len(tasks) + 1
                )
        with run.step(6, "Confirm acceptance and fallback criteria") as check:
            check.check(card["acceptance"] in summary and card["fallback"] in summary)
    return summary, buffer.getvalue()


def resources():
    import streamlit as st

    with st.expander("Builder resources · prototypes and owned production"):
        for title, items in RESOURCES.items():
            st.markdown("**" + title + "**")
            for item in items:
                st.link_button(item["name"] + " ↗", item["url"])
                st.caption(item["note"] + " " + item.get("status", ""))


def screen(o):
    import streamlit as st

    state = st.session_state
    shelf = catalog()["shelf"]
    st.caption(
        f"129 workflow cards · 16 Studio workspaces · {len({r[0].casefold() for rows in shelf.values() for r in rows}):,} GitHub references · snapshot {catalog()['stamp']}. Check licenses before reuse."
    )
    group = st.selectbox(
        "Work area",
        list(shelf) + ["portfolio"],
        index=next(i for i, g in enumerate(shelf) if g == "study"),
    )
    options = {x["id"]: x for x in CARDS if x["domain"] == group}
    selected = st.selectbox(
        "Stage", list(options), format_func=lambda key: options[key]["name"]
    )
    card = options[selected]
    st.text(card["task"])
    st.caption("Acceptance · " + card["acceptance"])
    topic = st.text_input(
        "Pilot brief",
        state.get("topic", "")[:180] or card["sample"],
        key="pilot" + selected,
        max_chars=180,
    )
    with st.container(border=True):
        st.markdown("**Buyer to interview · " + card["buyer"] + "**")
        st.write("Test " + card["sample"] + ". Track " + card["metric"] + ".")
        st.caption(
            card["fallback"]
            + " Demand remains unverified until an independent buyer agrees to pay."
        )
        a, b, c = st.columns(3)
        hours = a.number_input("Total hours", 0.25, 500.0, 1.0, 0.25)
        cost = b.number_input("Direct cost ₹", 0.0, 1e7, 0.0, 50.0)
        hourly = c.number_input("Target ₹ per hour", 0.0, 1e6, 0.0, 50.0)
        st.write(
            f"Minimum quote before tax and fees · ₹{hours * hourly + cost:,.2f}"
            if hourly
            else "Set an hourly target to estimate a minimum quote."
        )
    if st.button("Build pilot kit", type="primary"):
        try:
            state.pilot = (selected, topic, *kit(o.lake, card, topic))
        except ValueError as err:
            st.warning(str(err))
    if state.get("pilot", ())[:2] == (selected, topic):
        st.text(state.pilot[2])
        st.download_button(
            "Download plan and evidence sheet",
            state.pilot[3],
            selected + ".zip",
            "application/zip",
        )
    if group in shelf:
        role = catalog()["roles"][group]
        with st.expander("Inputs, checks and GitHub shelf"):
            st.write(role["goal"])
            for item in role["intake"]:
                st.text("□ " + item)
            pool = shelf[group]
            topic = st.selectbox(
                "Reference category", list(dict.fromkeys(x[-1] for x in pool))
            )
            for name, description, lang, license_name, *_, tag in pool:
                if tag == topic:
                    st.link_button(name, "https://github.com/" + name)
                    st.caption(f"{lang} · {license_name} · {description}")
    resources()
