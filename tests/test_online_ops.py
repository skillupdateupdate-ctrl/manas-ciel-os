import io
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
from pypdf import PdfReader

from agents.ops_and_defensive_swarm import SERVICES
from agents.ops_and_defensive_swarm import OnlineEmpireOps as Ops
from core.lakehouse import Lakehouse


@pytest.mark.parametrize("service", SERVICES)
@pytest.mark.parametrize("kind", ["Invoice", "Proposal"])
def test_exports(service: str, kind: str) -> None:
    d = date(2026, 12, 13)
    files = Ops.compile_document(
        kind, service, "Team", "<b>New</b>", "ABC123", "USD", 3, "25.50", d, d
    )
    assert b"&lt;b&gt;" in files["html"] and b"USD 76.50" in files["md"]
    text = " ".join(
        page.extract_text() for page in PdfReader(io.BytesIO(files["pdf"])).pages
    )
    assert kind in text and "USD 76.50" in text and "ABC123" in text
    messages = Ops.outreach(service, "Ed team", "Analyst")
    assert (
        set(messages) == {"Email", "LinkedIn", "Telegram"}
        and "Ed team" in messages["Email"]
    )


@pytest.mark.parametrize(
    "platform,fee",
    [
        ("PayPal international", "4.70"),
        ("Gumroad direct + card", "13.70"),
        ("Gumroad Discover", "30.00"),
        ("Instamojo standard", "5"),
        ("Instamojo digital goods", "8"),
    ],
)
def test_payout(platform: str, fee: str) -> None:
    result = Ops.payout(platform, "100", "84")
    assert result.fees == Decimal(fee)
    assert result.net_inr == (100 - Decimal(fee)) * (
        84 if result.currency == "USD" else 1
    )


def test_ledger(lake: Lakehouse) -> None:
    engine = Ops(lake)
    lake.add("business_ledger", "private", 50, "test")
    entry = Ops.payout("PayPal international", "100", "80", "5", "0", "10", "20", "2")
    assert entry.net_inr == Decimal("6585.60") and entry.net_usd == Decimal("82.32")
    for expected in (True, False):
        assert engine.record("abc", "O'Reilly", "Digital product", entry) is expected
    assert lake.query("SELECT sum(net_inr) FROM online_revenue") == [(entry.net_inr,)]
    assert lake.query("SELECT sum(amount) FROM business_ledger") == [(50,)]
    with pytest.raises(ValueError):
        Ops.payout("Direct", "1", "0")
    with pytest.raises(ValueError):
        Ops.payout("Direct", "-1", "83")


def test_portfolio() -> None:
    page = (Path(__file__).parents[1] / "docs/index.html").read_text("utf8")
    assert page == Ops.landing() and all(name in page for name in SERVICES)
    assert 'data-contact="team@example.org"' in Ops.landing("team@example.org")
    with pytest.raises(ValueError):
        Ops.landing('x"><script>')


def test_service_screen() -> None:
    from streamlit.testing.v1 import AppTest

    import app

    page = AppTest.from_file(str(Path(app.__file__)), default_timeout=30).run()
    page.button(key="open_Online services & ops").click().run()
    for field in page.text_input:
        if field.label in ("Client or prospect", "Unique receipt ID", "Reference"):
            field.set_value("demo")
    for field in page.number_input:
        if field.label in ("Unit price", "Gross USD"):
            field.set_value(100.0)
        if field.label.startswith("INR per USD"):
            field.set_value(80.0)
    page.run()
    assert not page.exception and not page.error
    assert len(page.get("download_button")) >= 5
    next(b for b in page.button if b.label == "Record settled revenue").click().run()
    assert not page.error and page.success and page.dataframe
    assert page.dataframe[0].value.iloc[0]["Client"] == "demo"
    fresh = AppTest.from_file(str(Path(app.__file__)), default_timeout=30).run()
    fresh.button(key="open_Online services & ops").click().run()
    assert not fresh.dataframe


def test_owner_gate(monkeypatch: pytest.MonkeyPatch) -> None:
    from streamlit.testing.v1 import AppTest

    import app

    monkeypatch.setenv("MANAS_OWNER_PASSWORD", "test-only")
    page = AppTest.from_file(str(Path(app.__file__)), default_timeout=30).run()
    assert not page.metric
    page.text_input[0].set_value("test-only").run()
    page.button(key="open_Command center").click().run()
    assert len(page.metric) == 5


def test_public_config(tmp_path: Path) -> None:
    from pipelines.build_portfolio import build

    cfg = Ops.public_config()
    page = build(tmp_path / "docs/index.html").read_text("utf8")
    assert cfg["profile"] in page and ('data-contact="' + cfg["email"] + '"') in page
