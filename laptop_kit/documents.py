"""Local assets. This module uses only the standard library."""

from __future__ import annotations

import csv
import hashlib
import html
import re
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

MAX_BYTES = 4 * 1024 * 1024
CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]")
NS = "http://schemas.openxmlformats.org/"
CT = f"""<Types xmlns="{NS}package/2006/content-types">
<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
</Types>"""
RELS = f"""<Relationships xmlns="{NS}package/2006/relationships">
<Relationship Id="rId1" Type="{NS}officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>
</Relationships>"""


def clean_csv(source: Path, target: Path) -> dict:
    """Stream data as text into Word, preserving leading zeros and original input."""
    if source.is_symlink() or source.stat().st_size > MAX_BYTES:
        raise ValueError("Use regular CSV files up to 4 MiB each.")
    seen = set()
    counts = {"kept": 0, "blank": 0, "duplicates": 0, "uneven": 0}
    width = 0
    temp = target.with_suffix(".docx.part")
    try:
        with (
            source.open("r", encoding="utf-8-sig", newline="") as stream,
            ZipFile(temp, "w", ZIP_DEFLATED) as file,
        ):
            file.writestr("[Content_Types].xml", CT)
            file.writestr("_rels/.rels", RELS)
            with file.open("word/document.xml", "w") as xml:

                def line(value):
                    xml.write(
                        (
                            "<w:p><w:r><w:t>"
                            + html.escape(value)
                            + "</w:t></w:r></w:p>"
                        ).encode("utf-8")
                    )

                xml.write(
                    f'<w:document xmlns:w="{NS}wordprocessingml/2006/main"><w:body>'.encode()
                )
                line("CSV review • " + source.name)
                for n, row in enumerate(csv.reader(stream, strict=True), 1):
                    if n > 25000 or len(row) > 256:
                        raise ValueError(
                            "Split files above 25,000 rows or 256 columns."
                        )
                    values = [CONTROL.sub("", cell).strip() for cell in row]
                    if not any(values):
                        counts["blank"] += 1
                        continue
                    digest = hashlib.sha256(repr(values).encode()).digest()
                    if digest in seen:
                        counts["duplicates"] += 1
                        continue
                    seen.add(digest)
                    width = width or len(values)
                    irregular = len(values) != width
                    counts["uneven"] += irregular
                    counts["kept"] += 1
                    line(
                        f"{n}{' • check width' if irregular else ''}   "
                        + "   |   ".join(v or "—" for v in values)
                    )
                line(
                    "Rows, including header • "
                    + " · ".join(f"{k} {v}" for k, v in counts.items())
                )
                xml.write(b"</w:body></w:document>")
        temp.replace(target)
    finally:
        temp.unlink(missing_ok=True)
    return counts


def batch(inbox: Path, outputs: Path) -> str:
    good, bad = 0, 0
    outputs.mkdir(parents=True, exist_ok=True)
    for source in inbox.glob("*.csv"):
        try:
            clean_csv(source, outputs / (source.stem + ".docx"))
            good += 1
        except (csv.Error, ValueError, OSError, UnicodeError):
            bad += 1
    if not (good or bad):
        return "Open Inbox and drop in UTF-8 CSV files first."
    return f"Saved {good} Word reports · {bad} skipped. Check UTF-8, size and file permissions."


def asset(kind: str, topic: str) -> str:
    """Plain, self-contained local drafts with no remote resources or form submissions."""
    title = html.escape(" ".join(topic.split())[:180])
    if not title or kind not in {"shorts", "lead"}:
        raise ValueError("Choose a topic for the draft.")
    if kind == "lead":
        content = f"""<p>Save this one-page checklist • Comment <b>GUIDE</b> on the original post.</p>
<h2>Your next three moves</h2>
<label><input type="checkbox">Write the outcome you need from {title} in one sentence.</label>
<label><input type="checkbox">Compare a small example with the original source and record any mismatch.</label>
<label><input type="checkbox">Repeat the example with one changed input. Save both results before sharing.</label>
<button onclick="window.print()">Print / Save PDF</button>"""
    else:
        content = f"""<h2>30-second vertical storyboard</h2>
<p>00–04 • “How can you check {title} in half a minute?” Zoom in on a single example.</p>
<p>04–12 • “Start here.” Draw an arrow to the original input, then show the source and date.</p>
<p>12–22 • “Now change one detail.” Match-cut to the new result. Label exactly what changed.</p>
<p>22–27 • “Would it still work with a different input?” Hold on the comparison.</p>
<p>27–30 • “Comment GUIDE for the checklist.” Show the saved page.</p>
<small>Check the source, screen permissions and actual outcome before recording.</small>"""
    return f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{title}</title>
<style>body{{font:1.15rem/1.6 system-ui;max-width:38rem;margin:8vh auto;padding:1rem;
background:#102031;color:#f2f8ff;overflow-wrap:anywhere}}h2{{color:#92ddcf}}label,button{{display:block;
padding:1rem;margin:1rem 0;border:1px solid #7394a1;border-radius:1rem}}button{{cursor:pointer;
font:inherit}}@media print{{body,h2{{color:black;background:white}}button{{display:none}}}}</style>
<main><small>MANAS-CIEL / FIELD NOTES</small><h1>{title}</h1>{content}</main></html>"""
