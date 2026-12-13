"""Optional separate deployment with mandatory owner authentication."""

import os
import tomllib
from pathlib import Path

import streamlit as st

from app import main


def start_personal() -> None:
    path = Path(".streamlit/secrets.toml")
    configured = os.getenv("MANAS_OWNER_PASSWORD") or (
        tomllib.loads(path.read_text("utf8")).get("MANAS_OWNER_PASSWORD")
        if path.is_file()
        else ""
    )
    if not configured:
        st.info(
            "Private workspace locked. Configure MANAS_OWNER_PASSWORD in private deployment secrets."
        )
        return
    main()


if __name__ == "__main__":
    start_personal()
