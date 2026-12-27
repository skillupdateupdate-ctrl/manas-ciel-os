import html
import io
import math
import re
import tomllib
from collections import Counter
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import pandas as pd
from cvss import CVSS3
from dateutil.relativedelta import relativedelta
from defusedxml.ElementTree import fromstring
from PIL import Image
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

from core.config import bounded
from core.lakehouse import Lakehouse

SERVICES = {
    "MD/MS thesis biostatistics and data cleaning": (
        "De-identified dataset review, documented cleaning, statistical analysis and a results consultation.",
        "Share the research question, approved protocol and a variable dictionary without identifiers. Authorship remains with the researcher.",
    ),
    "EdTech clinical vignette MCQ curation": (
        "Original case-based questions with learning objectives, plausible distractors, answer explanations and references.",
        "Agree on curriculum, item count, difficulty mix and clinical reviewer before drafting.",
    ),
    "Authorized AppSec and API security review": (
        "Scoped review of supplied API documentation, access policies and configuration with prioritized remediation notes.",
        "Written authorization and scope are required. Excludes active probing and access to production data.",
    ),
}
FEES = {
    "PayPal international": ("USD", "4.4", "0.30"),
    "Gumroad direct + card": ("USD", "12.9", "0.80"),
    "Gumroad Discover": ("USD", "30", "0"),
    "Instamojo standard": ("INR", "2", "3"),
    "Instamojo digital goods": ("INR", "5", "3"),
    "Direct": ("INR", "0", "0"),
}


def money(v: Decimal) -> Decimal:
    return v.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


@dataclass(frozen=True)
class Settlement:
    platform: str
    currency: str
    gross: Decimal
    fees: Decimal
    costs: Decimal
    fx: Decimal
    net_inr: Decimal
    net_usd: Decimal


class OnlineEmpireOps:
    def __init__(self, lake: Lakehouse) -> None:
        self.lake = lake

    @staticmethod
    def payout(
        platform: str,
        gross: str,
        fx: str,
        percent: str | None = None,
        fixed: str | None = None,
        costs: str = "0",
        fee_tax: str = "0",
        spread: str = "0",
    ) -> Settlement:
        currency, rate, flat = FEES[platform]
        amount, exchange, p, f, c, t, s = map(
            Decimal,
            (
                gross,
                fx,
                rate if percent is None else percent,
                flat if fixed is None else fixed,
                costs,
                fee_tax,
                spread,
            ),
        )
        if (
            not all(x.is_finite() for x in (amount, exchange, p, f, c, t, s))
            or min(amount, exchange) <= 0
            or min(p, f, c, t, s) < 0
            or max(p, t) > 100
            or s >= 100
            or (currency == "INR" and s)
        ):
            raise ValueError("Check currency, amounts and rates")
        if any(money(x) != x for x in (amount, c, f)):
            raise ValueError("Use two decimal places")
        charge = money(amount * p / 100 + f)
        fees = charge + money(charge * t / 100)
        received = amount - fees - c
        if currency == "USD":
            inr = money(received * exchange * (1 - s / 100))
            usd = money(received * (1 - s / 100))
        else:
            inr = received
            usd = money(inr / exchange)
        return Settlement(platform, currency, amount, fees, c, exchange, inr, usd)

    def record(
        self, reference: str, client: str, service: str, entry: Settlement
    ) -> bool:
        if (
            not client.strip()
            or not reference.strip()
            or service not in (*SERVICES, "Digital product")
        ):
            raise ValueError("Missing transaction details")
        rows = self.lake.query(
            "INSERT INTO online_revenue VALUES (?,?,?,?,?,?,?,?,?,?,?,default) ON CONFLICT DO NOTHING RETURNING ref",
            (
                reference.strip(),
                client.strip(),
                service,
                entry.platform,
                entry.currency,
                entry.gross,
                entry.fees,
                entry.costs,
                entry.fx,
                entry.net_inr,
                entry.net_usd,
            ),
        )
        return bool(rows)

    @staticmethod
    def compile_document(
        kind: str,
        service: str,
        issuer: str,
        client: str,
        ref: str,
        currency: str,
        quantity: int,
        rate: str,
        issued: date,
        due: date,
        terms: str = "",
    ) -> dict[str, bytes]:
        price = Decimal(rate)
        if (
            kind not in ("Proposal", "Invoice")
            or currency not in ("INR", "USD")
            or quantity < 1
            or not price.is_finite()
            or price <= 0
            or money(price) != price
            or due < issued
            or not all(v.strip() for v in (issuer, client, ref))
        ):
            raise ValueError("Check document fields")
        scope, conditions = SERVICES[service]
        rows = [
            ("Reference", ref),
            ("From", issuer),
            ("Prepared for", client),
            ("Issued", issued.isoformat()),
            (
                "Payment due" if kind == "Invoice" else "Offer valid through",
                due.isoformat(),
            ),
            ("Service", service),
            ("Deliverables", scope),
            ("Engagement requirements", conditions),
            ("Pricing", f"{quantity} x {currency} {price:,.2f}"),
            (
                "Amount due" if kind == "Invoice" else "Proposed fee",
                f"{currency} {money(price * quantity):,.2f}",
            ),
            (
                "Terms",
                terms.strip() or "Confirm scope and applicable taxes in writing.",
            ),
            (
                "Next step",
                "Please include the reference with payment."
                if kind == "Invoice"
                else "Reply with scope approval and your preferred delivery date.",
            ),
        ]
        title = f"MANAS-CIEL | {kind}"
        safe = [(k, html.escape(" ".join(v.split()))) for k, v in rows]
        body = "".join(f"<dt>{k}</dt><dd>{v}</dd>" for k, v in safe)
        web = f'<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{title}</title><style>body{{max-width:680px;margin:5% auto;padding:20px;color:#152743;font:17px/1.5 system-ui}}dt{{color:#036670;font-weight:bold;margin-top:1em}}dd{{margin:0}}</style><h1>{title}</h1><dl>{body}</dl>'
        md = (
            "# "
            + title
            + "\n\n"
            + "\n\n".join(
                f"**{k}**  " + re.sub(r"([\\*_`\[\]])", r"\\\1", v) for k, v in safe
            )
        )
        buf = io.BytesIO()
        styles = getSampleStyleSheet()
        story = [Paragraph(title, styles["Title"]), Spacer(1, 12)]
        for k, v in safe:
            story.extend(
                [
                    Paragraph(f"<b>{k}</b>", styles["Heading4"]),
                    Paragraph(v, styles["BodyText"]),
                ]
            )
        SimpleDocTemplate(
            buf, pagesize=A4, topMargin=36, bottomMargin=36, title=title
        ).build(story)
        return {"md": md.encode(), "html": web.encode(), "pdf": buf.getvalue()}

    @staticmethod
    def outreach(service: str, recipient: str, sender: str) -> dict[str, str]:
        thesis, vignettes, appsec = SERVICES
        pitch, question = {
            thesis: (
                "I help PG researchers document data cleaning and interpret statistical results for MD/MS theses.",
                "Would a short analysis plan for your research question help?",
            ),
            vignettes: (
                "I create original clinical vignette MCQs with referenced explanations for medical learning platforms.",
                "Could I send a sample aligned to your next module?",
            ),
            appsec: (
                "I review API documentation and access policies under written authorization.",
                "Would a sample remediation report help your team evaluate the scope?",
            ),
        }[service]
        hello = "Hello " + recipient.strip() if recipient.strip() else "Hello"
        return {
            "LinkedIn": f"{hello}, {pitch} {question}",
            "Telegram": f"{hello}! {sender} here. {pitch} {question}",
            "Email": f"Subject: {service}\n\n{hello},\n\n{pitch}\n\n{question}\n\nRegards,\n{sender}",
        }

    @staticmethod
    def public_config() -> dict[str, str]:
        config = tomllib.loads(
            Path(__file__).with_name("public.toml").read_text("utf8")
        )
        if not re.fullmatch(
            r"https://github\.com/[A-Za-z0-9-]{1,39}", config["profile"]
        ):
            raise ValueError("Use a public GitHub profile URL")
        return config

    @staticmethod
    def landing(email: str | None = None) -> str:
        settings = OnlineEmpireOps.public_config()
        if email is None:
            email = settings["email"]
        if email and not re.fullmatch(
            r"[a-zA-Z0-9._+-]+@[a-zA-Z0-9.-]+\.[A-Za-z]{2,}", email
        ):
            raise ValueError("Check contact address")
        template = (
            Path(__file__).resolve().parents[1] / "agents" / "portfolio.html"
        ).read_text("utf8")
        cards = "".join(
            f"<article><small>0{i}</small><h2>{html.escape(name)}</h2><p>{html.escape(scope)}</p></article>"
            for i, (name, (scope, _)) in enumerate(SERVICES.items(), 1)
        )
        options = "".join(f"<option>{html.escape(name)}</option>" for name in SERVICES)
        return (
            template.replace("<!--services-->", cards)
            .replace("https://github.com/skillupdateupdate-ctrl", settings["profile"])
            .replace("<!--choices-->", options)
            .replace('data-contact=""', f'data-contact="{email}"')
        )


def manifest(data: bytes) -> list[str]:
    root = fromstring(bounded(data))
    ns = "{http://schemas.android.com/apk/res/android}"
    findings = []
    for e in root.iter():
        for attr in ("debuggable", "allowBackup", "usesCleartextTraffic", "exported"):
            if e.get(ns + attr) == "true":
                findings.append(f"Review {e.tag} {e.get(ns + 'name', '')}: {attr}")
    return findings


def secrets(data: str) -> list[str]:
    bounded(data.encode())
    flags = []
    for i, line in enumerate(data.splitlines(), 1):
        for word in re.findall(r"[A-Za-z0-9_+/=-]{12,}", line):
            entropy = -sum(
                v / len(word) * math.log2(v / len(word)) for v in Counter(word).values()
            )
            if entropy >= 4.2 or re.search(
                "api.?key|secret|token|password", line, re.IGNORECASE
            ):
                flags.append(f"Line {i}: possible credential [REDACTED]")
                break
    return flags


def strip_exif(data: bytes) -> bytes:
    with Image.open(io.BytesIO(bounded(data))) as img:
        if img.width * img.height > 16000000:
            raise ValueError("Image too large")
        clean = img.convert("RGB")
        clean.info.clear()
        buf = io.BytesIO()
        clean.save(buf, "PNG")
        return buf.getvalue()


def audit(findings: list[str], vector: str) -> tuple[float, str, str]:
    if not vector.startswith("CVSS:3.1/"):
        raise ValueError("Use v3.1")
    score = CVSS3(vector).scores()[0]
    body = f"CVSS v3.1 base {score}\n" + "\n".join(findings)
    return (
        score,
        "# Defensive review\n\n"
        + "\n".join("    " + html.escape(line) for line in body.splitlines()),
        "<h1>Defensive review</h1><pre>" + html.escape(body) + "</pre>",
    )


def timeline(bank_info: date, notice_sent: date, received: date) -> dict[str, str]:
    if not bank_info <= notice_sent <= received:
        raise ValueError("Invalid date sequence")
    deadline = bank_info + timedelta(days=30)
    if notice_sent > deadline:
        raise ValueError("Notice outside standard period. Seek counsel.")
    cause = received + timedelta(days=16)
    return {
        "notice by": str(deadline),
        "payment through": str(cause - timedelta(days=1)),
        "cause if unpaid": str(cause),
        "ordinary filing by": str(cause + relativedelta(months=1)),
    }


CHECKLIST = """India · informational only. Verify current rules and jurisdiction with counsel.
BNSS 175(3)
- Document cognizable facts, evidence and police refusal.
- Preserve proof of written escalation by post to SP under 173(4).
- Prepare supported affidavit and application to competent Magistrate.
- Allow for judicial inquiry and police submissions.
CPC Order XXXIX
- Identify suit, jurisdiction, threatened injury and relief under rules 1–2.
- Support prima facie case, balance of convenience and irreparable harm.
- Give notice unless delay defeats purpose and court records reasons.
- For ex parte relief immediately supply required pleadings, affidavits and documents.
- File compliance affidavit same or next day. Track rule 3A disposal effort within 30 days.
"""


def reverify(frame: pd.DataFrame, column: str = "confidence") -> pd.DataFrame:
    """Select uncertain rows in their original order. Unknown scores need review too."""
    if column not in frame or not frame.columns.is_unique:
        raise ValueError("Choose a unique confidence column.")
    raw = frame[column].astype("string").str.strip()
    percent = raw.str.endswith("%", na=False)
    scores = pd.to_numeric(raw.str.removesuffix("%").str.strip(), errors="coerce")
    scores = scores.astype("Float64")
    scores = scores.where(~percent, scores / 100)
    valid = scores.between(0, 1).fillna(False)
    keep = (~valid) | (scores < 0.75)
    return frame.loc[keep].copy()


STAGES = (
    "Qualified",
    "Brief received",
    "Quoted",
    "Approved",
    "Delivered",
    "Paid",
    "Closed",
)


def ugc_quote(
    campaign: str,
    creator_rate: str,
    currency: str = "INR",
    stage: str = "Qualified",
) -> dict[str, str]:
    """Commission comes out of the gross client fee. Preserve the creator's agreed net."""
    campaign = " ".join(campaign.split())
    try:
        rate = Decimal(creator_rate)
    except (TypeError, ValueError, ArithmeticError) as exc:
        raise ValueError("Use a numeric creator rate.") from exc
    if (
        not 1 <= len(campaign) <= 120
        or currency not in ("USD", "INR")
        or stage not in STAGES
        or not rate.is_finite()
        or not 0 < rate <= 10**7
        or rate != money(rate)
    ):
        raise ValueError("Check campaign, rate, currency and stage.")
    gross = money(rate / Decimal("0.80"))
    return {
        "campaign": campaign,
        "currency": currency,
        "stage": stage,
        "creator_net": str(money(rate)),
        "commission_20pct": str(gross - money(rate)),
        "client_fee": str(gross),
    }


def voice_blueprint(provider: str, service: str) -> dict:
    """A provider-neutral design for a consent-based inbound receptionist."""
    if provider not in ("Outpero", "Retell") or service not in SERVICES:
        raise ValueError("Select a listed provider and service.")
    return {
        "provider": provider,
        "deployment": "Design only. Map to current provider fields and verify Telugu support, permissions and cost before activation.",
        "mode": "inbound_only",
        "locale": "te-IN",
        "fallback_locale": "en-IN",
        "recording": False,
        "retain_transcripts": False,
        "service": service,
        "scope": SERVICES[service][0],
        "start": "consent",
        "flow": {
            "consent": {
                "say_te": "నమస్కారం. నేను ఏఐ సహాయకుడిని. మీ ప్రశ్న గురించి మాట్లాడటానికి మీకు సమ్మతమేనా?",
                "say_en": "Hello. I’m an AI assistant. May I help with your service inquiry?",
                "yes": "brief",
                "no": "end",
                "unclear": "handoff",
            },
            "brief": {
                "say_te": "ఏ సేవ కావాలి? వ్యక్తిగత లేదా రోగి వివరాలు చెప్పవద్దు.",
                "say_en": "Which service do you need? Please omit personal and patient information.",
                "in_scope": "confirm",
                "sensitive_or_unclear": "handoff",
            },
            "confirm": {
                "say_te": "మీ అభ్యర్థనను బృందానికి తెలపవచ్చా?",
                "say_en": "May I relay your request to a team member?",
                "yes": "handoff",
                "no": "end",
            },
            "handoff": {"action": "offer_human_transfer", "unavailable": "end"},
            "end": {"action": "end_call"},
        },
        "rules": [
            "Honor a stop request at any time.",
            "Never collect identifiers, credentials, medical details or payment information.",
            "Offer a human on request. Do not promise prices, availability or outcomes.",
        ],
    }


def statutory_dates(
    procedure: str,
    event: date,
    dispatched: date | None = None,
    served: date | None = None,
) -> dict[str, str]:
    """India, ordinary calendar calculations. Court holidays and exceptions need legal review."""
    if procedure == "NI Act 138 / 142":
        if dispatched is None or served is None:
            raise ValueError("Include dispatch and service dates.")
        return timeline(event, dispatched, served)
    if procedure == "BNSS 175(3)":
        return {
            "Escalation to SP under 173(4)": event.isoformat(),
            "Magistrate application": "No fixed waiting period specified in 175(3). Check applicable rules and preserve proof of escalation.",
            "Evidence": "Attach an affidavit supporting the application. The Magistrate considers the police submission and any inquiry found necessary.",
        }
    if procedure == "CPC Order 39":
        return {
            "Ex parte injunction": event.isoformat(),
            "Rule 3(a)": "Immediately deliver or send the required copies by registered post.",
            "Rule 3(b) compliance affidavit": f"On {event} or on {event + timedelta(days=1)}",
            "Rule 3A disposal target": str(event + timedelta(days=30)),
            "Scope": "Court to endeavour to decide the application within 30 days and record reasons for delay. No automatic expiry follows.",
        }
    raise ValueError("Select a listed procedure.")


CVSS_METRICS = {
    "AV": (
        "Attack vector",
        {"N": "Network", "A": "Adjacent", "L": "Local", "P": "Physical"},
    ),
    "AC": ("Attack complexity", {"L": "Low", "H": "High"}),
    "PR": ("Privileges required", {"N": "None", "L": "Low", "H": "High"}),
    "UI": ("User interaction", {"N": "None", "R": "Required"}),
    "S": ("Scope", {"U": "Unchanged", "C": "Changed"}),
    **{
        key: (label, {"N": "None", "L": "Low", "H": "High"})
        for key, label in [
            ("C", "Confidentiality"),
            ("I", "Integrity"),
            ("A", "Availability"),
        ]
    },
}


def cvss_vector(metrics: dict[str, str]) -> str:
    if set(metrics) != set(CVSS_METRICS) or any(
        metrics[key] not in choices for key, (_, choices) in CVSS_METRICS.items()
    ):
        raise ValueError("Select all 8 CVSS v3.1 base metrics.")
    return "CVSS:3.1/" + "/".join(f"{key}:{metrics[key]}" for key in CVSS_METRICS)
