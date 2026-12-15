"""A 36-second ACE explainer with Telugu typesetting and original sound design."""

import subprocess
import tempfile
import wave
from functools import lru_cache
from math import cos, exp, pi, sin
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont, features

SCENES = (
    ("DRY COUGH", "బీపీ మందు వేసుకున్నాక", "పొడి దగ్గు ఎందుకొస్తుంది?"),
    ("ACE INHIBITORS", "కొన్ని బీపీ మందులు", "ఏసీఈ అనే ఎంజైమ్ పనిని తగ్గిస్తాయి."),
    ("BLOOD PRESSURE", "దీంతో రక్తనాళాలు వెడల్పై", "రక్తపోటు తగ్గుతుంది."),
    ("BRADYKININ", "ఏసీఈకి మరో పని కూడా ఉంది.", "ఇది బ్రాడికైనిన్‌ను విచ్ఛిన్నం చేస్తుంది."),
    ("SLOWER BREAKDOWN", "ఏసీఈ పనితీరు తగ్గితే", "బ్రాడికైనిన్ స్థాయులు పెరగొచ్చు."),
    ("COUGH REFLEX", "దీనివల్ల కొందరికి గొంతులో", "కిచకిచగా అనిపించి దగ్గు రావచ్చు."),
    ("TIMING", "దగ్గు కొన్ని గంటల్లోనే రావచ్చు.", "కొన్ని నెలల తర్వాత కూడా మొదలవచ్చు."),
    ("OTHER CAUSES", "పొడి దగ్గు వచ్చిందంటే", "మందే కారణమని చెప్పలేం."),
    ("NEXT STEP", "సొంతంగా మందు ఆపకండి.", "దగ్గు తగ్గకపోతే డాక్టర్‌తో మాట్లాడండి."),
)
INK = "#10253B"
PAPER = "#FFF6E4"
TEAL = "#006C67"
GOLD = "#FFD176"
RED = "#CF4935"
MINT = "#91F0CD"


@lru_cache(maxsize=48)
def font(size: int, te: bool = False) -> ImageFont.FreeTypeFont:
    family = "NotoSansTelugu" if te else "NotoSans"
    return ImageFont.truetype(
        "/usr/share/fonts/truetype/noto/" + family + "-Bold.ttf", size
    )


def label(
    d: ImageDraw.ImageDraw,
    x: int,
    y: int,
    text: str,
    size: int,
    color: str,
    te: bool = False,
    width: int = 590,
) -> None:
    while size > 20 and font(size, te).getlength(text) > width:
        size -= 2
    d.text((x, y), text, font=font(size, te), fill=color, anchor="mm")


def frame(index: int, phase: float) -> Image.Image:
    """phase runs from zero to one within each four-second scene."""
    title, a, b = SCENES[index]
    dark = index in (0, 3, 4, 8)
    bg, fg, accent = (INK, PAPER, MINT) if dark else (PAPER, INK, TEAL)
    im = Image.new("RGB", (720, 1280), bg)
    d = ImageDraw.Draw(im)
    p = min(1, phase * 1.5)
    p = p * p * (3 - 2 * p)
    t = phase * 2 * pi
    label(
        d,
        340,
        123,
        f"MANAS   /   PHARMA                                        {index + 1:02}",
        19,
        accent,
    )
    d.line((52, 162, 628, 162), fill=accent, width=2)
    label(d, 340, 240, title, 49, fg)

    def dot(x: float, y: float, r: float, c: str) -> None:
        d.ellipse((x - r, y - r, x + r, y + r), fill=c)

    def pill(x: float, y: float) -> None:
        d.rounded_rectangle((x - 55, y - 110, x + 55, y + 110), 55, fill=RED)
        d.rounded_rectangle((x - 55, y - 110, x + 55, y + 40), 55, fill=PAPER)
        d.rectangle((x - 55, y - 50, x + 55, y), fill=PAPER)
        d.line((x - 31, y - 45, x - 31, y - 62), fill="#CFDCDC", width=9)

    if index == 0:
        dot(340, 552, 196 + 8 * sin(t * 2), TEAL)
        pill(279, 554 + 12 * sin(t))
        for i in range(3):
            r = 85 + 42 * i + 14 * sin(t * 4 - i * 0.5)
            d.arc((312 - r, 550 - r, 312 + r, 550 + r), -39, 39, fill=GOLD, width=13)
    elif index == 1:
        dot(340, 545, 196, TEAL)
        d.pieslice((170, 375, 510, 715), -32, 32, fill=PAPER)
        label(d, 251, 541, "ACE", 48, PAPER)
        x = 571 - 118 * p
        d.rounded_rectangle((x - 58, 510, x + 58, 580), 35, fill=RED)
        label(d, 340, 790, "ACE inhibitor", 29, TEAL)
    elif index == 2:
        gap = 53 + 85 * p
        for sign in (-1, 1):
            y = 554 + sign * gap
            d.rounded_rectangle((64, y - 22, 616, y + 22), 20, fill=RED)
        for j in range(12):
            x = 104 + ((j * 163 + phase * 720) % 472)
            y = 554 + (gap - 48) * sin(j * 4 + t)
            d.ellipse(
                (x - 25, y - 16, x + 25, y + 16), fill="#EB7462", outline=RED, width=5
            )
        label(d, 340, 790, "Blood vessel", 30, TEAL)
    elif index in (3, 4):
        for j in range(1 if index == 3 else 1 + int(4 * p)):
            y = 555 if index == 3 else 371 + j * 88
            for k in range(7):
                x = 340 + (k - 3) * 53
                shift = (k - 3) * 23 * p if index == 3 else 0
                yy = y + 15 * sin(t + k) + (45 * p * sin(k * 5) if index == 3 else 0)
                dot(x + shift, yy, 23, GOLD if k % 2 else MINT)
        label(
            d, 340, 782, "ACE   /   BREAKDOWN" if index == 3 else "Bradykinin", 28, fg
        )
    elif index == 5:
        for side in (-1, 1):
            x = 340 + side * 112
            d.rounded_rectangle((x - 92, 440, x + 92, 710), 86, fill="#F49D86")
            d.line(
                [(340, 350), (340, 482), (x, 564)], fill=TEAL, width=29, joint="curve"
            )
            for i in (-1, 1):
                d.line((x, 555, x + side * 40, 580 + i * 49), fill=TEAL, width=14)
        for j in range(3):
            r = 32 + (phase * 200 + j * 36) % 110
            d.arc((340 - r, 395 - r, 340 + r, 395 + r), -35, 35, fill=RED, width=7)
    elif index == 6:
        dot(340, 552, 183, TEAL)
        dot(340, 552, 169, PAPER)
        for i in range(12):
            dot(340 + 145 * cos(i * pi / 6), 552 + 145 * sin(i * pi / 6), 6, TEAL)
        for radius, angle in [(124, t * 2), (89, t * 0.65)]:
            d.line(
                (340, 552, 340 + radius * sin(angle), 552 - radius * cos(angle)),
                fill=INK,
                width=12,
            )
        dot(340, 552, 14, RED)
        label(d, 340, 794, "Hours to months", 31, TEAL)
    elif index == 7:
        for j in range(6):
            angle = t * 0.28 + j * pi / 3
            x, y = 340 + 182 * cos(angle), 547 + 182 * sin(angle)
            d.line((340, 547, x, y), fill=TEAL, width=4)
            dot(x, y, 27, RED if j == 1 else TEAL)
        dot(340, 547, 108, INK)
        label(d, 340, 539, "?", 118, GOLD)
    else:
        d.rounded_rectangle((124, 370, 514, 575), 68, fill=MINT)
        d.polygon([(195, 550), (195, 617), (290, 550)], fill=MINT)
        for i in range(3):
            dot(240 + 74 * i, 475 + 11 * sin(2 * t - i), 16, INK)
        d.rounded_rectangle((305, 586, 558, 728), 49, fill=GOLD)
        d.line([(384, 649), (413, 678), (477, 622)], fill=INK, width=13, joint="curve")
    for j, line in enumerate((a, b)):
        label(
            d,
            340,
            892 + j * 83 + round(24 * exp(-phase * 26)),
            line,
            46,
            accent if j == 1 else fg,
            True,
            576,
        )
    d.rounded_rectangle((54, 1080, 626, 1086), 3, fill="#375267" if dark else "#D6D6C6")
    d.rounded_rectangle(
        (54, 1080, 56 + 570 * (index + phase) / 9, 1086), 3, fill=accent
    )
    label(d, 340, 1134, "CHEST    /    PMID 16428706", 18, fg)
    return im


def score(path: Path) -> None:
    rate = 44100
    track = np.zeros(rate * 36)

    def tone(start: float, hz: float, volume: float, length: float) -> None:
        offset = int(rate * start)
        audio = track[offset : offset + int(rate * length)]
        t = np.arange(len(audio)) / rate
        audio += (
            volume
            * (np.sin(2 * pi * hz * t) + 0.18 * np.sin(4 * pi * hz * t))
            * np.minimum(1, t * 80)
            * np.exp(-4 * t / length)
            * np.minimum(1, (len(t) / rate - t) * 45)
        )

    for i, notes in enumerate(
        ((50, 57, 64, 66), (47, 54, 62, 69), (43, 50, 59, 66), (45, 52, 61, 64)) * 2
        + ((50, 57, 62, 66),)
    ):
        for j, k in enumerate((0, 2, 1, 3, 2, 1)):
            tone(
                i * 4 + [0, 0.5, 1, 1.75, 2.5, 3][j],
                440 * 2 ** ((notes[k] - 69) / 12),
                0.115 if j else 0.18,
                1.85 if j else 3.8,
            )
        if i < 8:
            for j in (0, 1, 2, 3):
                tone(i * 4 + j, 68, 0.075, 0.24)
    track[-rate:] *= np.linspace(1, 0, rate)
    with wave.open(str(path), "wb") as f:
        f.setparams((1, 2, rate, 0, "NONE", "none"))
        f.writeframes((track * 32767).astype("<i2").tobytes())


def export() -> bytes:
    if not features.check("raqm"):
        raise ValueError("Telugu rendering requires RAQM.")
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        score(root / "music.wav")
        cmd = [
            "ffmpeg",
            "-v",
            "error",
            "-nostdin",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgb24",
            "-s",
            "720x1280",
            "-r",
            "24",
            "-i",
            "pipe:0",
            "-i",
            "music.wav",
            "-c:v",
            "libx264",
            "-threads",
            "2",
            "-preset",
            "veryfast",
            "-crf",
            "17",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-movflags",
            "+faststart",
            "film.mp4",
        ]
        with subprocess.Popen(cmd, cwd=root, stdin=subprocess.PIPE) as proc:
            assert proc.stdin
            try:
                for i in range(9):
                    for k in range(96):
                        proc.stdin.write(frame(i, k / 96).tobytes())
                proc.stdin.close()
                if proc.wait(timeout=60):
                    raise ValueError("Video encoding failed.")
            finally:
                if proc.poll() is None:
                    proc.kill()
        return (root / "film.mp4").read_bytes()
