"""One observed run is one denominator. Pausing never erases evidence."""

import streamlit as st
from core.spatial_org_engine import trace_view


def trace(lake):
    st.subheader("Agent Network Execution Trace")
    history = lake.traces()
    if history:
        run, _, module, passed, stamp = history[0]
        st.caption(
            f"{module} · {stamp:%d %b %H:%M:%S} · 6-Agent All-Pass Gate · {'Passed' if passed else 'Held for review'}"
        )
    st.iframe(
        trace_view(lake),
        height=565 if history else 380,
        alt="Agent handoffs and event replay",
    )
    st.caption(
        "Click any role or event. Replay reads the log at a steady pace. Times show measured work. No models run during replay."
    )


def board(lake):
    st.subheader("Top Performing vs. Underperforming Modules")
    rows = lake.leaderboard()
    st.caption(
        "Content, outreach and micro-tools only. Gate checks measure draft readiness. Enter observed outcomes to compare workflows."
    )
    if not rows:
        st.caption(
            "No runs yet. Record outcomes after testing one offer with a defined audience."
        )
        return
    measured = [r for r in rows if r["measured"] >= 3]

    def ranking(r):
        return (
            r["net_inr"] / r["measured"],
            r["conversions"] / r["measured"],
            r["replies"] / r["measured"],
        )

    order = sorted(measured, key=ranking)
    if len(measured) >= 2 and ranking(order[0]) == ranking(order[-1]):
        st.caption(
            "Observed results are tied. Track the next pilot before choosing a winner."
        )
    elif len(measured) >= 2:
        a, b = st.columns(2)
        for c, label, item in ((a, "Top", order[-1]), (b, "Underperforming", order[0])):
            c.metric(
                label + " · " + item["module"],
                f"₹{item['net_inr'] / item['measured']:,.2f} / observed run",
            )
        st.caption(
            "Compare net per observed run, then conversions and replies per run. Small samples are exploratory. Test one change before scaling."
        )
    else:
        st.caption(
            "Early evidence · log outcomes for at least three runs each in two modules before comparing earnings."
        )
    st.dataframe(
        [
            {
                "Module": r["module"],
                "Status": "Paused" if r["paused"] else "Active",
                "Runs": r["runs"],
                "Pass %": r["pass_rate"],
                "Replies": r["replies"],
                "Conversions": r["conversions"],
                "Est. ₹": r["estimated_inr"],
                "Avg step ms": r["avg_step_ms"],
                "Observed": r["measured"],
                "Received ₹": r["received_inr"],
                "Cost ₹": r["cost_inr"],
                "ROI %": r["roi_pct"],
                "Group": r["category"],
            }
            for r in rows
        ],
        hide_index=True,
        height=min(320, 40 + 36 * len(rows)),
    )
    st.caption(
        "Estimates exclude receipts. ROI uses recorded receipts less recorded costs divided by cost. A blank ROI means no costs logged. CRM receipts are gross."
    )
    with st.expander("Pause or resume a module"):
        for i, r in enumerate(rows):
            a, b = st.columns([3, 1])
            a.text(r["category"] + " · " + r["module"])
            b.button(
                "Resume" if r["paused"] else "Pause",
                key="control_" + r["category"] + r["module"],
                on_click=lake.pause,
                args=(r["category"], r["module"], not r["paused"]),
            )
    runs = lake.traces(250)
    tags = {i: f"{m} · {t:%d %b %H:%M:%S} · {i[:6]}" for i, c, m, p, t in runs}
    with st.expander("Inspect a run or update its outcome"):
        chosen = st.selectbox("Recent runs", list(tags), format_func=tags.get)
        st.dataframe(lake.replay(chosen), hide_index=True)
        data = lake.query(
            """SELECT replies,conversions,estimated_inr,received_inr,cost_inr FROM module_performance
                     WHERE run_id=? AND passed AND category IN ('Content','Micro-tools','Outreach')
                     AND run_id NOT IN (SELECT run_id FROM sales_cases)""",
            (chosen,),
        )
        if not data:
            st.caption(
                "Sales outcomes come from the CRM. Only passed content, outreach and tool runs accept manual results."
            )
            return
        with st.form("measure" + chosen):
            st.caption(
                "Replace totals for this run. Enter zero when observed. Attribute each sale to only one workflow."
            )
            fields = [
                st.number_input(
                    name,
                    min_value=0 if i < 2 else 0.0,
                    value=int(value) if i < 2 else float(value),
                    key=chosen + name,
                )
                for i, (name, value) in enumerate(
                    zip(
                        (
                            "Replies",
                            "Conversions",
                            "Estimated outstanding INR",
                            "Received INR",
                            "Direct costs INR",
                        ),
                        data[0],
                    )
                )
            ]
            if st.form_submit_button("Save observed totals"):
                try:
                    lake.outcome(chosen, *fields)
                    st.rerun()
                except ValueError as err:
                    st.warning(str(err))
