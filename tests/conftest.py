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
