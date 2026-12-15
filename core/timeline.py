"""Trim a single MP4 into an ordered sequence of audio-synchronised cuts."""

import hashlib
import json
import math
import subprocess
import tempfile
from pathlib import Path

import streamlit as st

from core.studio import GATE


def intervals(spec: str, duration: float) -> list[tuple[float, float]]:
    ranges = []
    for line in spec.splitlines():
        if not line.strip():
            continue
        try:
            start, end = map(float, line.split())
        except ValueError as exc:
            raise ValueError(
                "Enter start and end seconds separated by a space, one cut per line."
            ) from exc
        if not (
            0 <= start < end <= duration and end - start >= 0.5 and math.isfinite(end)
        ):
            raise ValueError(
                f"Each cut needs at least half a second within 0–{duration:.2f} seconds."
            )
        ranges.append((start, end))
    if not 1 <= len(ranges) <= 12 or sum(b - a for a, b in ranges) > 600:
        raise ValueError("Use 1–12 cuts totalling at most 10 minutes.")
    return ranges


def cut(source: bytes, spec: str, portrait: bool, muted: bool, fade: bool) -> bytes:
    if source[4:8] != b"ftyp" or len(source) > 25 * 1024**2:
        raise ValueError("Choose an MP4 up to 25 MB.")
    if not GATE.acquire(blocking=False):
        raise ValueError("Another render is running. Try again shortly.")
    try:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "in.mp4").write_bytes(source)

            def run(cmd: list[str], timeout: int) -> bytes:
                return subprocess.run(
                    cmd,
                    cwd=root,
                    check=True,
                    timeout=timeout,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.DEVNULL,
                ).stdout

            guard = [
                "-v",
                "error",
                "-max_alloc",
                "67108864",
                "-protocol_whitelist",
                "file",
                "-f",
                "mov",
            ]
            meta = json.loads(
                run(
                    [
                        "ffprobe",
                        *guard,
                        "-show_entries",
                        "stream=codec_type,width,height,duration",
                        "-of",
                        "json",
                        "in.mp4",
                    ],
                    10,
                )
            )
            video = next(
                (s for s in meta["streams"] if s["codec_type"] == "video"), None
            )
            if (
                not video
                or video["width"] * video["height"] > 2073600
                or "duration" not in video
            ):
                raise ValueError("Use a standard MP4 up to 1080p with known duration.")
            sound = not muted and any(
                s["codec_type"] == "audio" for s in meta["streams"]
            )
            cuts = intervals(spec, float(video["duration"]))
            w, h = (540, 960) if portrait else (960, 540)
            parts = []
            for i, (start, end) in enumerate(cuts):
                length = end - start
                vf = f"scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:color=0x10253b,setsar=1,fps=24"
                if fade:
                    vf += f",fade=in:d=0.15,fade=out:st={length - 0.15}:d=0.15"
                cmd = [
                    "ffmpeg",
                    "-nostdin",
                    "-filter_threads",
                    "1",
                    *guard,
                    "-threads",
                    "1",
                    "-max_pixels",
                    "2073600",
                    "-ss",
                    str(start),
                    "-i",
                    "in.mp4",
                    "-map",
                    "0:v:0",
                    "-vf",
                    vf,
                    "-t",
                    str(length),
                    "-c:v",
                    "libx264",
                    "-threads",
                    "2",
                    "-preset",
                    "veryfast",
                    "-pix_fmt",
                    "yuv420p",
                    "-crf",
                    "21",
                    "-maxrate",
                    "900k",
                    "-bufsize",
                    "1500k",
                ]
                if sound:
                    af = "aresample=async=1:first_pts=0,apad"
                    if fade:
                        af += f",afade=in:d=0.1,afade=out:st={length - 0.1}:d=0.1"
                    cmd += [
                        "-map",
                        "0:a:0",
                        "-af",
                        af,
                        "-c:a",
                        "aac",
                        "-ar",
                        "44100",
                        "-ac",
                        "2",
                        "-b:a",
                        "96k",
                    ]
                name = f"part{i}.mp4"
                run(cmd + ["-map_metadata", "-1", "-map_chapters", "-1", name], 180)
                parts.append("file " + name)
            (root / "parts.txt").write_text("\n".join(parts) + "\n", encoding="ascii")
            run(
                [
                    "ffmpeg",
                    "-nostdin",
                    "-v",
                    "error",
                    "-f",
                    "concat",
                    "-safe",
                    "1",
                    "-i",
                    "parts.txt",
                    "-c",
                    "copy",
                    "-movflags",
                    "+faststart",
                    "out.mp4",
                ],
                30,
            )
            info = json.loads(
                run(
                    [
                        "ffprobe",
                        *guard,
                        "-select_streams",
                        "v:0",
                        "-show_entries",
                        "stream=duration",
                        "-of",
                        "json",
                        "out.mp4",
                    ],
                    10,
                )
            )
            if not info.get("streams") or abs(
                float(info["streams"][0].get("duration", 0))
                - sum(b - a for a, b in cuts)
            ) > 0.12 * len(cuts):
                raise ValueError("Export was incomplete. Check the cut points.")
            return (root / "out.mp4").read_bytes()
    except (OSError, subprocess.SubprocessError, KeyError, json.JSONDecodeError) as exc:
        raise ValueError(
            "Could not edit this MP4. Try a smaller standard recording."
        ) from exc
    finally:
        GATE.release()


def workspace() -> None:
    st.caption(
        "Use your own MP4 up to 25 MB and 1080p. Processing runs on the server. Keep private recordings off public deployments."
    )
    source = st.file_uploader("Recording", type=["mp4"], key="cut_source")
    if source is None:
        st.session_state.pop("cut_video", None)
        return
    data = source.getvalue()
    st.video(data)
    spec = st.text_area(
        "Keep these seconds, in this order",
        placeholder="0 3\n10 17\n4 8",
        help="Example — 10 17 keeps seconds 10 through 17. Use a new line per cut.",
        max_chars=400,
    )
    portrait = st.radio(
        "Frame", ["Landscape 16:9", "Portrait 9:16"], horizontal=True
    ).startswith("Portrait")
    muted = st.checkbox("Remove audio")
    fade = st.checkbox("Fade at each cut")
    signature = (hashlib.sha256(data).digest(), spec, portrait, muted, fade)
    if st.session_state.get("cut_key") != signature:
        st.session_state.pop("cut_video", None)
        st.session_state.cut_key = signature
    if spec.strip():
        try:
            ranges = intervals(spec, math.inf)
        except ValueError as exc:
            st.info(str(exc))
            return
        st.caption(f"{len(ranges)} cuts · {sum(b - a for a, b in ranges):.1f} seconds")
        if st.button("Export my edit"):
            try:
                with st.spinner("Cutting and joining…"):
                    st.session_state.cut_video = cut(data, spec, portrait, muted, fade)
            except ValueError as exc:
                st.warning(str(exc))
    if "cut_video" in st.session_state:
        st.video(st.session_state.cut_video)
        st.download_button(
            "Save edit",
            st.session_state.cut_video,
            "my-edit.mp4",
            "video/mp4",
            on_click="ignore",
        )


def narrate(video: bytes, recording: bytes, music: bool, seconds: int) -> bytes:
    """Add recorded PCM narration, lowering music underneath the speaker."""
    import io
    import wave

    if len(recording) > 12 * 1024**2:
        raise ValueError("Keep your recording under 12 MB.")
    try:
        with wave.open(io.BytesIO(recording)) as wav:
            if wav.getnframes() / wav.getframerate() > seconds + 0.05:
                raise ValueError(
                    f"Record within {seconds} seconds so no words are cut off."
                )
    except (wave.Error, EOFError) as exc:
        raise ValueError("Record a new WAV take.") from exc
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        (root / "picture.mp4").write_bytes(video)
        (root / "take.wav").write_bytes(recording)
        mix = f"[1:a]highpass=f=75,loudnorm=I=-16:TP=-2:LRA=9,aresample=44100,apad,atrim=duration={seconds}"
        if music:
            mix += "[voice];[0:a]volume=0.14[bed];[voice][bed]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.95"
        try:
            run = [
                "ffmpeg",
                "-v",
                "error",
                "-nostdin",
                "-i",
                "picture.mp4",
                "-f",
                "wav",
                "-i",
                "take.wav",
                "-filter_complex",
                mix + "[out]",
                "-map",
                "0:v:0",
                "-map",
                "[out]",
                "-c:v",
                "copy",
                "-c:a",
                "aac",
                "-ar",
                "44100",
                "-movflags",
                "+faststart",
                "mix.mp4",
            ]
            subprocess.run(
                run, cwd=root, timeout=35, check=True, stderr=subprocess.DEVNULL
            )
            return (root / "mix.mp4").read_bytes()
        except (OSError, subprocess.SubprocessError) as exc:
            raise ValueError("Could not mix the recording. Try a new take.") from exc
