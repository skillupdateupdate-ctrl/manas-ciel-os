import shutil
from pathlib import Path
from typing import Iterator

import pytest

from core.config import Settings
from core.hybrid_rag import HybridRAG
from core.lakehouse import Lakehouse


@pytest.fixture(autouse=True)
def isolate(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    for key in Settings.model_fields:
        monkeypatch.delenv(key, raising=False)
    monkeypatch.delenv("MANAS_OWNER_PASSWORD", raising=False)
    monkeypatch.setenv("MANAS_OFFLINE", "1")
    monkeypatch.chdir(tmp_path)


@pytest.fixture
def lake() -> Iterator[Lakehouse]:
    db = Lakehouse()
    yield db
    db.close()


@pytest.fixture
def rag() -> Iterator[HybridRAG]:
    db = HybridRAG()
    yield db
    db.db.close()


@pytest.fixture
def headless_page():
    """Only a missing browser or a blocked launch can skip a browser check."""
    exe = next(
        (p for name in ("google-chrome", "chromium", "chromium-browser")
         if (p := shutil.which(name))),
        None,
    )
    if not exe:
        pytest.skip("Headless Chromium unavailable")
    from playwright.sync_api import Error, sync_playwright

    with sync_playwright() as engine:
        try:
            browser = engine.chromium.launch(executable_path=exe, timeout=15000)
        except Error as error:
            reason = str(error).casefold()
            if any(marker in reason for marker in (
                "operation not permitted", "permission denied", "no usable sandbox",
                "cannot open shared object file", "failed to move to new namespace",
            )):
                pytest.skip("Environment blocks headless Chromium startup")
            raise
        try:
            yield browser.new_page(offline=True)
        finally:
            browser.close()
