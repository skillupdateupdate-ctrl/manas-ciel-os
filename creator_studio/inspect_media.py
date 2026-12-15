"""Local read-only FFmpeg measurements. No video encoding or upload."""

import argparse, json, subprocess, statistics
from pathlib import Path
import numpy as np


def run(args):
    return subprocess.run(args, check=True, stdout=subprocess.PIPE, timeout=240).stdout


def measure(path):
    path = str(Path(path).resolve(strict=True))
    info = json.loads(
        run(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_streams",
                "-show_format",
                "-of",
                "json",
                path,
            ]
        )
    )
    duration = float(info["format"]["duration"])
    if not 0 < duration <= 300:
        raise ValueError("Use a short clip up to five minutes")
    base = [
        "ffmpeg",
        "-nostdin",
        "-v",
        "error",
        "-xerror",
        "-protocol_whitelist",
        "file,pipe",
        "-i",
        path,
    ]
    times = json.loads(
        run(
            [
                "ffprobe",
                "-v",
                "error",
                "-select_streams",
                "v:0",
                "-show_frames",
                "-show_entries",
                "frame=best_effort_timestamp_time",
                "-of",
                "json",
                path,
            ]
        )
    )["frames"]
    if not times or len(times) > 40000:
        raise ValueError("Expected 1–40000 frames")
    start = float(times[0]["best_effort_timestamp_time"])
    pts = [round(float(t["best_effort_timestamp_time"]) - start, 6) for t in times]
    frames = np.frombuffer(
        run(
            base
            + [
                "-map",
                "0:v:0",
                "-vf",
                "scale=48:32,format=gray",
                "-vsync",
                "0",
                "-f",
                "rawvideo",
                "-",
            ]
        ),
        dtype=np.uint8,
    ).reshape(-1, 1536)
    if len(pts) != len(frames):
        raise ValueError("Frame count mismatch")
    scores = [0.0] + [
        round(float(np.abs(a.astype(np.int16) - b).mean()), 2)
        for a, b in zip(frames, frames[1:])
    ]
    events = []
    for t, d in zip(pts, scores):
        if d >= 25 and (not events or t - events[-1] >= 0.4):
            events.append(t)
    levels = []
    if any(s["codec_type"] == "audio" for s in info["streams"]):
        audio = np.frombuffer(
            run(
                base + ["-map", "0:a:0", "-ac", "1", "-ar", "16000", "-f", "f32le", "-"]
            ),
            dtype="<f4",
        )
        for i in range(0, len(audio), 800):
            levels.append(
                [
                    i / 16000,
                    round(
                        float(
                            10
                            * np.log10(
                                max(1e-10, float(np.mean(audio[i : i + 800] ** 2)))
                            )
                        ),
                        2,
                    ),
                ]
            )
    return dict(
        seconds=duration,
        frames=len(pts),
        first_motion=next((t for t, d in zip(pts, scores) if t < 3 and d >= 5), None),
        changes=events,
        frame_delta=list(zip(pts, scores)),
        audio_dbfs=levels,
    )


def guide(refs):
    lines = [
        Path(__file__).with_name("AGENTS.md").read_text(encoding="utf8"),
        "## Local measurements · unconfirmed changes",
    ]
    gaps = []
    for i, r in enumerate(refs, 1):
        gaps.extend(round(b - a, 3) for a, b in zip(r["changes"], r["changes"][1:]))
        lines.append(
            f"- R{i} · {r['frames']} frames · first motion candidate {r['first_motion']} · change candidates (seconds) {r['changes']} · {len(r['audio_dbfs'])} audio windows"
        )
    if gaps:
        lines.append(
            f"Median change interval {statistics.median(gaps):.3f} s vs 3.5 s suggested."
        )
    return "\n".join(lines)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("refs", nargs=5, type=Path)
    p.add_argument("--rough", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    if len({x.resolve() for x in args.refs + [args.rough]}) != 6:
        p.error("Select six different files")
    refs = [measure(r) for r in args.refs]
    rough = measure(args.rough)
    args.out.mkdir(parents=True, exist_ok=False)
    (args.out / "AGENTS.md").write_text(guide(refs), encoding="utf8")
    (args.out / "measurements.json").write_text(
        json.dumps(dict(references=refs, rough=rough)), encoding="utf8"
    )
    print("Open measurements.json in Creator Studio. No render was performed.")


if __name__ == "__main__":
    main()
