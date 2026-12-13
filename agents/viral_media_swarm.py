import math
import re
from typing import Any

from pydantic import BaseModel, Field

from core.hybrid_rag import Citation, HybridRAG
from core.lakehouse import Lakehouse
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
                r"\?|\b(why|how|hidden|guess|what|mistake|before)\b|ఎందుకు", line, re.I
            )
        )
        stakes = bool(
            re.search(r"\d|cost|risk|today|mistake|check|time|నేడు", line, re.I)
        )
        penalty = (
            45
            if re.search(
                r"welcome back|subscribe|hello (everyone|guys)|hi guys|in this video",
                line,
                re.I,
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
        title = " ".join(title.split())
        if not title:
            raise ValueError("Enter a topic")
        language = lang or language
        if profile not in PROFILES:
            raise ValueError("Unknown voice profile")
        label, voice, lighting, shots = PROFILES[profile]
        hits = [
            hit
            for hit, rank, _ in self.rag.ranks(title)
            if rank is not None and not hit.source_id.startswith("Node ")
        ][:2]
        short = " ".join(title.split()[:5])
        detail = hits[0].excerpt.removeprefix(title).strip() if hits else ""
        quote = (
            " ".join(detail.split()[:10]) if detail else " ".join(title.split()[:10])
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
                f"{short} pathi theriyuma?",
                quote,
                "Original source oda headline compare pannunga.",
                "Ippo mudhal kelvikku thirumbalaam.",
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
            hooks = [(HookScorer().score(h, title), h) for h in bilingual_hooks(title)]
        lines = []
        for line in draft.lines:
            words = re.sub(
                r"welcome back|subscribe|\[ON SCREEN:.*?\]", "", line, flags=re.I
            ).split()
            lines.extend(beats_for(" ".join(words)))
        if len(lines) < 3:
            lines = options[language]
        lines[-1] = options[language][-1]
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
            subs.append(f"{i + 1}\n{clock(i * 4)} --> {clock(i * 4 + 4)}\n{line}\n")
            prompts.append(
                f"9:16 vertical, 4 seconds, {lighting}. Camera: {shots[-1] if i == len(lines) - 1 else shots[i % 3]}. Frame {i + 1}. Narration context: {line}. No identifiable patients or readable records."
            )
        seconds = 4 * len(lines)
        script = f"""#!/usr/bin/env bash
set -euo pipefail
# Place broll.mp4, voice.wav and captions.srt here
ffmpeg -stream_loop -1 -i broll.mp4 -i voice.wav -map 0:v -map 1:a -vf "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,subtitles=captions.srt" -af apad -t {seconds} -c:v libx264 -pix_fmt yuv420p -c:a aac short.mp4
"""
        score = HookScorer().score(lines[0])
        self.lake.add("content_metrics", title, score, seconds)
        return dict(
            hooks=hooks,
            profile=profile,
            voice=voice,
            lang=language,
            score=score,
            script="\n".join(beats),
            srt="\n".join(subs),
            prompts="\n".join(prompts),
            bash=script,
            seconds=seconds,
            speech_seconds=math.ceil(len(" ".join(lines).split()) * 0.4),
            sources=[c.source_id for c in hits],
        )
