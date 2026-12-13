"""A small, deterministic CSV review. Keep all rows and make each change auditable."""

import csv
import io
import re
from dataclasses import dataclass
from html import escape

import streamlit as st
from openpyxl import Workbook
from openpyxl.cell import WriteOnlyCell
from openpyxl.styles import Font, PatternFill

SAMPLE = b"""Booking,Workshop,Seats,Status
001, Excel basics ,2,Confirmed
002,Python,1,Pending
003,Excel basics,3,Confirmed
004,Data charts,,Pending
002,Python,1,Pending
005, Python,2,Confirmed
006,Data charts,1,
007,Excel basics,1,Confirmed
"""
PITCH = "I help course teams check registration spreadsheets for repeated entries and blank fields. My sample keeps every booking and shows exactly what changed. Would a review like this help before your next workshop? Please share only column headings and fictional examples."


@dataclass
class Report:
    columns: list[str]
    original: list[list[str]]
    cleaned: list[list[str]]
    notes: list[str]
    duplicates: int
    missing: int
    trimmed: int

    def summary(self) -> str:
        return f"{len(self.original)} rows kept · {self.duplicates} repeated row{'' if self.duplicates == 1 else 's'} · {self.missing} blank cells · {self.trimmed} cells trimmed"

    def changes(self) -> list[list[str]]:
        return [[str(i), note] for i, note in enumerate(self.notes, 1) if note]

    def workbook(self) -> bytes:
        book = Workbook(write_only=True)
        for title, header, records in [
            ("Review", ["Data row", "Check"], self.changes()),
            ("Cleaned", self.columns, self.cleaned),
            ("Original", self.columns, self.original),
        ]:
            tab = book.create_sheet(title)
            tab.freeze_panes = "A2"
            if title == "Review":
                tab.column_dimensions["B"].width = 80
            for i, row in enumerate([header, *records]):
                cells = []
                for value in row:
                    cell = WriteOnlyCell(tab, value=value)
                    cell.data_type = "s"
                    if i == 0:
                        cell.font = Font(bold=True, color="FFFFFF")
                        cell.fill = PatternFill("solid", fgColor="164565")
                    cells.append(cell)
                tab.append(cells)
        result = io.BytesIO()
        book.save(result)
        return result.getvalue()


def review(raw: bytes) -> Report:
    if len(raw) > 2_000_000:
        raise ValueError("Use a UTF-8 CSV under 2 MB.")
    try:
        text = raw.decode("utf-8-sig")
        if re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]", text):
            raise ValueError(
                "Unsupported control characters. Export a plain UTF-8 CSV."
            )
        reader = csv.reader(io.StringIO(text, newline=""), strict=True)
        columns = next(reader, [])
        if (
            not 2 <= len(columns) <= 50
            or any(not c.strip() or len(c) > 80 for c in columns)
            or len({c.strip().casefold() for c in columns}) != len(columns)
        ):
            raise ValueError("Use 2–50 unique, named columns with a comma separator.")
        result = Report(columns, [], [], [], 0, 0, 0)
        seen: dict[tuple[str, ...], int] = {}
        for i, row in enumerate(reader, 1):
            if i * len(columns) > 50000:
                raise ValueError(
                    "Split this file into sections of 50,000 cells or fewer."
                )
            if len(row) != len(columns):
                raise ValueError(
                    f"Data row {i} has {len(row)} fields. Expected {len(columns)}. Check commas and blank lines."
                )
            if any(len(c) > 32000 for c in row):
                raise ValueError("A cell exceeds the workbook size limit.")
            trimmed = [c.strip() for c in row]
            flags = []
            for label, before, after in zip(columns, row, trimmed, strict=True):
                if before != after:
                    flags.append(f"Trimmed spaces in {label}")
                    result.trimmed += 1
                if not after:
                    flags.append(f"Missing {label}")
                    result.missing += 1
            key = tuple(trimmed)
            if key in seen:
                result.duplicates += 1
                flags.append(
                    f"Matches row {seen[key]} after trimming. Confirm before removing."
                )
            else:
                seen[key] = i
            result.original.append(row)
            result.cleaned.append(trimmed)
            result.notes.append(" · ".join(flags))
    except (csv.Error, UnicodeDecodeError) as exc:
        raise ValueError("Check CSV quoting and save as UTF-8.") from exc
    if not result.original:
        raise ValueError("Include at least one data row.")
    return result


def sample_page() -> str:
    report = review(SAMPLE)
    rows = "".join(
        f"<tr><td>{i}</td><td>{escape(' / '.join(row))}</td><td>{escape(note or 'No change')}</td></tr>"
        for i, (row, note) in enumerate(
            zip(report.cleaned, report.notes, strict=True), 1
        )
    )
    return f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Workshop registration review · MANAS-CIEL</title>
<style>body{{margin:0;background:#071323;color:#f0f5fa;font:17px/1.55 system-ui}}main{{max-width:850px;margin:auto;padding:6vw}}small,a,strong{{color:#61e4cd}}h1{{font-size:clamp(32px,5vw,54px);line-height:1.08}}section{{background:#12283f;padding:1.1rem;border-radius:16px}}td,th{{border-bottom:1px solid #47617b;text-align:left;padding:.65rem .3rem;vertical-align:top}}table{{border-collapse:collapse;width:100%;font-size:clamp(13px,2.7vw,16px)}}@media print{{body,small,a,strong{{color:#111;background:white}}section{{background:#eee}}}}</style>
<main><small>MANAS-CIEL &nbsp; / &nbsp; SYNTHETIC PORTFOLIO SAMPLE</small>
<h1>Can we trust this workshop list?</h1>
<p>Eight registrations came in. Before counting seats, the coordinator needs to check one repeat booking and two incomplete entries.</p>
<section><strong>{report.summary()}</strong><p>Rows 2 and 5 match. Counting both could overstate demand. Row 4 has no seat count, and row 7 has no status. Ask the organizer to confirm these records before reporting totals.</p>
Before <code>“ Excel basics ”</code> → After <code>“Excel basics”</code></section>
<h2>What changed</h2><table><tr><th>Row</th><th>Booking / workshop / seats / status</th><th>Review notes</th></tr>{rows}</table>
<p>Only surrounding whitespace changed. All IDs retain their leading zeros. No values were guessed or records deleted. The check covers exact repeats after trimming, not spelling variations.</p>
<a href="https://manas-ciel-os.streamlit.app/">Try the review in MANAS-CIEL → Command center → Spreadsheet review</a>
</main></html>"""


def panel() -> None:
    st.subheader("Spreadsheet review · డేటా తనిఖీ")
    st.caption(
        "Start with the fictional workshop list. Use only non-sensitive CSVs you have permission to process. Uploads go to this server."
    )
    file = st.file_uploader(
        "Optional UTF-8 CSV · 2 MB, 50,000 cells", type=["csv"], key="review_csv"
    )
    try:
        report = review(file.getvalue() if file is not None else SAMPLE)
    except ValueError as exc:
        st.warning(str(exc))
        return
    st.write(
        "Uploaded file" if file is not None else "Example · workshop registrations"
    )
    st.write(report.summary())
    for i, note in report.changes()[:10]:
        st.text(f"Row {i} — {note}")
    st.caption(
        "Shows up to ten flagged rows. Row 1 is the first record after the header. Workbook values are text. Only surrounding whitespace is removed."
    )
    if st.button("Prepare review workbook"):
        st.download_button(
            "Download Excel review", report.workbook(), "review.xlsx", on_click="ignore"
        )
    if file is None:
        st.download_button(
            "Save sample CSV", SAMPLE, "workshops.csv", on_click="ignore"
        )
        st.download_button(
            "Save portfolio example", sample_page(), "sample.html", on_click="ignore"
        )
        st.text(PITCH)
