"""A reproducible, source-only Windows download. Never walk the working directory."""

from io import BytesIO
from pathlib import Path
from zipfile import ZIP_STORED, ZipFile, ZipInfo

FILES = (
    "laptop_voice_bridge.py",
    "autonomous_daemon.py",
    "windows_input.py",
    "documents.py",
    "voice_pad.html",
    "desktop_agent_profiles.json",
    "START_VOICE_LAPTOP.bat",
    "INSTALL_AUTOSTART_OPTIONAL.bat",
    "REMOVE_AUTOSTART.bat",
    "README.md",
)


def kit_zip() -> bytes:
    kit = Path(__file__).resolve().parents[1] / "laptop_kit"
    buffer = BytesIO()
    with ZipFile(buffer, mode="w") as archive:
        for name in FILES:
            source = kit / name
            if source.is_symlink() or not source.is_file():
                raise ValueError(f"Missing kit source: {name}")
            data = source.read_bytes()
            if name.endswith(".bat"):
                data = data.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
            archive.writestr(ZipInfo(f"laptop_kit/{name}"), data, ZIP_STORED)
    return buffer.getvalue()
