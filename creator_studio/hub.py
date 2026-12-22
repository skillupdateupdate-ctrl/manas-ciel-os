#!/usr/bin/env python3
"""
MANAS-CIEL OS :: UNIFIED EARNING & AI MEDIA COMMAND HUB
Synthesizes:
  1. YouTube Studio 'Open Calls' & Before-and-After Brand Pitch Generator (The Explore Guy)
  2. Frame-by-Frame Arrow-Annotated Breakdown & Interactive Simulator Builder (GPT-6.3 Astra)
  3. AGENTS.md Reference-Trained Video Editing Skill & EDL Timeline Compiler (Google Antigravity)
  4. 5-Stream Creator & DFY Revenue Ledger with Debt-First Allocation Rules
Compatible with Streamlit Community Cloud (app.py integration or standalone) and Python 3.10+ CLI.
"""

from pathlib import Path
from decimal import Decimal, ROUND_HALF_UP
import html

import math
from typing import Any

try:
    import streamlit as st

    HAS_STREAMLIT = True
except ImportError:
    HAS_STREAMLIT = False


# =====================================================================
# 1. YOUTUBE OPEN CALLS & BEFORE-AFTER SPONSORSHIP GENERATOR
# =====================================================================
def generate_open_call_script(
    brand_name: str,
    target_problem: str,
    before_pain: str,
    after_result: str,
    language_mode: str = "Telugu + English",
) -> dict[str, Any]:
    """
    Implements The Explore Guy's winning Open Calls framework:
    Never read a generic feature list; demonstrate a genuine Before -> After transformation
    suitable for both organic Shorts and individually negotiated reuse terms.
    """
    if not all(
        x.strip() for x in (brand_name, target_problem, before_pain, after_result)
    ):
        raise ValueError("Provide the observed before and after states.")
    safe_brand = brand_name.strip()
    te = language_mode == "Telugu + English"
    beats = [
        dict(time=t, type=k, on_screen=v, spoken=voice)
        for t, k, v, voice in [
            (
                "00:00–00:04",
                "Hook",
                before_pain,
                (
                    f"{target_problem} — మీకూ ఈ సమస్య ఉందా?"
                    if te
                    else f"Have you run into this problem? {target_problem}"
                ),
            ),
            (
                "00:04–00:14",
                "Demo",
                safe_brand,
                (
                    f"{safe_brand} లో ఇదే పని చేసి చూద్దాం."
                    if te
                    else f"Here is the same task in {safe_brand}."
                ),
            ),
            (
                "00:14–00:28",
                "Compare",
                after_result,
                (
                    f"ముందు {before_pain}. ఇప్పుడు {after_result}."
                    if te
                    else f"Before, {before_pain}. After, {after_result}."
                ),
            ),
            (
                "00:28–00:38",
                "CTA",
                "Show comparison",
                "మీకు ఏది ఉపయోగపడింది?" if te else "Which change helped you most?",
            ),
        ]
    ]

    return {
        "brand": safe_brand,
        "format": "YouTube Open Call / Brand Sponsorship Short (Before-and-After Proof)",
        "compliance_checklist": [
            "Enable 'Paid promotion' disclosure label in YouTube Studio when submitting to Open Calls.",
            "Show real screen/workflow usage (Before vs. After) rather than reading marketing bullet points.",
            "Keep safe zones clear (avoid bottom 20% and right 15% UI buttons) and review reuse rights separately.",
        ],
        "beats": beats,
    }


# =====================================================================
# 2. FRAME-BY-FRAME VISUAL BREAKDOWN & INTERACTIVE SIMULATOR COMPILER
# =====================================================================
def build_visual_breakdown_edl(
    topic: str, critical_mistake: str, clinical_or_tech_fix: str
) -> dict[str, Any]:
    """
    Adapts the GPT-6.3 Astra Messi-vs-Egypt tactical arrow/tracking video breakdown
    style to high-retention MBBS clinical cases, ECG/scan audits, or cybersecurity walkthroughs.
    """
    t, m, f = (x.strip() for x in (topic, critical_mistake, clinical_or_tech_fix))
    if not all([t, m, f]):
        raise ValueError("Complete all three case fields.")
    timeline = [
        {
            "sec": "00:00 - 00:04",
            "visual_directive": f"[FREEZE FRAME + RED PULSE CIRCLE] Zoom 180% onto {m}",
            "sfx": "Sub-bass impact + ECG monitor beep",
            "voiceover": f"Can you spot the issue in {t}?",
        },
        {
            "sec": "00:04 - 00:14",
            "visual_directive": f"[ANIMATED YELLOW ARROW + TRACKING BOX] Trace pathway leading to {m}",
            "sfx": "Whoosh + pen-circle scribble",
            "voiceover": f"Watch closely right here. When you only look at the obvious area, you completely miss {m}.",
        },
        {
            "sec": "00:14 - 00:26",
            "visual_directive": f"[SPLIT COMPARISON OVERLAY] Left: Wrong Call | Right: {f}",
            "sfx": "Crisp UI pop",
            "voiceover": f"Here is the exact rule to lock in: {f}.",
        },
        {
            "sec": "00:26 - 00:34",
            "visual_directive": "[3-BULLET CHECKLIST CARD + LOOP TRANSITION] Save-worthy summary card",
            "sfx": "Soft riser into seamless loop",
            "voiceover": "Screenshot this 3-point checklist before your next case—because...",
        },
    ]

    standalone_html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{html.escape(t)} — Interactive Visual Breakdown</title>
<style>
  body {{ font-family: system-ui, sans-serif; background: #070b14; color: #f8fafc; margin: 0; padding: 20px; }}
  .card {{ max-width: 720px; margin: 0 auto; background: #111827; border: 1px solid #1e293b; border-radius: 12px; padding: 20px; }}
  h1 {{ font-size: 20px; color: #38bdf8; margin-top: 0; }}
  .badge {{ display: inline-block; background: #ef4444; color: #fff; font-size: 12px; font-weight: 700; padding: 4px 10px; border-radius: 999px; }}
  .step {{ background: #0f172a; border-left: 4px solid #10b981; padding: 12px; margin: 12px 0; border-radius: 6px; }}
  button {{ background: #06b6d4; color: #042f2e; border: none; padding: 10px 16px; font-weight: 700; border-radius: 8px; cursor: pointer; }}
  #reveal {{ display: none; margin-top: 14px; padding: 14px; background: #064e3b; border-radius: 8px; }}
</style>
</head>
<body>
  <div class="card">
    <span class="badge">INTERACTIVE CASE SIMULATOR</span>
    <h1>{html.escape(t)}</h1>
    <p><strong>Critical Trap to Spot:</strong> {html.escape(m)}</p>
    <button onclick="document.getElementById('reveal').style.display='block'">Reveal Suggested Answer</button>
    <div id="reveal"><strong>Author’s suggestion:</strong> {html.escape(f)}</div>
  </div>
</body>
</html>"""

    return {
        "topic": t,
        "timeline": timeline,
        "interactive_html_page": standalone_html,
    }


# =====================================================================
# 3. AGENTS.MD AI VIDEO EDITING SKILL & /PLAN + /GRILL GENERATOR
# =====================================================================
def generate_agents_md_skill(
    channel_niche: str = "Medical Thrillers, MBBS High-Yield & AI Tools",
) -> str:
    """
    Generates the modular AGENTS.md skill file modeled on TechBoyDeepak's
    Google Antigravity reference-training workflow.
    """
    return (
        Path(__file__).with_name("AGENTS.md").read_text(encoding="utf8")
        + "\nChannel · "
        + channel_niche.replace("\n", " ")
        + "\n"
    )


# =====================================================================
# 4. MULTI-STREAM EARNINGS & DEBT-FIRST ALLOCATION CALCULATOR
# =====================================================================
def calculate_revenue_allocation(
    open_calls_inr: float,
    affiliate_deals_inr: float,
    brand_sponsors_inr: float,
    dfy_services_inr: float,
    adsense_inr: float,
    debt_repayment_pct: float = 50.0,
) -> dict[str, Any]:
    """
    Implements The Explore Guy's disciplined financial order:
    Clear debts/obligations first, build emergency reserve second, reinvest in growth third.
    """
    if not 0 <= debt_repayment_pct <= 100:
        raise ValueError("Debt share outside 0–100%")

    def money(x):
        v = Decimal(str(x))
        if not v.is_finite() or v < 0:
            raise ValueError("Invalid amount")
        return v.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    coins = list(
        map(
            money,
            (
                open_calls_inr,
                affiliate_deals_inr,
                brand_sponsors_inr,
                dfy_services_inr,
                adsense_inr,
            ),
        )
    )
    streams = dict(
        zip(
            ["Open Calls", "Affiliates", "Sponsors", "Client services", "Ads"],
            map(float, coins),
        )
    )
    total = sum(coins)
    debt = money(total * Decimal(str(debt_repayment_pct)) / 100)
    rest = total - debt
    reserve = money(rest / 2)
    growth = money(rest * 3 / 10)
    total_inr, debt_amt, reserve_amt, reinvest_amt, personal_amt = map(
        float, [total, debt, reserve, growth, rest - reserve - growth]
    )
    return {
        "streams_inr": streams,
        "total_monthly_inr": round(total_inr, 2),
        "allocation": {
            f"1. Debt & Obligations Clearance ({debt_repayment_pct:.0f}%)": debt_amt,
            "2. Emergency & Family Buffer (50% of post-debt)": reserve_amt,
            "3. Zero-Debt Hardware/Growth Fund (30% of post-debt)": reinvest_amt,
            "4. Living & Operations (20% of post-debt)": personal_amt,
        },
    }


# =====================================================================
# 5. STREAMLIT UI RENDERER (PLUGS INTO MANAS-CIEL OS OR STANDALONE)
# =====================================================================
def render_earning_command_hub() -> None:
    st.header("Creator Studio")
    st.caption(
        "Sample inputs are fictional. Replace with demonstrated results. Do not enter confidential material."
    )
    st.link_button(
        "Sixfold Workbench · 16 specialists and 1,600 GitHub references",
        "https://skillupdateupdate-ctrl.github.io/clinicalos-clinic-kit/creator-studio/workbench.html",
    )
    st.link_button(
        "Open the six demo apps · Client setup, tools and topic library",
        "https://skillupdateupdate-ctrl.github.io/clinicalos-clinic-kit/creator-studio/toolkit.html",
    )
    st.download_button(
        "Save offline workbench",
        Path(__file__).with_name("workbench.html").read_bytes(),
        "workbench.html",
        "text/html",
    )
    st.link_button(
        "Mayankshah · Video reference and timed notes",
        "https://skillupdateupdate-ctrl.github.io/clinicalos-clinic-kit/creator-studio/sixfold.html#mayankshah",
    )
    sixfold = Path(__file__).with_name("sixfold.html").read_text(encoding="utf8")
    st.link_button(
        "Sixfold Studio · English / తెలుగు",
        "https://skillupdateupdate-ctrl.github.io/clinicalos-clinic-kit/creator-studio/sixfold.html",
    )
    st.download_button("Save offline Sixfold", sixfold, "Sixfold-Studio.html", "text/html")
    st.caption(
        "Build a story, export captions and prepare a voice script. Save the private backup separately from the draft ZIP."
    )
    page = Path(__file__).with_name("index.html").read_text(encoding="utf8")
    st.link_button(
        "Open local-video planner in your browser",
        "https://skillupdateupdate-ctrl.github.io/clinicalos-clinic-kit/creator-studio/",
    )
    st.download_button("Save offline studio", page, "creator-studio.html", "text/html")
    st.caption(
        "Unified workflow: YouTube Open Calls + Visual Tactical Breakdowns + AGENTS.md Video Skill + Multi-Stream Ledger"
    )

    tab1, tab2, tab3, tab4 = st.tabs(
        [
            "1. Open Calls & Brand Pitches",
            "2. Visual Breakdown & Simulator",
            "3. AGENTS.md Video Editor Skill",
            "4. Multi-Stream Revenue & Debt Planner",
        ]
    )

    with tab1:
        col1, col2 = st.columns(2)
        with col1:
            brand = st.text_input("Brand / Tool Name", value="Presentations.ai")
            lang = st.selectbox("Language Mode", ["Telugu + English", "English"])
        with col2:
            problem = st.text_input(
                "Viewer Problem", value="spending 3 hours making medical seminar slides"
            )
            before_p = st.text_input(
                "Before Pain", value="blank slide panic + messy formatting"
            )
        after_r = st.text_input(
            "After Result (Demonstrated on Screen)",
            value="12 structured clinical slides generated in 40 seconds",
        )

        if st.button("Generate Before-and-After Open Call Script", type="primary"):
            if not all(x.strip() for x in (brand, problem, before_p, after_r)):
                st.warning("Complete all pitch fields.")
                return
            res = generate_open_call_script(brand, problem, before_p, after_r, lang)
            st.success(f"Generated {res['format']} for {res['brand']}")
            for b in res["beats"]:
                with st.expander(f"{b['time']} — {b['type']}", expanded=True):
                    st.text(b["on_screen"])
                    st.text(b["spoken"])
            st.info(
                "Compliance Checklist:\n- " + "\n- ".join(res["compliance_checklist"])
            )

    with tab2:
        topic = st.text_input("Case / Technical Topic", value="Slide readability")
        mistake = st.text_input(
            "Critical Mistake Highlighted with Arrows", value="Using tiny text"
        )
        fix = st.text_input(
            "Suggested answer", value="Split the slide and enlarge key terms"
        )

        if st.button(
            "Compile Arrow-Annotated EDL + Interactive HTML Page", type="primary"
        ):
            if not all(x.strip() for x in (topic, mistake, fix)):
                st.warning("Complete all case fields.")
                return
            out = build_visual_breakdown_edl(topic, mistake, fix)
            st.table(out["timeline"])
            st.download_button(
                "Download Standalone Interactive HTML Simulator (GitHub Pages Ready)",
                data=out["interactive_html_page"],
                file_name="interactive_case_simulator.html",
                mime="text/html",
            )

    with tab3:
        niche = st.text_input(
            "Channel Niche Profile",
            value="Medical Thrillers, MBBS High-Yield & AI Automation",
        )
        skill_md = generate_agents_md_skill(niche)
        st.code(skill_md, language="markdown")
        st.download_button(
            "Download AGENTS.md Skill File",
            data=skill_md,
            file_name="AGENTS.md",
            mime="text/markdown",
        )

    with tab4:
        c1, c2 = st.columns(2)
        with c1:
            oc = st.number_input(
                "YouTube Open Calls / Partnerships (₹)",
                min_value=0.0,
                value=25000.0,
                step=1000.0,
            )
            aff = st.number_input(
                "YouTube Shopping + Telegram Deals (₹)",
                min_value=0.0,
                value=15000.0,
                step=1000.0,
            )
            sp = st.number_input(
                "Direct Brand Sponsorships (₹)",
                min_value=0.0,
                value=20000.0,
                step=1000.0,
            )
        with c2:
            dfy = st.number_input(
                "DFY Thesis / MCQ / AppSec Services (₹)",
                min_value=0.0,
                value=30000.0,
                step=1000.0,
            )
            ads = st.number_input(
                "YouTube AdSense (₹)", min_value=0.0, value=10000.0, step=1000.0
            )
            debt_pct = st.slider(
                "Debt & Obligations First-Allocation (%)",
                min_value=0,
                max_value=80,
                value=50,
            )

        alloc = calculate_revenue_allocation(oc, aff, sp, dfy, ads, float(debt_pct))
        st.metric("Total Monthly Gross Pipeline", f"₹{alloc['total_monthly_inr']:,.2f}")
        st.json(alloc["allocation"])


if __name__ == "__main__":
    if HAS_STREAMLIT and st.runtime.exists():
        st.set_page_config(page_title="MANAS-CIEL Earning Hub", layout="wide")
        render_earning_command_hub()
    else:
        # Standalone CLI self-test verification
        sample_script = generate_open_call_script(
            "Presentations.ai",
            "making seminar slides",
            "messy slides",
            "clean deck in 40s",
        )
        sample_edl = build_visual_breakdown_edl("Slides", "tiny text", "split slide")
        sample_alloc = calculate_revenue_allocation(
            25000, 15000, 20000, 30000, 10000, 50.0
        )
        assert len(sample_script["beats"]) == 4
        assert len(sample_edl["timeline"]) == 4
        assert math.isclose(sample_alloc["total_monthly_inr"], 100000.0)
        print("[VERIFIED] Earning Command Hub self-tests passed.")
