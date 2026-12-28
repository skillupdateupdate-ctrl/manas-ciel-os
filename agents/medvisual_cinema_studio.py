"""Educational storyboards and release checks. No external generation or publication."""

from __future__ import annotations

import hashlib
import io
import json
import re
import unicodedata
from dataclasses import asdict, dataclass
from pathlib import Path
from urllib.parse import quote_plus
from zipfile import ZIP_DEFLATED, ZipFile

NOTICE = "Educational Only — Not Medical Advice"
MODES = {
    "cutaway": "3D anatomy & clean procedure",
    "sakuga": "Original sakuga battle",
    "history": "History of medicine",
    "debate": "తెలుగు + English debate",
    "mcq": "Diagram MCQ",
    "mystery": "Rapid-fire mysteries",
    "what_if": "G · What if? Physiology",
}
TRACKS = {
    "NEET Inter (11th/12th)": "Draw one arrow from cause to effect. Say the name of each structure before explaining its function.",
    "NEET UG": "Predict the direction of change before revealing the answer. Distinguish the stimulus from the response.",
    "NEET PG": "Separate normal physiology from a possible source of measurement error. No single visual sign establishes a diagnosis.",
    "PhD": "Identify the measured variable and one confounder. Compare a rival explanation with a prediction that could disprove it.",
    "Medical History Evolution": "Compare the earliest observation with the instrument that made it measurable. Check dates against primary records.",
    "Clean Medical Procedures": "Explain the purpose of a noninvasive measurement on a model. Show equipment and signal quality without patient footage.",
}
REFERENCES = ("NCERT", "KD Tripathi", "Robbins", "Harrison", "PubMed")
SOURCES = {
    "YouTube channel monetization": "https://support.google.com/youtube/answer/1311392",
    "YouTube AI disclosure": "https://support.google.com/youtube/answer/14328491",
    "Advertiser guidelines": "https://support.google.com/youtube/answer/6162278",
    "Medical misinformation": "https://support.google.com/youtube/answer/13813322",
    "Automatic dubbing": "https://support.google.com/youtube/answer/15569972",
    "NMC ethics, sections 6.1 and 7.17": "https://www.nmc.org.in/page/rules-regulations-rules-regulations-of-erstwhile-mci-code-of-medical-ethics-regulations-2002",
    "NMC notices": "https://www.nmc.org.in/circulars-notices-nmc",
    "NMC Gazette": "https://www.nmc.org.in/e-gazette-nmc",
}
NMC_NOTE = "October 2026 NMC update unverified. Review current notices and medical evidence with a qualified reviewer. These checks cannot certify approval or monetization."
CHECKLIST = """Use your own render, a licensed stock clip or a Wikimedia Commons file with verified reuse terms.
1. Save creator, asset page, license URL, version, retrieval date and an archived proof of permission.
2. Confirm commercial use, adaptations, attribution, share-alike conditions and any releases required. Royalty-free assets still have license terms.
3. For 3D assets, verify mesh, texture and animation rights separately. Use only synthetic models, with no patient details.
4. Record original narration and explain each diagram. Avoid reposts and repetitive automated compilations. Confirm each factual claim against a primary source.
5. For Auto-Dubbing, use the English track alone. Keep one speaker at a time. Leave a pause between question and reveal. Review English, Telugu and Hindi terminology with fluent speakers before release. Availability depends on the video and channel.
6. Add disclosure, accessibility captions, references and all required credits before publishing.
"""
# Each row is a hand-authored concept, question, explanation and shot specification.
RAPID = [
    (
        "pupil",
        "Why does the pupil shrink in bright light?",
        "A reflex tightens the circular iris muscle. Less light reaches the retina.",
        "Macro view of a teal iris. Narrow the central aperture as a beam brightens.",
    ),
    (
        "ear",
        "What is the job of the tiny ear bones?",
        "They transmit vibrations from the eardrum to the inner ear. They help transfer sound from air into fluid.",
        "Track a pressure wave through a simplified three-link ossicle model.",
    ),
    (
        "lung",
        "Why does air enter when the diaphragm moves down?",
        "Chest volume increases. Pressure inside the lungs falls below the pressure outside.",
        "Lower a curved diaphragm. Expand two air chambers. Show inward arrows.",
    ),
    (
        "valve",
        "What is holding a heart valve shut?",
        "A pressure difference pushes the leaflets together. This limits backward flow.",
        "Follow blue flow toward the valve. Close both leaflets as the pressure reverses.",
    ),
    (
        "reflex",
        "Why does the knee kick after a tap?",
        "A brief stretch activates muscle spindles. A spinal reflex makes the thigh muscle contract.",
        "Trace a sensory signal to a spinal relay and a motor signal back.",
    ),
    (
        "lens",
        "Why does the eye lens round up for near vision?",
        "The ciliary muscle contracts. Tension on the lens fibers decreases, so the lens curves more.",
        "Zoom into a flexible lens. Relax the suspending fibers and thicken the center.",
    ),
    (
        "nerve",
        "What is the purpose of myelin?",
        "It insulates parts of a nerve fiber. The electrical signal is regenerated at gaps between these segments.",
        "Move a gold spark between nodes on a segmented blue nerve fiber.",
    ),
    (
        "heat",
        "Why does evaporating sweat cool the skin?",
        "Evaporation requires energy. Water takes some of that energy from the skin as heat.",
        "Show a water droplet on a synthetic surface and individual particles lifting away.",
    ),
    (
        "kidney",
        "Why does the body make less urine during dehydration?",
        "More antidiuretic hormone helps the kidneys return more water to the circulation.",
        "Move water icons through channels from a collecting duct into surrounding tissue.",
    ),
    (
        "oxygen",
        "What is the difference between oxygen content and saturation?",
        "Saturation is the fraction of occupied binding sites. Oxygen content also depends on how much hemoglobin is present.",
        "Compare two rows with equal fractions filled but different total numbers of sites.",
    ),
]
STORIES = {
    "cutaway": (
        "What makes a heart valve close?",
        [
            (
                "valve",
                "Can a valve move without a motor?",
                "Watch a simplified two-leaflet valve in a transparent teaching model.",
                "Start on a cutaway model of the left heart. Isolate the mitral valve.",
            ),
            (
                "valve",
                "Which way does flow go?",
                "During filling, pressure in the left atrium exceeds pressure in the ventricle. The leaflets open.",
                "Pan down through open leaflets. Use cyan particles for forward flow.",
            ),
            (
                "valve",
                "What changes when the ventricle contracts?",
                "Ventricular pressure rises above atrial pressure. The leaflets come together.",
                "Hold the camera still. Stop the forward particles as leaflets meet.",
            ),
            (
                "ear",
                "How can we observe the cycle?",
                "A stethoscope carries vibrations. An ultrasound image can show valve movement.",
                "Transition to an original stethoscope and a simulated ultrasound display on a teaching bench.",
            ),
        ],
    ),
    "sakuga": (
        "The race for one receptor",
        [
            (
                "receptor",
                "One docking site. Two rivals.",
                "Meet Luma, the activator, and Velo, a reversible blocker. Both seek the same receptor.",
                "Draw two original geometric rivals. Luma is a gold kite, Velo a turquoise shield. Wide anticipation pose.",
            ),
            (
                "signal",
                "Luma reaches the site first.",
                "In this simplified model, an agonist binds and activates the receptor.",
                "Use hand-drawn speed lines, a fast push-in and an amber signal pulse at contact.",
            ),
            (
                "block",
                "Velo takes the opening.",
                "When the agonist leaves, a competitive antagonist can bind without activating the receptor.",
                "Hold on the vacant site. Arc the shield into place. Freeze the signal ring.",
            ),
            (
                "receptor",
                "Is the blockade permanent?",
                "No. In a simple reversible system, increasing agonist concentration can overcome competitive antagonism.",
                "Pull out to a population of binding sites. Show reversible occupancy, with no combat injuries.",
            ),
        ],
    ),
    "history": (
        "From paper tube to stethoscope",
        [
            (
                "ear",
                "How did a paper tube change medicine?",
                "In 1816, a rolled paper tube helped make indirect listening possible.",
                "A sepia desk and rolled paper. No historical likeness or human reenactment.",
            ),
            (
                "wave",
                "What travelled through the tube?",
                "Mechanical vibrations moved through the air column. The tube guided sound toward the listener.",
                "Follow expanding pressure bands through a hollow cross section.",
            ),
            (
                "ear",
                "Why use two earpieces?",
                "Later designs carried sound to both ears. The chest piece and tubing shape which frequencies reach the listener.",
                "Match-cut a wooden tube to the branching form of a modern stethoscope.",
            ),
            (
                "oxygen",
                "What does a modern sensor measure instead?",
                "A pulse oximeter uses light absorption by oxygenated and deoxygenated hemoglobin to estimate saturation.",
                "Compare two wavelengths in a transparent optical sensor on a bench model.",
            ),
        ],
    ),
    "debate": (
        "Binding or activation?",
        [
            (
                "receptor",
                "Luma · తాళం సరిపోతే చాలు కదా?",
                "Velo · Does fitting the receptor mean the drug must activate it?",
                "Place two original talking geometric shapes on opposite sides of the receptor.",
            ),
            (
                "signal",
                "Luma · నేను బంధించి సంకేతం ఇస్తాను.",
                "Velo · An agonist binds and activates the receptor.",
                "Track one gold triangle attaching to a receptor. A signal ring travels downward.",
            ),
            (
                "block",
                "Velo · నేను బంధించినా సంకేతం ఇవ్వను.",
                "Luma · A neutral antagonist can bind without triggering that signal.",
                "Show a teal blocker occupying the same site and an inactive signal marker.",
            ),
            (
                "receptor",
                "Luma · అయితే రెండూ వేర్వేరా?",
                "Velo · Yes. Affinity describes binding. Efficacy describes the ability to produce a response.",
                "Separate binding and response as two clear icons. Hold for a recap.",
            ),
        ],
    ),
}
DEBATE_EN = [
    (
        "Luma. Is a perfect fit enough?",
        "Velo. Does fitting a receptor mean the drug must activate it?",
    ),
    (
        "Luma. I bind and send a signal.",
        "Velo. An agonist binds and activates the receptor.",
    ),
    (
        "Velo. I can bind without sending a signal.",
        "Luma. A neutral antagonist can occupy the same site without activating it.",
    ),
    (
        "Luma. So these are different properties?",
        "Velo. Yes. Affinity describes binding. Efficacy describes the ability to produce a response.",
    ),
]
QUESTIONS = [
    (
        "lung",
        "Which change starts a normal quiet inhalation?",
        "A. Diaphragm contracts   B. Lung volume falls   C. Airway pressure rises",
        "A. The diaphragm descends and thoracic volume increases.",
        "As pressure falls, air enters. A reduction in volume would favor expiration.",
    ),
    (
        "nerve",
        "Where does a myelinated axon regenerate its action potential?",
        "A. Myelin sheath   B. Nodes of Ranvier   C. Synaptic vesicles",
        "B. Voltage-gated channels are concentrated at the nodes.",
        "Myelin reduces current loss between nodes. It does not regenerate the signal.",
    ),
    (
        "oxygen",
        "Which can reduce oxygen content despite normal saturation?",
        "A. Lower hemoglobin   B. More hemoglobin   C. More occupied sites",
        "A. Less hemoglobin means fewer available oxygen binding sites.",
        "A percentage alone does not tell you the total amount of oxygen carried.",
    ),
    (
        "block",
        "Which finding fits ideal reversible competitive antagonism?",
        "A. Lower maximum only   B. Higher potency   C. Parallel shift to the right",
        "C. More agonist is needed for the same response.",
        "At equilibrium in this model the maximum response can still be reached.",
    ),
    (
        "ear",
        "What did the first stethoscope principally transmit?",
        "A. Light   B. Sound   C. Electrical current",
        "B. A hollow tube conducted sound.",
        "Auscultation uses vibrations. A light sensor measures a different physical signal.",
    ),
    (
        "oxygen",
        "Which signal is used in pulse oximetry?",
        "A. Sound alone   B. Skin temperature   C. Pulsatile light absorption",
        "C. The device compares changes in light absorption at different wavelengths.",
        "Motion and poor perfusion can affect the measurement. Interpret it with clinical context.",
    ),
]


@dataclass(frozen=True)
class Beat:
    start: int
    end: int
    diagram: str
    hook: str
    reveal: str
    visual: str
    english: str


@dataclass(frozen=True)
class Story:
    mode: str
    track: str
    title: str
    beats: tuple[Beat, ...]
    source: str
    commentary: str = ""
    production_note: str = ""

    @property
    def script(self):
        return (
            "\n\n".join(
                f"{clock(b.start)} – {clock(b.end)}  {b.hook}\n{b.reveal}"
                for b in self.beats
            )
            + "\n\n"
            + self.commentary
            + "\n"
            + NOTICE
        )


def clock(seconds):
    return f"{seconds // 60:02d}:{seconds % 60:02d}"


def build_story(
    mode: str,
    track: str,
    source: str = "PubMed",
    citation: str = "",
    commentary: str = "",
    production_note: str = "",
) -> Story:
    if mode not in MODES or track not in TRACKS or source not in REFERENCES:
        raise ValueError("Select a visual mode, audience and source category.")
    if mode == "what_if":
        title = "What if you could follow one breath up a mountain?"
        rows = [
            (
                "altitude",
                "What if you carried a litre of air up a mountain?",
                "Imagine sampling one litre at each height, at the same temperature. Count the oxygen molecules.",
                "Compare two equal volumes in a pressure chamber. Label this a thought experiment.",
            ),
            (
                "altitude",
                "Does the oxygen percentage fall?",
                "Dry air still contains about 21 percent oxygen. The total pressure falls with altitude.",
                "Separate mole fraction from pressure with two labeled gauges.",
            ),
            (
                "altitude",
                "What changes in your next breath?",
                "At lower pressure, each litre contains fewer molecules. That includes fewer oxygen molecules.",
                "Animate the ideal gas relation at fixed volume and temperature.",
            ),
            (
                "altitude",
                "Can you estimate the difference?",
                "At a hypothetical 600 millimetres of mercury, dry oxygen pressure is about 126, versus 160 at 760.",
                "Show the multiplication and pressure units. These are dry air values.",
            ),
            (
                "lung",
                "Is that the pressure inside your lungs?",
                "No. Water vapour and gas exchange change the partial pressures in the air sacs.",
                "Zoom into clean alveolar diagrams. Distinguish dry, inspired and alveolar gas.",
            ),
            (
                "nerve",
                "How does your body notice?",
                "Peripheral chemoreceptors respond to falling arterial oxygen pressure and stimulate ventilation.",
                "Trace the sensory path from the carotid bodies to breathing centres.",
            ),
            (
                "lung",
                "What if you breathe faster and deeper?",
                "Higher alveolar ventilation can lower arterial carbon dioxide. Acclimatisation takes time and varies.",
                "Show breaths, then pause on a carbon dioxide arrow. Avoid a training challenge.",
            ),
            (
                "altitude",
                "Now compare those two litres again.",
                "The fraction stayed nearly fixed. Pressure changed the count. Explain the difference to a friend.",
                "Return to the original two samples and reveal the comparison.",
            ),
        ]
    elif mode == "mystery":
        title = "Ten body mysteries in two minutes"
        rows = RAPID
    elif mode == "mcq":
        key, q, options, correct, why = QUESTIONS[list(TRACKS).index(track)]
        title = q
        rows = [
            (
                key,
                q,
                options,
                "Draw a clean two-dimensional diagram. Leave the answer hidden.",
            ),
            (
                key,
                "Pause and trace the arrows.",
                correct,
                "Highlight the relevant structure in mint, then reveal the correct option.",
            ),
            (
                key,
                "Why does it work?",
                why,
                "Replay the mechanism once with a single moving arrow.",
            ),
            (
                key,
                "Comment NOTES",
                "A study prompt is also included in the description.",
                "Show a clean revision card with the verified textbook or PubMed reference.",
            ),
        ]
    else:
        title, rows = STORIES[mode]
    beats = []
    for i, (diagram, hook, reveal, scene) in enumerate(rows):
        english = " ".join(DEBATE_EN[i]) if mode == "debate" else hook + " " + reveal
        beats.append(Beat(i * 12, (i + 1) * 12, diagram, hook, reveal, scene, english))
    reference = f"{source} · " + (
        " ".join(citation.split())
        or "Verification pending. Add edition and page, DOI or PMID."
    )
    return Story(
        mode,
        track,
        title,
        tuple(beats),
        reference,
        commentary.strip(),
        production_note.strip(),
    )


@dataclass(frozen=True)
class Audit:
    blocks: tuple[str, ...]
    review: tuple[str, ...]
    disclosure: str

    @property
    def allowed(self):
        return not self.blocks


def audit(
    text: str,
    *,
    original_commentary: bool = False,
    distinct_packaging: bool = False,
    rights: bool = False,
    realistic: bool = False,
    ai_music: bool = False,
    own_voice: bool = False,
) -> Audit:
    """Flag likely problems before draft export. This cannot identify every person or assess truth."""
    normalized = unicodedata.normalize("NFKC", text).casefold()
    normalized = " ".join(re.sub("[\u200b\u200c\u200d\ufeff]", "", normalized).split())
    blocks = []
    policies = [
        (
            r"(?:scrap(?:e|ed|ing)|rip(?:ped)?|repost(?:ed)?|download(?:ed)?|reupload(?:ed)?|stolen).{0,48}(?:social|instagram|tiktok|facebook|youtube|reels?|clips?)|(?:tiktok|instagram|social media).{0,24}(?:compilation|montage)|watermark removal",
            "Reused social clips. Replace with original or licensed assets and substantial teaching commentary.",
        ),
        (
            r"\b(?:gore|gory|incisions?|dissection footage|open wounds?|bloody|bleeding|surgical cuts?|exposed tissue|real surgery)\b|(?:realistic|real|graphic|visible|spurting|pool of|splattered).{0,12}\bblood\b|రక్తస్రావం|खून बह",
            "Graphic procedural content. Use a clean schematic or bench model.",
        ),
        (
            r"miracle[- ]?(?:cure|remedy)|cures? (?:all|any|cancer|diabetes)|(?:100\s*%|guaranteed|instant|permanent).{0,18}(?:cure|healing|effective|safe)|(?:stop|skip|avoid) (?:your |all )?(?:medication|medicine|vaccines?|insulin|treatment)|vaccines? cause autism|doctors (?:lie|hide)|చిటికెలో నయం|శాశ్వత నివారణ|चमत्कारी इलाज|गारंटी से ठीक",
            "Potentially harmful or unsupported medical claim. Remove the claim and verify the evidence.",
        ),
        (
            r"\b(?:patient(?:'s)? (?:name|id|number|address|face|photo|phone|record)|mrn|uhid|aadhaar|date of birth|dob|medical record number|unblurred face|identifiable patient)\b|\bpatient\s+(?:is |called |named |mr\.? |mrs\.? |ms\.? )?[a-z]{2,}\s+[a-z]{2,}\b|[\w.+-]+@[\w.-]+\.[a-z]{2,}|(?<!\d)(?:\+?\d[. ()-]*){10,14}(?!\d)|రోగి పేరు|मरीज का नाम",
            "Possible identifiable data. Remove all personal details, faces, records and contact information.",
        ),
        (
            r"book (?:a|your) (?:consultation|appointment)|my clinic|best doctor|guaranteed results|patient testimonial|buy this (?:drug|medicine)",
            "Possible solicitation, testimonial or endorsement. Review professional ethics.",
        ),
    ]
    for pattern, warning in policies:
        if re.search(pattern, normalized):
            blocks.append(warning)
    disclosure = (
        "Yes"
        if (
            realistic
            or ai_music
            or re.search(
                r"photoreal(?:istic|ism)?|realistic (?:ai|synthetic|scene|reenactment)|ai[- ](?:generated[- ])?(?:music|soundtrack|song)|impersonat|another person.s voice",
                normalized,
            )
        )
        else "No"
    )
    review = [
        note
        for ok, note in [
            (original_commentary, "Record substantive original teaching commentary."),
            (
                distinct_packaging,
                "Check that editing and examples are distinct from earlier uploads.",
            ),
            (
                rights,
                "Verify permission for all original or licensed media, including music.",
            ),
        ]
        if not ok
    ]
    if not normalized or len(normalized) < 30:
        review.append("Add a complete script and storyboard for review.")
    if own_voice and not realistic and not ai_music and disclosure == "No":
        review.append(
            "An own-voice dub alone generally needs no AI disclosure. Verify the final edit."
        )
    return Audit(tuple(blocks), tuple(review), disclosure)


def audit_story(story: Story, **flags):
    content = json.dumps(asdict(story), ensure_ascii=False)
    result = audit(content, **flags)
    review = list(result.review)
    if "Verification pending" in story.source:
        review.append("Add a verified citation before publication.")
    if len({b.reveal for b in story.beats}) != len(story.beats):
        review.append(
            "Repeated explanations detected. Give each beat a distinct teaching point."
        )
    return Audit(result.blocks, tuple(review), result.disclosure)


def captions(story: Story) -> str:
    def stamp(t):
        return f"00:{clock(t)},000"

    cues = []
    for b in story.beats:
        for start, end, text in [
            (b.start, b.start + 4, b.hook),
            (b.start + 4, b.end, b.reveal),
        ]:
            cues.append(f"{len(cues) + 1}\n{stamp(start)} --> {stamp(end)}\n{text}\n")
    return "\n".join(cues)


def platform_copy(story: Story) -> dict[str, str]:
    cta = (
        "Comment NOTES or use the study prompt below."
        if story.mode == "mcq"
        else "Save this explanation and try the study prompt."
    )
    study = TRACKS[story.track]
    extra = "\n" + story.commentary if story.commentary else ""
    title = f"{story.title} | {story.track}"[:100]
    chapters = "\n".join(clock(b.start) + " " + b.hook for b in story.beats)
    youtube = f"{title}\n\n{NOTICE}\n{story.beats[0].reveal}{extra}\n\n{cta}\n{study}\n\n{chapters}\n\nReference · {story.source}"
    reel = f"{story.title}\n{story.beats[1].reveal}\n{cta}\n{study}{extra}\n{NOTICE}\n{story.source}"
    thread = (
        [story.title + " · " + NOTICE]
        + [b.hook + " " + b.reveal for b in story.beats]
        + [cta + " " + study]
    )
    flow = []
    for b in story.beats:
        flow.append(
            f"{clock(b.start)}–{clock(b.end)} · 9:16, 1080×1920 · {MODES[story.mode]}\n{b.visual}\n0–4 s: hold an uncluttered question frame. 4–12 s: show the mechanism. {story.production_note}\nKeep the central 70% clear for overlays. Original, non-graphic educational models only. No patient imagery, logos, embedded lettering or soundtrack. Add labels in post."
        )
    return {
        "youtube.txt": youtube,
        "instagram.txt": reel + "\n#MedicalEducation #StudyNotes",
        "facebook.txt": reel + "\nWhat would you draw first?",
        "x-thread.txt": "\n\n".join(
            f"{i}/{len(thread)} {line}" for i, line in enumerate(thread, 1)
        ),
        "flow-9x16.txt": "\n\n".join(flow),
        "script.txt": story.script,
        "captions.srt": captions(story),
        "english-dub.txt": "\n\n".join(
            f"{clock(b.start)}  {b.english}" for b in story.beats
        )
        + "\n"
        + NOTICE,
        "source-checklist.txt": CHECKLIST
        + "\n"
        + story.source
        + "\n"
        + "\n".join(
            f"{clock(b.start)} · {b.visual} · Credit / license / evidence ______"
            for b in story.beats
        ),
        "storyboard.json": json.dumps(asdict(story), ensure_ascii=False, indent=2),
    }


def player(story: Story):
    # Only generated timing and diagram instructions enter the renderer.
    data = json.dumps(
        {
            "title": story.title,
            "beats": [asdict(b) for b in story.beats],
            "track": story.track,
            "mode": story.mode,
            "notice": NOTICE,
        },
        ensure_ascii=False,
    ).replace("<", "\\u003c")
    return (
        Path(__file__)
        .with_name("cinema.html")
        .read_text("utf8")
        .replace("@@STORY@@", data)
    )


def export_pack(story: Story, **flags) -> bytes:
    report = audit_story(story, **flags)
    if not report.allowed:
        raise ValueError("Resolve blocked content before exporting.")
    files = platform_copy(story)
    files["review.json"] = json.dumps(
        {
            "disclosure": report.disclosure,
            "status": "Draft for independent review",
            "open_checks": report.review,
            "professional_review": NMC_NOTE,
            "sources": SOURCES,
        },
        indent=2,
        ensure_ascii=False,
    )
    files["preview.html"] = player(story)
    blob = io.BytesIO()
    with ZipFile(blob, "w", ZIP_DEFLATED) as bundle:
        for name, text in files.items():
            bundle.writestr(name, text)
    return blob.getvalue()


def choose_mode(name):
    import streamlit as st

    st.session_state.cinema_preset = name
    st.session_state.cinema_run = True


def checked_story(lake, mode, track, source, ref, comment, notes, options):
    from core.execution import Run

    module = "Short " + chr(97 + list(MODES).index(mode)) + " · " + MODES[mode]
    with Run(lake, "Content", module) as run:
        with run.step(1, "Select audience and visual mode") as step:
            step.check(mode in MODES and track in TRACKS)
        with run.step(2, "Check source details") as step:
            step.check(
                source in REFERENCES
                and len(ref.strip()) >= 6
                and any(c.isdigit() for c in ref),
                "Add a specific reference for independent checking",
            )
        with run.step(3, "Write scene sequence") as step:
            story = build_story(mode, track, source, ref, comment, notes)
            step.check(len({b.hook for b in story.beats}) == len(story.beats))
        with run.step(4, "Integrate platform copy and captions") as step:
            copy = platform_copy(story)
            step.check(
                captions(story).count("-->") == 2 * len(story.beats) and len(copy) >= 4
            )
        with run.step(5, "Run privacy and content audit") as step:
            result = audit_story(story, **options)
            step.check(not result.blocks, "Content requires revision")
        with run.step(6, "Review originality, rights and disclosures") as step:
            step.check(
                not result.blocks
                and not any("own-voice" not in item for item in result.review)
                and len(comment.strip()) >= 20,
                "Keep draft · check commentary, citations and rights",
            )
    return story, result, run.passed


def render(spoken: str = "", lake=None):
    import streamlit as st

    state = st.session_state
    if spoken and state.get("cinema_command") != spoken:
        state.cinema_command = spoken
        state.cinema_run = True
        mapping = {
            "what_if": ("what if", "what-if", "అయితే", "mode g"),
            "debate": ("debate", "చర్చ"),
            "mystery": ("mystery", "mysteries", "rapid", "రహస్యం"),
            "cutaway": ("anatomy", "cutaway", "anatomical", "3d"),
            "history": ("history", "చరిత్ర"),
            "mcq": ("quiz", "mcq", "ప్రశ్న"),
            "sakuga": ("anime", "sakuga", "battle"),
        }
        state.cinema_preset = next(
            (
                m
                for m, terms in mapping.items()
                if any(t in spoken.casefold() for t in terms)
            ),
            "cutaway",
        )
    st.subheader("MedVisual Cinema Studio")
    st.caption(
        "Choose a storyboard. Preview the motion and narration before downloading the editorial pack. No external services or publishing."
    )
    track = st.pills(
        "Audience", list(TRACKS), default=next(iter(TRACKS)), key="cinema_track"
    ) or next(iter(TRACKS))
    mode = state.get("cinema_preset", "cutaway")
    cols = st.columns(3)
    for i, (slug, title) in enumerate(MODES.items()):
        cols[i % 3].button(
            title,
            key="med_" + slug,
            type="primary" if slug == mode else "secondary",
            on_click=choose_mode,
            args=(slug,),
            width="stretch",
        )
    st.caption(TRACKS[track])
    with st.expander("Source, original commentary and final footage"):
        st.caption(
            "Use only public, non-identifying material. Review dates, clinical claims, publication rights and the final edit independently."
        )
        source = st.radio("Citation slot", REFERENCES, index=4, horizontal=True)
        ref = st.text_input(
            "Verified edition and page, DOI or PMID",
            key="citation_" + mode + track,
            max_chars=160,
        )
        comment = st.text_area(
            "Your original explanation", key="comment_" + mode + track, max_chars=500
        )
        notes = st.text_input(
            "Additional scene direction", key="direction_" + mode + track, max_chars=300
        )
        left, right = st.columns(2)
        realistic = left.checkbox("Photorealistic synthetic scenes")
        ai_music = left.checkbox("AI-generated music in final edit")
        own = left.checkbox("Own-voice clone only for dubbing")
        st.caption("Footage review applies to the current draft only.")
        revision = hashlib.sha256(
            json.dumps(
                [mode, track, ref, source, comment, notes, realistic, ai_music, own]
            ).encode()
        ).hexdigest()[:16]
        original = right.checkbox(
            "Original commentary recorded", key="original" + revision
        )
        distinct = right.checkbox(
            "Distinct edits and packaging", key="distinct" + revision
        )
        licensed = right.checkbox(
            "Original or licensed footage verified", key="rights" + revision
        )
        reused = right.checkbox(
            "Contains scraped social clips", key="scraped" + revision
        )
    if reused:
        notes += " Scraped social clips."
    options = dict(
        original_commentary=original,
        distinct_packaging=distinct,
        rights=licensed,
        realistic=realistic,
        ai_music=ai_music,
        own_voice=own,
    )
    execute = state.pop("cinema_run", False)
    module = "Short " + chr(97 + list(MODES).index(mode)) + " · " + MODES[mode]
    if lake and lake.paused("Content", module):
        st.info("Paused · resume this format on the Command center leaderboard.")
        return
    if st.button("Run 6-Agent All-Pass Gate") or execute:
        story, result, passed = checked_story(
            lake, mode, track, source, ref, comment, notes, options
        )
        state.cinema_review = (revision, tuple(options.values()), reused, passed)
    else:
        story = build_story(mode, track, source, ref, comment, notes)
        result = audit_story(story, **options)
    if state.get("cinema_review", ())[:3] == (
        revision,
        tuple(options.values()),
        reused,
    ):
        st.caption(
            "6-Agent Gate · "
            + (
                "Passed draft checks · human review required"
                if state.cinema_review[-1]
                else "Hold · add a specific citation, original commentary and rights checks"
            )
        )
    if result.blocks:
        for error in result.blocks:
            st.error(error)
        st.caption(
            "Preview and export paused. Revise the flagged material in the source panel."
        )
        return
    st.iframe(player(story), height=625, alt="Interactive 9:16 medical storyboard")
    st.caption(
        f"{NOTICE} · {len(story.beats)} scenes · {story.beats[-1].end} seconds · silent preview"
    )
    st.markdown(f"**2026 preflight · YouTube AI disclosure — {result.disclosure}**")
    st.caption(
        "Clearly stylized diagrams and an own-voice dub alone generally need no disclosure. Mark realistic synthetic scenes and AI music Yes."
    )
    if result.review:
        st.warning("Draft only · " + " ".join(result.review))
    st.caption(NMC_NOTE)
    with st.expander("Read script, audit another draft and review sources"):
        st.text(story.script)
        st.text(story.source)
        st.link_button(
            "Find relevant literature on PubMed",
            "https://pubmed.ncbi.nlm.nih.gov/?term="
            + quote_plus(story.beats[0].diagram + " physiology"),
        )
        st.text(CHECKLIST)
        custom = st.text_area(
            "Check another de-identified script or storyboard",
            max_chars=12000,
            key="separate_audit",
        )
        if custom:
            independent = audit(
                custom, realistic=realistic, ai_music=ai_music, own_voice=own
            )
            for issue in independent.blocks:
                st.error(issue)
            st.write(
                f"Separate draft · Disclosure {independent.disclosure}. "
                + " ".join(independent.review)
            )
            if not independent.blocks:
                st.text(custom + "\n" + NOTICE)
        for name, url in SOURCES.items():
            st.link_button(name, url)
    st.download_button(
        "Download multi-platform pack (ZIP)",
        export_pack(story, **options),
        f"medvisual-{mode}.zip",
        "application/zip",
        on_click="ignore",
        type="primary",
        key="medical_export",
    )
    st.caption(
        "Includes a standalone animated preview, script, subtitles, dub copy, YouTube, Instagram, Facebook, X thread, Flow prompts, audit and sourcing list."
    )
