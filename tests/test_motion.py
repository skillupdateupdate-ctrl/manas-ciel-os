import json
import subprocess
from pathlib import Path

import pytest

from core.motion import SCENES, frame
from core.timeline import cut, intervals


def test_motion() -> None:
    from core.creator import BEATS, lines_for

    assert len(lines_for(BEATS)) == len(SCENES) == 9
    for index in range(9):
        first = frame(index, 0.2)
        assert first.size == (720, 1280)
        assert first.tobytes() != frame(index, 0.8).tobytes()


def test_intervals() -> None:
    assert intervals("60 240\n0 60", 240) == [(60, 240), (0, 60)]
    for spec in ("", "nan 3", "5 4", "1 1.2", "0 601", "0 1\n" * 13, "1 2 3", "0 900"):
        with pytest.raises(ValueError):
            intervals(spec, 700)
    with pytest.raises(ValueError):
        cut(b"bad", "1 2", False, False, False)


def test_cut(tmp_path: Path) -> None:
    path = tmp_path / "a.mp4"
    subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-f",
            "lavfi",
            "-i",
            "color=blue:s=160x90:r=24",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=440",
            "-t",
            "3",
            "-c:v",
            "libx264",
            "-c:a",
            "aac",
            str(path),
        ],
        check=True,
    )
    video = path.read_bytes()
    for vertical in (True, False):
        path.write_bytes(cut(video, "1.5 2.5\n0 1", vertical, not vertical, True))
        info = json.loads(
            subprocess.check_output(
                ["ffprobe", "-v", "error", "-show_streams", "-of", "json", str(path)]
            )
        )["streams"]
        assert info[0]["width"] == (540 if vertical else 960)
        assert abs(float(info[0]["duration"]) - 2) < 0.1
        assert len(info) == (2 if vertical else 1)


def test_narration(tmp_path: Path) -> None:
    from core.timeline import narrate

    audio = tmp_path / "take.wav"
    subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=350",
            "-t",
            "2",
            str(audio),
        ],
        check=True,
    )
    with pytest.raises(ValueError):
        narrate(b"", audio.read_bytes(), False, 1)
    original = tmp_path / "clip.mp4"
    subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-f",
            "lavfi",
            "-i",
            "color=c=navy:s=160x90:d=3",
            "-i",
            str(audio),
            "-c:a",
            "aac",
            str(original),
        ],
        check=True,
    )
    for music in (True, False):
        result = narrate(original.read_bytes(), audio.read_bytes(), music, 3)
        assert result[4:8] == b"ftyp"
