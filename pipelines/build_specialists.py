"""Derive task cards from the maintained Studio directory. No external requests."""

import json
from pathlib import Path
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[1]
# Buyer, small deliverable, outcome to measure, fallback if the pilot stalls.
PILOTS = {
    "property": (
        "Property marketing desk",
        "one approved floor-plan comparison",
        "incorrect area or fee labels",
        "Offer a printable comparison if the tour loads slowly.",
    ),
    "clinic": (
        "Clinic administrator",
        "one synthetic Telugu appointment rehearsal",
        "failed read-backs per ten attempts",
        "Use the printed card if staff cannot explain consent.",
    ),
    "billing": (
        "Bookkeeper",
        "one fictional day of receipts",
        "unreconciled line items",
        "Reduce the demo to one tax category and repeat.",
    ),
    "study": (
        "Exam tutor",
        "five recall prompts from one approved lesson",
        "unassisted recall after 48 hours",
        "Compare one diagram with the same facts as text.",
    ),
    "qa": (
        "Course platform owner",
        "one mobile enrollment walk-through",
        "blocked steps at 320 and 390 pixels",
        "Send a two-screen reproduction before expanding scope.",
    ),
    "web": (
        "Local service owner",
        "one contact page prototype",
        "completed test inquiries out of five attempts",
        "Try a shorter form if users abandon the first step.",
    ),
    "research": (
        "Postgraduate supervisor",
        "a two-paper evidence matrix",
        "claims without a page reference",
        "Narrow the research question before adding sources.",
    ),
    "data": (
        "Research coordinator",
        "a synthetic missingness table",
        "discrepancies against manual counts",
        "Agree on missing-value codes before quoting a larger job.",
    ),
    "motion": (
        "Science educator",
        "one 12-second mechanism scene",
        "learners explaining cause and effect unaided",
        "Use a labeled still if animation obscures the mechanism.",
    ),
    "reels": (
        "Education channel editor",
        "one captioned 30-second excerpt",
        "timing fixes requested per clip",
        "Review a transcript first if the clip needs context.",
    ),
    "voice": (
        "Telugu course producer",
        "a bilingual terminology test",
        "misheard terms on phone speakers",
        "Provide a pronunciation sheet before another recording.",
    ),
    "three": (
        "Product designer",
        "one low-poly turntable preview",
        "seconds to first usable frame on a phone",
        "Offer still views if the target device drops frames.",
    ),
    "ai": (
        "Knowledge-base editor",
        "five questions with known source passages",
        "correct citations and appropriate abstentions",
        "Tighten indexing before trying a larger model.",
    ),
    "operations": (
        "Independent studio manager",
        "one week's delivery calendar",
        "missed handoffs and unpaid revision time",
        "Cap simultaneous deliverables until reviews clear.",
    ),
    "design": (
        "Small brand manager",
        "one approved offer at two aspect ratios",
        "unreadable elements at phone width",
        "Fix hierarchy before testing alternate colours.",
    ),
    "writer": (
        "Bilingual newsletter editor",
        "one sourced introduction and two captions",
        "factual corrections per accepted draft",
        "Remove unverifiable claims before adapting the copy.",
    ),
}


def directory():
    soup = BeautifulSoup(
        (ROOT / "creator_studio/workbench.html").read_text("utf8"), "html.parser"
    )
    return json.loads(soup.select_one("#directory").string)


def build():
    data = directory()
    rows = []
    for domain, (buyer, sample, metric, fallback) in PILOTS.items():
        r = data["roles"][domain]
        stages = [
            (
                "Intake",
                "Check the supplied materials",
                "Mark missing inputs and block publication until resolved.",
            ),
            *r["moves"],
            ("Six hats", r["hats"][2], r["hats"][5]),
            (
                "Delivery",
                "Check the handoff package",
                "Open each file on the target device and log the result.",
            ),
            (
                "Buyer pilot",
                f"Show {sample} to one consenting reviewer.",
                f"Log {metric} before and after the sample.",
            ),
        ]
        for index, (label, task, test) in enumerate(stages):
            rows.append(
                dict(
                    id=f"S{len(rows) + 1:03}",
                    domain=domain,
                    name=domain.title() + " · " + label,
                    stage=index,
                    task=task,
                    acceptance=test,
                    buyer=buyer,
                    sample=sample,
                    metric=metric,
                    fallback=fallback,
                )
            )
    rows.append(
        dict(
            id="S129",
            domain="portfolio",
            name="Portfolio · pilot comparison",
            stage=8,
            task="Compare observed margin, paid conversions and rework across active modules.",
            acceptance="Require three measured runs per candidate and repeat with the same scope.",
            buyer="Studio owner",
            sample="a one-week pilot scorecard",
            metric="net INR per observed run",
            fallback="Collect comparable evidence before scaling.",
        )
    )
    return rows


if __name__ == "__main__":
    (ROOT / "data/specialists_129.json").write_text(
        json.dumps(build(), indent=2, ensure_ascii=False) + "\n", encoding="utf8"
    )
