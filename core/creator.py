"""Repurpose an edited article without sending text to another service."""

import io
import re
import zipfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, features

from core import motion
from core.reading import word

SAMPLE = """Why can ACE inhibitors cause a dry cough?

బీపీ మందు వేసుకున్నాక పొడి దగ్గు ఎందుకొస్తుంది?

Imagine a teacher who starts taking an ACE inhibitor for high blood pressure. A few weeks later, she keeps pausing mid-sentence to clear a dry tickle in her throat. Why would a blood pressure medicine affect her voice in class?

The clue is that one enzyme has two jobs. ACE helps form angiotensin II, a substance that narrows blood vessels. Blocking ACE means less angiotensin II forms. That helps blood vessels relax and blood pressure fall.

ACE also helps break down bradykinin and substance P. When ACE is blocked, these substances can accumulate. One possible explanation is that they make the cough reflex more sensitive. Researchers are still studying the exact mechanism.

Time can be misleading. The cough may appear within hours or only after months. Timing alone cannot prove the cause. If a cough persists, discuss it with the prescriber before changing medication.

గుర్తుంచుకోండి. ACE పనితీరు తగ్గితే బ్రాడికైనిన్ విచ్ఛిన్నం నెమ్మదిస్తుంది. కొందరిలో పొడి దగ్గుకు ఇది ఒక కారణం కావచ్చు.

Sources

Mayo Clinic · ACE inhibitors
https://www.mayoclinic.org/diseases-conditions/high-blood-pressure/in-depth/ace-inhibitors/art-20047480
Dicpinigaitis PV. Chest. 2006. PMID 16428706
https://pubmed.ncbi.nlm.nih.gov/16428706/"""

BEATS = "\n".join(f"{a} {b}" for _, a, b in motion.SCENES)


def split_article(article: str) -> tuple[str, str, str]:
    if len(article) > 12000 or re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", article):
        raise ValueError("Use plain text up to 12,000 characters.")
    title, _, body = article.strip().partition("\n")
    content, _, refs = ("\n" + body).replace("\r\n", "\n").partition("\nSources\n")
    if not title.strip() or len(title) > 180 or not content.strip():
        raise ValueError("Put the title on line one and the article below it.")
    return title.strip(), content.strip(), refs.strip()


def suggest(article: str) -> str:
    if article.strip() == SAMPLE:
        return BEATS
    _, body, _ = split_article(article)
    sentences = re.split(r"(?<=[.!?।])\s+|\n+", body)
    usable = [
        s.strip()
        for s in sentences
        if 0 < len(s.strip()) <= 90 and not re.search(r"[{}<>\\]|https?://", s)
    ]
    return (
        "\n".join(dict.fromkeys(usable))
        if len(usable) <= 10
        else "\n".join(usable[:9] + usable[-1:])
    )


def lines_for(text: str) -> list[str]:
    lines = [s.strip() for s in text.splitlines() if s.strip()]
    if not 2 <= len(lines) <= 10 or any(
        len(s) > 90 or re.search(r"[{}<>\\\x00-\x1f]", s) for s in lines
    ):
        raise ValueError(
            "Use 2–10 short lines, each up to 90 characters without markup."
        )
    return lines


def drafts(article: str, beats: str, cta: str) -> dict[str, str]:
    title, body, refs = split_article(article)
    lines = lines_for(beats)
    if len(cta) > 140 or "\n" in cta:
        raise ValueError("Use one closing line up to 140 characters.")
    credit = "Sources\n" + refs if refs else ""

    def join(*parts: str) -> str:
        return "\n\n".join(p.strip() for p in parts if p.strip())

    srt = (
        "\n\n".join(
            f"{i + 1}\n00:00:{4 * i:02},000 --> 00:00:{4 * i + 4:02},000\n{s}"
            for i, s in enumerate(lines)
        )
        + "\n"
    )
    return {
        "YouTube script": join(
            "[Opening title] " + title,
            "[On camera] " + lines[0] if not body.startswith(lines[0]) else "",
            *(
                "[Voice-over] " + section.strip()
                for section in body.split("\n\n")
                if section.strip()
            ),
            "[Close] " + cta if cta else "",
        ),
        "YouTube description": join(title, lines[0], lines[-1], cta, credit),
        "Instagram": join(lines[0], "\n".join(lines[1:]), cta, credit),
        "Shorts & Reels": "\n".join(lines),
        "Blog": join(title, body, cta, credit),
        "LinkedIn": join(title, "\n".join("• " + s for s in lines), cta, credit),
        "Telegram": join(
            title,
            "\n".join(f"{i}. {line}" for i, line in enumerate(lines, 1)),
            credit,
            cta,
        ),
        "Captions": srt,
    }


def slide(line: str, number: int, total: int) -> bytes:
    """Lay out mixed Telugu and English words with a shared text baseline."""
    root = Path("/usr/share/fonts/truetype/noto")
    latin = root / "NotoSans-Bold.ttf"
    telugu = root / "NotoSansTelugu-Bold.ttf"
    if not latin.exists() or not telugu.exists() or not features.check("raqm"):
        raise ValueError(
            "Carousel needs Noto Sans, Noto Sans Telugu and RAQM. Text downloads still work."
        )
    image = Image.new("RGB", (1080, 1350), "#081528")
    draw = ImageDraw.Draw(image)
    label = ImageFont.truetype(str(latin), 32)
    mint = "#55e2ca"
    draw.text((88, 94), "MANAS  /  CIEL", font=label, fill=mint)
    draw.text(
        (992, 94),
        f"{number:02}   /   {total:02}",
        font=label,
        anchor="ra",
        fill="white",
    )
    draw.line((88, 184, 992, 184), fill="#26445f", width=3)
    for size in range(86, 35, -5):
        fonts = [ImageFont.truetype(str(path), size) for path in (latin, telugu)]
        rows = [[]]
        x = 0
        for token in line.split():
            chunks = re.findall(
                r"[\u0c00-\u0c7f\u200c\u200d]+|[^\u0c00-\u0c7f\u200c\u200d]+", token
            )
            pieces = [
                (part, fonts[int("\u0c00" <= part[0] <= "\u0c7f")]) for part in chunks
            ]
            width = sum(font.getlength(part) for part, font in pieces)
            if width > 890:
                break
            if x + width > 890:
                rows.append([])
                x = 0
            for part, font in pieces:
                rows[-1].append((x, part, font))
                x += font.getlength(part)
            x += size * 0.27
        else:
            step = int(size * 1.62)
            if len(rows) * step > 850:
                continue
            for i, row in enumerate(rows):
                for pos, part, font in row:
                    draw.text(
                        (88 + pos, 700 + (i - (len(rows) - 1) / 2) * step),
                        part,
                        font=font,
                        anchor="ls",
                        fill="white",
                    )
            break
    else:
        raise ValueError("Shorten long words for the carousel.")
    draw.text(
        (88, 1140),
        "SWIPE FOR MORE" if number < total else "SAVE FOR REVIEW",
        font=label,
        fill=mint,
    )
    for index in range(total):
        start = 88 + 904 * index / total
        draw.rounded_rectangle(
            (start, 1230, start + 904 / total - 9, 1242),
            radius=6,
            fill=mint if index < number else "#26445f",
        )
    stream = io.BytesIO()
    image.save(stream, "PNG")
    return stream.getvalue()


def archive(copy: dict[str, str], slides: list[bytes], movie: bytes = b"") -> bytes:
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as z:
        for label, text in copy.items():
            name = (
                "captions.srt"
                if label == "Captions"
                else label.lower().replace(" & ", "-").replace(" ", "-") + ".txt"
            )
            z.writestr(name, text)
        z.writestr("blog.docx", word(copy["Blog"]))
        for i, png in enumerate(slides, 1):
            z.writestr(f"carousel/{i:02}.png", png)
        if movie:
            z.writestr("vertical.mp4", movie)
    return output.getvalue()


def studio() -> None:
    import streamlit as st

    from core.studio import render

    st.caption("ఒక వ్యాసం నుంచి వీడియో, పోస్టులు, బ్లాగ్ తయారు చేయండి.")
    st.write(
        "Start with the example, paste your own article or reuse a finished Command center article. Nothing is posted automatically."
    )
    modes = {"Try the bilingual example": SAMPLE, "Paste my article": ""}
    tool, last = st.session_state.get("reading_result", ("", ""))
    if (
        tool == "article"
        and last
        and not last.startswith(("Reading notes", "I need a source"))
    ):
        modes["Use my latest article"] = (
            last.partition("\n\n")[2] if last.startswith("Built-in bilingual") else last
        )
    mode = st.selectbox("Start here", list(modes))
    article = st.text_area(
        "Title first, then your article",
        modes[mode],
        height=180,
        max_chars=12000,
        help="Put Sources on its own line above your references. Use only material you have permission to share.",
    )
    try:
        _, _, refs = split_article(article)
        if not refs:
            st.info(
                "No sources attached. Add references and verify claims before sharing."
            )
        beats = st.text_area(
            "Reel and carousel · one line per scene",
            suggest(article),
            height=200,
            max_chars=1000,
            help="Automatic suggestions use short sentences. Review for context, especially any warnings and limitations.",
        )
        lines = lines_for(beats)
        st.caption(
            f"{len(lines)} slides · {4 * len(lines)} seconds · 4 seconds per line. Read aloud to check timing."
        )
        cta = st.text_input(
            "Closing line",
            "Save this for your next pharmacology revision."
            if article.strip() == SAMPLE
            else "",
            max_chars=140,
        )
        copy = drafts(article, beats, cta)
    except ValueError as error:
        st.info(str(error))
        return
    st.subheader("Preview and copy")
    channel = st.selectbox("Choose output", list(copy))
    st.text(copy[channel])
    if channel == "YouTube script":
        st.caption(
            f"About {round(len(copy[channel].split()) * 60 / 150)}s at 150 words per minute. References are in the description."
        )
    if (
        channel in ("Instagram", "Telegram", "YouTube description", "LinkedIn")
        and len(copy[channel]) > 2000
    ):
        st.warning(
            "Long post. Check the destination’s length limit and shorten before posting."
        )
    st.download_button(
        "Save text and Word drafts",
        archive(copy, []),
        "drafts.zip",
        "application/zip",
        on_click="ignore",
    )
    from core.timeline import workspace

    with st.expander("Edit a recording · cut and reorder up to 10 minutes"):
        workspace()
    st.subheader("Create your media")
    st.caption(
        "Includes printable text, Word, SRT subtitles, portrait slides and a vertical video. Only the unchanged ACE example has animated diagrams and music. Other drafts use captions. Record below to add your voice. Use Shorts factory for footage and WAV voice-over."
    )
    animated = (
        article.strip() == SAMPLE
        and beats.strip() == BEATS
        and st.checkbox("Use illustrated ACE animation with music", value=True)
    )
    import hashlib

    voice = st.audio_input(
        f"Optional voice-over · {4 * len(lines)} seconds max",
        help="Your voice is processed on the server. Record only material you want in the download.",
    )
    take = voice.getvalue() if voice else b""
    signature = (article, beats, cta, animated, hashlib.sha256(take).digest())
    if st.session_state.get("creator_inputs") != signature:
        st.session_state.pop("creator_pack", None)
        st.session_state["creator_inputs"] = signature
    if st.button("Build video and carousel", type="primary"):
        slides = []
        movie = b""
        warnings = []
        with st.spinner("Creating your media…"):
            try:
                slides = [slide(line, i, len(lines)) for i, line in enumerate(lines, 1)]
            except (ValueError, OSError) as error:
                warnings.append(str(error))
            try:
                if animated:
                    from core.studio import GATE

                    if not GATE.acquire(blocking=False):
                        raise ValueError(
                            "Another render is running. Try again shortly."
                        )
                    try:
                        movie = motion.export()
                    finally:
                        GATE.release()
                else:
                    movie = render(lines, 4)
                if take:
                    from core.timeline import narrate

                    movie = narrate(movie, take, animated, 4 * len(lines))
            except (OSError, ValueError) as error:
                warnings.append(str(error))
        st.session_state["creator_pack"] = (slides, movie, warnings)
    if "creator_pack" in st.session_state:
        slides, movie, warnings = st.session_state["creator_pack"]
        for warning in warnings:
            st.warning(warning)
        if slides:
            number = st.slider("Preview slide", 1, len(slides), 1)
            st.image(slides[number - 1], width=320)
        if movie:
            st.video(movie)
            st.download_button(
                "Save vertical MP4",
                movie,
                "vertical.mp4",
                "video/mp4",
                on_click="ignore",
            )
        if slides or movie:
            st.download_button(
                f"Download pack · {len(slides)} slides · {int(bool(movie))} video",
                archive(copy, slides, movie),
                "creator.zip",
                "application/zip",
                on_click="ignore",
            )
    with st.expander("Where do I post these?"):
        st.write(
            "YouTube Studio · Upload the MP4 as a Short. For a longer recording, read the YouTube script and paste the description below your video."
        )
        st.write(
            "Instagram · Choose Reel for the MP4 or Post for the numbered slides. Select slides in order and paste the Instagram caption."
        )
        st.write(
            "Blog · Paste the Blog draft into your editor with its sources. LinkedIn and Telegram have their own copy above. Check facts and permissions first."
        )
