"""Common-year income comparisons and a separate currency unit converter."""

import json
import math
import re
from pathlib import Path

import httpx
import pandas as pd
import streamlit as st

INCOME = json.loads(Path(__file__).with_name("income_2025.json").read_text("utf8"))
FX_2025 = 87.1468
CODES = dict(
    zip(
        list(INCOME)[:10] + ["India"] + list(INCOME)[-10:],
        [
            "CHF",
            "NOK",
            "EUR",
            "ISK",
            "USD",
            "EUR",
            "SGD",
            "DKK",
            "QAR",
            "EUR",
            "INR",
            "SLE",
            "LRD",
            "XOF",
            "CDF",
            "SOS",
            "MWK",
            "MZN",
            "XAF",
            "MGA",
            "BIF",
        ],
        strict=True,
    )
)


def ranking() -> pd.DataFrame:
    frame = pd.DataFrame(INCOME.items(), columns=["Country", "Annual USD"]).sort_values(
        ["Annual USD", "Country"], ascending=[False, True]
    )
    frame["Annual INR"] = (frame["Annual USD"] * FX_2025).round().astype(int)
    frame["× India"] = (frame["Annual USD"] / INCOME["India"]).round(3)
    return frame


@st.cache_data(ttl=86400, show_spinner=False)
def rates() -> tuple[str, dict[str, float]]:
    r = httpx.get("https://open.er-api.com/v6/latest/INR", timeout=6, trust_env=False)
    data = r.raise_for_status().json()
    if (
        data["base_code"] != "INR"
        or not isinstance(data["rates"], dict)
        or data["rates"].get("INR") != 1
    ):
        raise ValueError("Unexpected currency response")
    valid = {
        k: v
        for k, v in data["rates"].items()
        if re.fullmatch("[A-Z]{3}", k)
        and type(v) in (float, int)
        and math.isfinite(v)
        and v > 0
    }
    return str(data["time_last_update_utc"]), valid


def world() -> None:
    st.subheader("India and the world · ఆదాయ పోలిక")
    st.write(
        "2025 gross national income per person, Atlas method. This includes income beyond wages. It cannot predict a client budget, hourly pay or local purchasing power."
    )
    df = ranking()
    st.write(
        f"**India · annual GNI per person**  US${INCOME['India']:,} · ₹{INCOME['India'] * FX_2025:,.0f}"
    )
    st.caption(
        f"{len(df)} reporting entries · 2025 average ₹{FX_2025} per US dollar for illustration. Countries without a 2025 figure are excluded."
    )
    view = st.radio(
        "Compare with India", ["Highest 10", "Lowest 10", "All"], horizontal=True
    )
    subset = (
        df.head(10)
        if view == "Highest 10"
        else df.tail(10).iloc[::-1]
        if view == "Lowest 10"
        else df
    )
    if view != "All":
        subset = pd.concat([df[df.Country == "India"], subset])
        st.bar_chart(subset.set_index("Country")["Annual USD"], horizontal=True)
    st.dataframe(subset, hide_index=True)
    st.download_button(
        "Download comparison", subset.to_csv(index=False), "income-2025.csv", "text/csv"
    )
    st.markdown(
        "[World Bank definition](https://data.worldbank.org/indicator/NY.GNP.PCAP.CD) · [2025 table used](https://en.wikipedia.org/wiki/List_of_countries_by_GNI_(nominal)_per_capita) · [FRED annual INR](https://fred.stlouisfed.org/series/AEXINUS)"
    )
    st.subheader("How much is ₹1 worth?")
    st.write(
        "Exchange units and income are separate. More currency units per rupee do not imply greater buying power."
    )
    st.markdown(
        "[Rates by ExchangeRate-API](https://www.exchangerate-api.com) · indicative daily values, cached 24 hours."
    )
    if st.button("Load currency comparison"):
        st.session_state.show_fx = True
    if st.session_state.get("show_fx"):
        try:
            stamp, values = rates()
        except (httpx.HTTPError, ValueError, KeyError, TypeError):
            st.warning(
                "Daily rates unavailable. Historical income comparisons remain available."
            )
            return
        st.text(stamp)
        amount = st.number_input("Amount in rupees", 1, 10000000, 1000)
        st.dataframe(
            [
                {
                    "Country": c,
                    "Code": k,
                    "Local per ₹1": values.get(k),
                    "₹ per unit": 1 / values[k] if k in values else None,
                    "Converted amount": round(values[k] * amount, 2)
                    if k in values
                    else None,
                }
                for c, k in CODES.items()
            ],
            hide_index=True,
        )
        code = st.selectbox("Other currencies", sorted(values))
        st.write(f"₹{amount:,} ≈ {values[code] * amount:,.4f} {code}")
