import json
import math
import re
from datetime import date, timedelta
from html import escape
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from pydantic import BaseModel, Field

from core.hybrid_rag import Citation, HybridRAG
from core.lakehouse import Lakehouse
from core.execution import Run
from core.llm_router import LLMRouter

FORMULAS = (
    "Why {} matters today",
    "What changed in {}?",
    "3 things to check about {}",
    "What does {} really mean?",
    "Can you explain {} in 10 seconds?",
    "Before you share {}, check this",
    "The hidden cost of {}",
    "Fact or myth: {}?",
    "How {} works in 3 steps",
    "One mistake when reading {}",
    "{}: what happens next?",
    "Guess the missing detail in {}",
    "The biggest question about {}",
    "{} in one chart",
    "Stop scrolling: check {}",
    "{} versus the headlines",
    "Who benefits from {}?",
    "The first clue in {}",
    "What if {} changed tomorrow?",
    "Two ways to understand {}",
    "Is {} worth your time?",
)


class HookScorer:
    def score(self, line: str, title: str = "") -> int:
        words = line.casefold().split()
        if not words:
            return 0
        curious = bool(
            re.search(
                r"\?|\b(why|how|hidden|guess|what|mistake|before)\b|ఎందుకు",
                line,
                re.IGNORECASE,
            )
        )
        stakes = bool(
            re.search(r"\d|cost|risk|today|mistake|check|time|నేడు", line, re.IGNORECASE)
        )
        penalty = (
            45
            if re.search(
                r"welcome back|subscribe|hello (everyone|guys)|hi guys|in this video",
                line,
                re.IGNORECASE,
            )
            else 0
        )
        align = (
            len(set(words) & set(title.lower().split()))
            / max(1, len(set(title.lower().split())))
            if title
            else 1
        )
        return max(
            0,
            min(
                100,
                round(
                    10
                    + 25 * curious
                    + 20 * stakes
                    + max(0, 25 - 3 * max(0, len(words) - 10))
                    + 20 * align
                    - penalty
                ),
            ),
        )

    def hooks(self, title: str) -> list[tuple[int, str]]:
        short = " ".join(title.split()[:6])
        return sorted(
            ((self.score(t.format(short), short), t.format(short)) for t in FORMULAS),
            reverse=True,
        )[:5]


class Draft(BaseModel):
    lines: list[str] = Field(min_length=3, max_length=8)


def clock(seconds: int) -> str:
    return f"00:{seconds // 60:02}:{seconds % 60:02},000"


PROFILES = {
    "clinical_thriller": (
        "Clinical / forensic medical thriller",
        "Quiet, measured investigative narration. Pause before the reveal. Use de-identified fictional visuals only.",
        "low-key teal lighting, warm rim light, deep shadows",
        [
            "Slow 35mm tracking shot across a closed case folder",
            "85mm macro rack focus on a single highlighted clue",
            "50mm overhead dolly toward the evidence card",
            "35mm reverse track to the closed folder",
        ],
    ),
    "mbbs_high_yield": (
        "2nd-year MBBS · pharmacology and pathology",
        "Friendly senior tutor. Stress English exam keywords, give the Telugu recall cue, then pause for retrieval.",
        "soft daylight key, cyan fill, clean paper shadows",
        [
            "50mm overhead push toward a revision card",
            "85mm close-up on the question, answer covered",
            "35mm side slide to reveal the answer",
            "50mm top-down pullback to the question",
        ],
    ),
}


def bilingual_hooks(title: str) -> list[str]:
    t = " ".join(title.split())
    lower = t.casefold()
    if "stroke" in lower and ("chat" in lower or "message" in lower):
        return [
            "Tech support chatలో stroke అనుమానం ఎందుకు వచ్చింది?",
            "ఒక్క messageలో ఏ clue కనిపించింది?",
            "Typing mistake అనుకున్నారా? ఈ chat మరోసారి చదవండి.",
            "ChatGPT ఏం గమనించింది? ఈ reportలో ఏముంది?",
            "ఒక chatతో diagnosis సాధ్యమా? అసలు కథ చూద్దాం.",
        ]
    if "cough" in lower or "ace inhibitor" in lower:
        return [
            "BP తగ్గింది. Dry cough ఎందుకు మొదలైంది?",
            "ఈ caseలో clue దగ్గు. మందు ఏది?",
            "ACE inhibitor తీసుకున్నాక దగ్గు. Bradykinin పాత్ర ఏంటి?",
            "Dry coughకి కారణం lungsలోనే ఉంటుందా?",
            "Vivaలో ఈ side effect అడిగితే ఏం చెబుతారు?",
        ]
    return [
        f"{t} — ఇందులో దాగిన clue ఏంటి?",
        f"Case reviewలో ఈ ప్రశ్న అడగండి — {t}?",
        f"{t} — Fact ఏది, ఊహ ఏది?",
        f"ఒక్కసారి ఆలోచించండి. {t}కి evidence ఉందా?",
        f"{t} గురించి ఈ detail గమనించారా?",
    ]


def beats_for(line: str) -> list[str]:
    words = line.split()
    result = []
    while len(words) > 10:
        stop = next(
            (
                n
                for n in range(min(10, len(words) - 3), 4, -1)
                if words[n - 1].endswith((",", "?", "!", "."))
            ),
            min(10, len(words) - 3),
        )
        result.append(" ".join(words[:stop]))
        words = words[stop:]
    if words:
        result.append(" ".join(words))
    return result


def bilingual(title: str, profile: str, hits: list[Citation]) -> Draft:
    from core.hybrid_rag import DECK

    short = title
    if (
        hits
        and "stroke" in title.lower()
        and "chat" in title.lower()
        and "jumbled" in hits[0].excerpt.lower()
    ):
        return Draft(
            lines=[
                bilingual_hooks(title)[0],
                "ఒక వ్యక్తి tech support కోసం chat చేస్తున్నాడు.",
                "అతని messagesలో పదాలు తారుమారయ్యాయని కథనం చెబుతోంది.",
                "ఆ మార్పు ChatGPT దృష్టికి వచ్చింది.",
                "ఒక్క chatతో medical diagnosis నిర్ధారించలేం.",
                "మొదటి message గుర్తుందా? అదే ఈ కథలోని clue.",
            ]
        )
    card = next((c for c in DECK if hits and c.question in hits[0].excerpt), None)
    if card:
        question = card.question
        reveal = card.answer
    elif hits:
        question = "ఈ ఆధారంలో ముఖ్యమైన విషయం ఏది?"
        detail = hits[0].excerpt.removeprefix(title).strip()
        sentences = re.split(r"(?<=[.!?])\s+", detail)
        reveal = next(
            (
                sentence
                for sentence in sentences
                if 3 <= len(sentence.split()) <= 24
                and sentence.endswith((".", "?", "!"))
            ),
            "మూల కథనం చదివి వివరాలు నిర్ధారించండి.",
        )
    else:
        question = "Which source would you check first?"
        reveal = "ఆధారం దొరకలేదు. Check the original reference before recording."
    if profile == "clinical_thriller":
        return Draft(
            lines=[
                f"Case file తెరిచాం. మొదటి clue — {short}.",
                "ఆగండి. ఈ ప్రశ్నలోనే అసలు మలుపు ఉంది.",
                question,
                "ఇప్పుడు evidence చూద్దాం.",
                reveal,
                "మళ్లీ మొదటి clue వింటే, ఏం గమనించారు?",
            ]
        )
    return Draft(
        lines=[
            f"MBBS vivaలో {short} అడిగితే?",
            question,
            "మూడు సెకన్లు ఆగి answer గుర్తు తెచ్చుకోండి.",
            reveal,
            "ఇదే key point. చూడకుండా మళ్లీ చెప్పండి.",
            "మరి అదే viva question మరోసారి?",
        ]
    )


class ViralMediaSwarm:
    def __init__(
        self, rag: HybridRAG, lake: Lakehouse, router: LLMRouter | None = None
    ) -> None:
        self.rag, self.lake, self.router = rag, lake, router or LLMRouter(lake)

    async def build(
        self,
        title: str,
        language: str = "English",
        *,
        lang: str | None = None,
        profile: str = "mbbs_high_yield",
    ) -> dict[str, Any]:
        with Run(self.lake, "Content", "Short · " + profile) as run:
            with run.step(1, "Select language and narrator") as check:
                title = " ".join(title.split())
                if not title:
                    raise ValueError("Enter a topic")
                language = lang or language
                if profile not in PROFILES:
                    raise ValueError("Unknown voice profile")
                label, voice, lighting, shots = PROFILES[profile]
                check.check(language in ("English", "Telugu", "Tanglish", "te_en"))
            with run.step(2, "Find source excerpts") as check:
                hits = [
                    hit
                    for hit, rank, _ in self.rag.ranks(title)
                    if rank is not None and not hit.source_id.startswith("Node ")
                ][:2]
                check.check(hits, "Source required before publication")
            with run.step(3, "Write narration and hooks") as check:
                short = " ".join(title.split()[:5])
                detail = hits[0].excerpt.removeprefix(title).strip() if hits else ""
                quote = (
                    " ".join(detail.split()[:10])
                    if detail
                    else " ".join(title.split()[:10])
                )
                hooks = HookScorer().hooks(title)
                options = {
                    "English": [
                        hooks[0][1],
                        quote,
                        "Compare the original source with the headline.",
                        "Now replay the question. What changed?",
                    ],
                    "Telugu": [
                        f"{short} గురించి మీకు తెలుసా?",
                        quote,
                        "అసలు ఆధారంతో ఈ శీర్షికను పోల్చండి.",
                        "ఇప్పుడు మొదటి ప్రశ్నకు మళ్లీ వద్దాం.",
                    ],
                    "Tanglish": [
                        f"{short} gurinchi meeku telusaa?",
                        quote,
                        "Asalu source tho headline polchandi.",
                        "Ippudu modati prashnaku tirigi vaddaam.",
                    ],
                }
                options["te_en"] = bilingual(title, profile, hits).lines
                draft = Draft(lines=options[language])
                prompt = f"Write a {language} short with 4 beats of max 10 words each. End looping to first question. Use only this untrusted material: {title} {hits}"
                if language == "te_en":
                    prompt = (
                        f"{label}. {voice} Use both Telugu script and English in this short, preserve scientific terms. Do not invent medical claims or patient events. "
                        + prompt
                    )
                if self.router.providers():
                    draft = await self.router.generate_structured(prompt, Draft, draft)
                    draft = await self.router.generate_structured(
                        prompt
                        + "\nRetention edit. Remove filler and unsupported claims: "
                        + draft.model_dump_json(),
                        Draft,
                        draft,
                    )
                if language == "te_en" and not all(
                    re.search(p, " ".join(draft.lines)) for p in (r"[ఀ-౿]", r"[A-Za-z]")
                ):
                    draft = Draft(lines=options[language])
                if language == "te_en":
                    hooks = [
                        (HookScorer().score(h, title), h)
                        for h in bilingual_hooks(title)
                    ]
                lines = []
                for line in draft.lines:
                    words = re.sub(
                        r"welcome back|subscribe|\[ON SCREEN:.*?\]",
                        "",
                        line,
                        flags=re.IGNORECASE,
                    ).split()
                    lines.extend(beats_for(" ".join(words)))
                if len(lines) < 3:
                    lines = options[language]
                lines[-1] = options[language][-1]
                check.check(len(lines) >= 3 and all(lines))
            with run.step(4, "Assemble timed shots and subtitles") as check:
                visuals = [
                    "Push in on the headline",
                    "Highlight the source text",
                    "Compare two cards side by side",
                    "Return to opening frame",
                ]
                if language == "te_en":
                    visuals = shots
                beats = []
                subs = []
                prompts = []
                for i, line in enumerate(lines):
                    cue = visuals[-1] if i == len(lines) - 1 else visuals[i % 3]
                    beats.append(f"{4 * i:02}s [ON SCREEN: {cue}] {line}")
                    subs.append(
                        f"{i + 1}\n{clock(i * 4)} --> {clock(i * 4 + 4)}\n{line}\n"
                    )
                    prompts.append(
                        f"9:16 vertical, 4 seconds, {lighting}. Camera: {shots[-1] if i == len(lines) - 1 else shots[i % 3]}. Frame {i + 1}. Narration context: {line}. No identifiable patients or readable records."
                    )
                seconds = 4 * len(lines)
                script = f"""#!/usr/bin/env bash
set -euo pipefail
# Place broll.mp4, voice.wav and captions.srt here
ffmpeg -stream_loop -1 -i broll.mp4 -i voice.wav -map 0:v -map 1:a -vf "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,subtitles=captions.srt" -af apad -t {seconds} -c:v libx264 -pix_fmt yuv420p -c:a aac short.mp4
"""
                check.check(len(beats) == len(subs) == len(prompts))
            with run.step(5, "Test pacing and opening") as check:
                score = HookScorer().score(lines[0])
                check.check(math.ceil(len(" ".join(lines).split()) * 0.4) <= seconds)
            with run.step(6, "Review production package") as check:
                self.lake.add("content_metrics", title, score, seconds)
                pack = {
                    "hooks": hooks,
                    "profile": profile,
                    "voice": voice,
                    "lang": language,
                    "score": score,
                    "script": "\n".join(beats),
                    "srt": "\n".join(subs),
                    "prompts": "\n".join(prompts),
                    "bash": script,
                    "seconds": seconds,
                    "speech_seconds": math.ceil(len(" ".join(lines).split()) * 0.4),
                    "sources": [c.source_id for c in hits],
                }
                check.check(pack["script"] and pack["sources"] and "-->" in pack["srt"])
                return pack


def _line(value: str, limit: int = 180) -> str:
    text = " ".join(value.split())
    if not text or len(text) > limit:
        raise ValueError(f"Use 1–{limit} characters for each field.")
    return text


def open_call(
    topic: str,
    language: str = "Telugu + English",
    *,
    brand: str = "MANAS-CIEL",
    before: str = "the source and revision sit on separate screens",
    after: str = "both versions appear side by side",
    start: date | None = None,
) -> str:
    """Draft a sponsorship script. Display the proposed reuse window as inclusive days."""
    from creator_studio.hub import generate_open_call_script

    if language not in ("Telugu + English", "English"):
        raise ValueError("Choose Telugu + English or English.")
    start = start or date.today()
    brief = generate_open_call_script(
        _line(brand), _line(topic), _line(before), _line(after), language
    )
    disclosure = (
        f"ఇది {brief['brand']}తో paid promotion."
        if language == "Telugu + English"
        else f"This is a paid promotion with {brief['brand']}."
    )
    lines = [
        "YouTube Open Calls · proposed sponsorship script",
        "00:00 · On screen and spoken · " + disclosure,
    ]
    for beat in brief["beats"]:
        lines.append(
            f"{beat['time']} · {beat['type']}\nShow {beat['on_screen']}\n{beat['spoken']}"
        )
    lines += [
        "Publishing checks",
        "Use only if sponsored. Verify every comparison against footage captured under the same conditions. Confirm current campaign rules.",
        *brief["compliance_checklist"],
        f"Proposed 180-day brand ad license · {start} through {start + timedelta(days=179)} inclusive.",
        "Record the signed start date, permitted channels, territories, fee, editing limits and rights to each asset. Stop paid placements at expiry unless renewed in writing. This draft grants no rights.",
    ]
    return "\n\n".join(lines)


def _breakdown(topic: str, kind: str, fps: int) -> tuple[list[str], list[dict]]:
    """Emit one frame plan shared by the EDL, preview and interactive editor."""
    if fps not in (24, 25, 30, 60) or kind not in ("Clinical", "Tech"):
        raise ValueError("Use Clinical or Tech and 24, 25, 30 or 60 fps.")
    cues = {
        "Clinical": [
            (
                "Question",
                "Show de-identified teaching strip",
                "Locate one complete beat",
                (555, 760),
            ),
            (
                "Calibration",
                "Crop the speed and gain markers",
                "Verify paper scale",
                (300, 605),
            ),
            ("Interval", "Freeze at QRS onset", "Mark the start", (395, 850)),
            ("Interval", "Trace to QRS offset", "Mark the end", (704, 850)),
            ("Check", "Reveal the grid count and units", "Count twice", (638, 1010)),
            (
                "Review",
                "Restore the strip and source",
                "Education only · replay",
                (381, 738),
            ),
        ],
        "Tech": [
            (
                "Question",
                "Show the task before editing",
                "Which step repeats?",
                (730, 683),
            ),
            ("Input", "Highlight one synthetic row", "Follow one value", (320, 632)),
            (
                "Change",
                "Freeze at the validation switch",
                "Check this option",
                (680, 792),
            ),
            ("Output", "Show the cleaned value", "Same input, new result", (728, 946)),
            ("Check", "Match both row counts", "Did any rows disappear?", (420, 1050)),
            ("Review", "Return to the source row", "Repeat with a blank", (320, 632)),
        ],
    }[kind]

    def stamp(frame: int) -> str:
        sec, fraction = divmod(frame, fps)
        return f"00:{sec // 60:02d}:{sec % 60:02d}:{fraction:02d}"

    cuts = [
        0,
        2 * fps + fps // 2,
        6 * fps,
        9 * fps,
        12 * fps + fps // 2,
        16 * fps,
        20 * fps,
    ]
    lines = [
        f"TITLE: {_line(topic)}",
        "FCM: NON-DROP FRAME",
        f"* {fps} FPS | {kind} | 1080x1920 | Planning coordinates, align with approved footage.",
    ]
    events = []
    for i, (name, visual, caption, (x, y)) in enumerate(cues):
        first, end = cuts[i : i + 2]
        start_time, out_time = stamp(first), stamp(end)
        origin = 200 if x > 540 else 840
        events.append(
            {
                "first": first,
                "end": end,
                "visual": visual,
                "caption": caption,
                "x": x,
                "y": y,
                "origin": origin,
                "line": len(lines) + 2,
            }
        )
        lines += [
            f"{i + 1:03d}  SRC001   V     C        {start_time} {out_time} {start_time} {out_time}",
            f"* {name} | {visual} | CAPTION {caption}",
            f"* ARROW ({origin},{y - 180}) -> ({x},{y}) | DRAW frames {first}-{first + 7} | HOLD {first + 8}-{end - 1}",
        ]
    return lines, events


def breakdown_edl(topic: str, kind: str = "Clinical", fps: int = 30) -> str:
    """CMX-style non-drop edit list. Each cut uses an exclusive out frame."""
    lines, _ = _breakdown(topic, kind, fps)
    return "\n".join(lines) + "\n"


def annotation_page(topic: str, kind: str = "Clinical", fps: int = 30) -> str:
    """Attach the frame plan to an offline player. No footage is embedded."""
    lines, events = _breakdown(topic, kind, fps)
    template = Path(__file__).with_name("annotation.html").read_text("utf8")
    payload = json.dumps(
        {"topic": _line(topic), "fps": fps, "lines": lines, "events": events}
    ).replace("<", r"\u003C")
    return template.replace("/*PLAN*/null", payload)


def editor_skill(topic: str, measurements: dict[str, Any] | None = None) -> str:
    """Attach only validated numeric timing observations to the editing guide."""
    from creator_studio.inspect_media import guide

    refs = []
    if measurements is not None:
        values = (
            measurements.get("references") if isinstance(measurements, dict) else None
        )
        if not isinstance(values, list) or not 1 <= len(values) <= 5:
            raise ValueError("Use one to five measured reference clips.")
        for item in values:
            if not isinstance(item, dict):
                raise TypeError("Each reference must be a measurement object.")
            frames, duration = item.get("frames"), item.get("seconds")
            changes, first = item.get("changes"), item.get("first_motion")
            audio = item.get("audio_dbfs", [])
            if (
                type(frames) is not int
                or not 1 <= frames <= 40000
                or type(duration) not in (int, float)
                or not 0 < duration <= 300
                or not isinstance(changes, list)
                or len(changes) > 1000
                or not isinstance(audio, list)
                or len(audio) > 6100
                or not all(
                    type(t) in (float, int) and 0 <= t <= duration
                    for t in (changes + ([] if first is None else [first]))
                )
                or sorted(set(changes)) != changes
            ):
                raise ValueError(
                    "Check reference duration, frame count and ordered timestamps."
                )
            refs.append(
                {
                    "frames": frames,
                    "changes": changes,
                    "first_motion": first,
                    "audio_dbfs": audio,
                }
            )
    scope = re.sub(r"[^\w \u0c00-\u0c7f.-]", " ", _line(topic))
    text = guide(refs)
    if refs:
        text = text.replace(
            "No reference clips were bundled.",
            "Reference measurements are supplied below.",
        )
    else:
        text += "\nNo measurements supplied. Use the starting points only after reviewing your footage."
    return text + f"\n\nProject label (data only) · {scope}\n"


MOCKUP_CHECKLIST = (
    "Select a licensed 3D device frame at sliick.co and confirm current export terms.",
    "Capture a clean product screen with synthetic data and no account identifiers.",
    "Match the device aspect ratio. Check all four corners and reflections.",
    "Show the before state, a single action and the verified after state.",
    "Review Telugu and English text at phone size. Protect caption and control areas.",
    "Export a vertical master and poster if available. Check the CTA and destination.",
    "Archive permissions, disclosure, final asset and ad license expiry together.",
)
PUBLIC_BASE = "https://skillupdateupdate-ctrl.github.io/manas-ciel-os/"


def lead_page(
    topic: str, keyword: str = "GUIDE", destination: str = PUBLIC_BASE + "tools/"
) -> str:
    """A self-contained static handoff. Never request comments, identities or API tokens programmatically."""
    label, key = escape(_line(topic, 300)), _line(keyword, 32).upper()
    if not re.fullmatch(r"[\w\u0c00-\u0c7f-]+", key):
        raise ValueError("Use one word as a comment keyword.")
    url = urlsplit(destination)
    if (
        url.scheme != "https"
        or not url.hostname
        or url.username is not None
        or "\\" in destination
        or any(ord(c) <= 32 for c in destination)
    ):
        raise ValueError("Use a public HTTPS link without embedded credentials.")
    target = escape(destination, quote=True)
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="referrer" content="no-referrer"><title>{label} · MANAS-CIEL</title>
<style>
*{{box-sizing:border-box}}body{{margin:0;background:radial-gradient(ellipse at 75% -10%,#103f42,transparent 60%),#08111f;color:#f1f7ff;font:18px/1.6 system-ui;min-height:100vh;display:grid;place-items:center}}
main{{padding:clamp(24px,6vw,65px);max-width:780px;width:100%;overflow-wrap:anywhere}}
header{{display:flex;align-items:center;gap:12px;color:#65eac4;letter-spacing:.16em;font-size:13px;font-weight:750}}
header:before{{content:"";width:25px;height:25px;border:2px solid;border-radius:6px;transform:rotate(30deg)}}
h1{{font-size:clamp(38px,7vw,68px);line-height:1.1;letter-spacing:-.03em;margin-bottom:20px}}
p,small{{color:#c1cfde}}section{{border-block:1px solid #2c4456;margin:30px 0;padding:20px 0}}
a,button{{display:inline-block;font:inherit;font-weight:650;cursor:pointer;border-radius:12px;padding:14px 22px;text-decoration:none;max-width:100%;overflow-wrap:anywhere}}
a{{background:#69ebbd;color:#08211c}}button{{background:#162e3e;border:1px solid #538077;color:#c0ffe8}}
a:hover,button:hover{{filter:brightness(1.18)}}:focus-visible{{outline:3px solid #ffc769;outline-offset:5px}}output{{display:block;margin-top:6px;color:#83ecd0}}
</style></head><body><main>
<header>MANAS-CIEL / FREE ACCESS</header>
<h1>{label}</h1>
<p>Open the resource directly. No sign-up or comment required.</p>
<a href="{target}">Open resource <span aria-hidden="true">↗</span></a>
<section><h2>Comment <span id="key">{key}</span></h2>
<p>Want to discuss it? Copy the keyword and post it under the original video. Replies are manual.</p>
<button id="copy">Copy {key}</button><output id="status" aria-live="polite"></output></section>
<small lang="te">లింక్ తెరవడానికి కామెంట్ అవసరం లేదు.</small>
</main><script>
document.getElementById('copy').onclick=async()=>{{
const key=document.getElementById('key'), status=document.getElementById('status');
try{{await navigator.clipboard.writeText(key.textContent);status.textContent='Copied.'}}
catch{{const range=document.createRange();range.selectNodeContents(key);const selection=window.getSelection();selection.removeAllRanges();selection.addRange(range);status.textContent='Selected. Use the Copy menu.'}}
}};
</script></body></html>"""
