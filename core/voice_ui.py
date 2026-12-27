from pathlib import Path

import streamlit as st

source = (
    Path(__file__).resolve().parents[1] / "components/voice_bridge.html"
).read_text("utf8")
markup, js = source.split('<script type="module">')
voice = st.components.v2.component(
    "manas_voice", html=markup, js=js.split("</script>")[0]
)


def bridge(answer: str) -> str | None:
    state = voice(
        data={"answer": answer[:6000]},
        on_command_change=lambda: None,
        key="voice_bridge",
    )
    return state.command
