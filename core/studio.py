"""Render short, captioned clips in temporary storage."""

import re
import subprocess
import tempfile
from pathlib import Path
from threading import BoundedSemaphore

import streamlit as st

GATE = BoundedSemaphore(1)


def render(
    lines: list[str],
    seconds: int,
    clip: bytes = b"",
    voice: bytes = b"",
    start: int = 0,
    mute: bool = False,
) -> bytes:
    if (
        not 1 <= len(lines) <= 20
        or seconds not in (2, 3, 4, 5)
        or len(lines) * seconds > 60
        or not 0 <= start <= 3600
    ):
        raise ValueError("Use 1–20 lines and at most 60 seconds.")
    if len(clip) + len(voice) > 25 * 1024**2 or any(
        len(line) > 90 or not line.strip() for line in lines
    ):
        raise ValueError("Use up to 25 MB combined and 90 characters per caption.")
    if clip and clip[4:8] != b"ftyp":
        raise ValueError("Choose a standard MP4 video.")
    if voice and (voice[:4] != b"RIFF" or voice[8:12] != b"WAVE"):
        raise ValueError("Use a WAV narration.")
    if not GATE.acquire(blocking=False):
        raise ValueError("Another video is rendering. Retry shortly.")
    try:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            duration = str(len(lines) * seconds)
            cues = []
            for i, line in enumerate(lines):
                clean = re.sub(r"[{}<>\\\x00-\x1f]", " ", line)

                def stamp(t: int) -> str:
                    return f"00:{t // 60:02}:{t % 60:02},000"

                cues.append(
                    f"{i + 1}\n{stamp(i * seconds)} --> {stamp((i + 1) * seconds)}\n{clean}\n"
                )
            (root / "text.srt").write_text("\n".join(cues), encoding="utf8")
            cmd = [
                "ffmpeg",
                "-nostdin",
                "-v",
                "error",
                "-max_alloc",
                "67108864",
                "-filter_threads",
                "1",
            ]
            if clip:
                (root / "input.mp4").write_bytes(clip)
                cmd += [
                    "-threads",
                    "1",
                    "-max_pixels",
                    "2073600",
                    "-protocol_whitelist",
                    "file",
                    "-f",
                    "mov",
                    "-ss",
                    str(start),
                    "-i",
                    "input.mp4",
                ]
            else:
                cmd += ["-f", "lavfi", "-i", "color=c=0x07182f:s=540x960:r=24"]
            if voice:
                (root / "voice.wav").write_bytes(voice)
                cmd += ["-f", "wav", "-i", "voice.wav"]
            cmd += ["-map", "0:v:0"]
            if voice or (clip and not mute):
                cmd += [
                    "-map",
                    "1:a:0" if voice else "0:a:0?",
                    "-c:a",
                    "aac",
                    "-ac",
                    "2",
                    "-af",
                    "dynaudnorm=f=150:g=5:p=0.90",
                    "-ar",
                    "44100",
                ]
            else:
                cmd += ["-an"]
            style = (
                "FontName=Noto Sans,Fontsize=15,Bold=1,Outline=1,Shadow=0,MarginL=22,MarginR=22,Alignment="
                + ("2,MarginV=54" if clip else "10")
            )
            branding = ""
            if not clip:
                header = "WEBVTT\n\n"
                for i in range(len(lines)):
                    interval = (
                        f"{stamp(i * seconds)} --> {stamp((i + 1) * seconds)}".replace(
                            ",", "."
                        )
                    )
                    header += f"{interval}\nMANAS-CIEL    /    {i + 1:02d}    OF    {len(lines):02d}\n\n"
                (root / "labels.vtt").write_text(header, "utf8")
                branding = ",drawbox=x=28:y=145:w=484:h=660:color=0x102949:t=fill,drawbox=x=196:y=221:w=148:h=5:color=0x10b981:t=fill,subtitles=labels.vtt:force_style='FontName=Noto Sans,Fontsize=9,Bold=1,Outline=0,Shadow=0,PrimaryColour=&H00ECDA71,Alignment=6,MarginV=48'"
            vf = (
                "fps=24,scale=540:960:force_original_aspect_ratio=decrease,pad=540:960:(ow-iw)/2:(oh-ih)/2:color=0x07182f,setsar=1,tpad=stop_mode=clone:stop_duration="
                + duration
                + branding
                + ",drawbox=x=0:y=0:w=iw:h=8:color=0x06b6d4:t=fill,subtitles=text.srt:force_style='"
                + style
                + "',fade=in:d=0.2,fade=out:st="
                + str(int(duration) - 0.3)
                + ":d=0.3"
            )
            cmd += [
                "-vf",
                vf,
                "-t",
                duration,
                "-map_metadata",
                "-1",
                "-map_chapters",
                "-1",
                "-c:v",
                "libx264",
                "-preset",
                "veryfast",
                "-pix_fmt",
                "yuv420p",
                "-threads",
                "1",
                "-maxrate",
                "1600k",
                "-bufsize",
                "3200k",
                "-movflags",
                "+faststart",
                "output.mp4",
            ]
            subprocess.run(
                cmd,
                cwd=root,
                timeout=100,
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            probe = subprocess.run(
                [
                    "ffprobe",
                    "-v",
                    "error",
                    "-select_streams",
                    "v:0",
                    "-show_entries",
                    "stream=width",
                    "-of",
                    "csv=p=0",
                    "output.mp4",
                ],
                cwd=root,
                timeout=5,
                check=True,
                capture_output=True,
            ).stdout.strip()
            if probe != b"540":
                raise ValueError("No video frames. Choose an earlier start.")
            return (root / "output.mp4").read_bytes()
    except (OSError, subprocess.SubprocessError) as exc:
        raise ValueError(
            "Render failed. Try a shorter standard MP4, earlier trim point or a caption-only video."
        ) from exc
    finally:
        GATE.release()


def editor() -> None:
    st.subheader("Video editor · వీడియో తయారు చేయండి")
    st.caption(
        "Try Render MP4 immediately for a silent study card. Build a Short above to load its captions. Only use owned, non-sensitive media. Files are processed on the server."
    )
    st.session_state.setdefault(
        "captions",
        "One question. Two choices.\nWhich detail changes the answer?\nమీ సమాధానం ఏంటి?",
    )
    lines = st.text_area(
        "One caption per line · up to 90 characters each",
        key="captions",
        height=160,
        max_chars=2000,
    )
    duration = st.slider("Seconds per caption", 2, 5, 4)
    rows = [line.strip() for line in lines.splitlines() if line.strip()]
    st.caption(
        f"{len(rows) * duration}s · 60s maximum · MP4 + WAV up to 25 MB combined. Short footage holds the last frame. Long tracks are trimmed."
    )
    clip = st.file_uploader("Optional MP4 footage", type=["mp4"])
    voice = st.file_uploader("Optional WAV narration replaces clip audio", type=["wav"])
    start = st.number_input("Start footage at second", 0, 3600, 0) if clip else 0
    mute = st.checkbox("Mute original audio", disabled=bool(voice))
    if st.button("Render MP4", type="primary"):
        st.session_state.pop("movie", None)
        try:
            with st.spinner("Rendering vertical MP4…"):
                st.session_state.movie = render(
                    rows,
                    duration,
                    clip.getvalue() if clip else b"",
                    voice.getvalue() if voice else b"",
                    start,
                    mute,
                )
        except ValueError as exc:
            st.warning(str(exc))
    if "movie" in st.session_state:
        st.caption("Last render · render again after editing.")
        st.video(st.session_state.movie)
        st.download_button(
            "Download MP4", st.session_state.movie, "short.mp4", "video/mp4"
        )
