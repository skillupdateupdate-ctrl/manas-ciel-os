"""Generate public, reproducible assets only from the tracked templates and kit allowlist."""

import json
from pathlib import Path

from core.laptop_export import kit_zip
from core.tool_website_factory import DOCS, TOOLS, ai_toggle, build as build_tools
from core.voice_command_brain import ROOT, SHORTCUTS, aliases
from pipelines.build_portfolio import build as portfolio


def build(root: Path = DOCS) -> None:
    build_tools(root)
    portfolio(root / "index.html")
    markup, js = (
        (ROOT / "components/voice_bridge.html")
        .read_text("utf8")
        .split('<script type="module">')
    )
    voice = (ROOT / "core/voice_shell.html").read_text("utf8")
    for key, value in {
        "BRIDGE": markup,
        "VOICEJS": js.split("</script>")[0],
        "CARDS": json.dumps(SHORTCUTS, ensure_ascii=False),
        "ALIASES": json.dumps(aliases, ensure_ascii=False),
        "TOGGLE": ai_toggle("voice"),
    }.items():
        voice = voice.replace("@@" + key + "@@", value)
    (root / "voice.html").write_text(voice, encoding="utf8")
    names = {key: value[0].split("|")[0] for key, value in TOOLS.items()}
    names.update(
        index="choosing a calculator for an educational example",
        voice="preparing a bilingual voice shortcut",
    )
    ai = (
        (ROOT / "core/ai_shell.html")
        .read_text("utf8")
        .replace("@@NAMES@@", json.dumps(names))
    )
    (root / "ai.html").write_text(ai, encoding="utf8")
    (root / "laptop-kit.zip").write_bytes(kit_zip())


if __name__ == "__main__":
    build()
