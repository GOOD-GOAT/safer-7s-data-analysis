"""Shared helpers for reading the City's count PDFs by word position.

The City's PDFs are printed reports, not data files. A naive "split each text
line on whitespace" reading goes wrong as soon as a table has blank cells,
because every value after the blank shifts one column to the left. So we read
each word together with its position on the page (pdfplumber gives the left
edge x0, right edge x1 and top of every word) and place values under the
column header they sit beneath.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

import pdfplumber

# Words closer than this (in PDF points, 1/72 inch) are joined into one word.
# pdfplumber's default (3) glues some adjacent header labels together, e.g.
# "Thru" and "Right" become "ThruRight"; 1.5 keeps them apart while still
# keeping every printed number whole.
X_TOLERANCE = 1.5
# Words whose tops are within this distance are on the same printed line.
Y_TOLERANCE = 3.5


@dataclass
class Word:
    text: str
    x0: float
    x1: float
    top: float

    @property
    def xc(self) -> float:
        """Horizontal centre of the word."""
        return (self.x0 + self.x1) / 2


@dataclass
class Line:
    page: int  # 1-based page number, as a reader of the PDF would count it
    top: float
    words: list[Word] = field(default_factory=list)

    @property
    def texts(self) -> list[str]:
        return [w.text for w in self.words]

    @property
    def text(self) -> str:
        return " ".join(self.texts)


def page_lines(page: "pdfplumber.page.Page", page_number: int) -> list[Line]:
    """All printed lines on a page, top to bottom, each with its words left to right."""
    words = [
        Word(w["text"], float(w["x0"]), float(w["x1"]), float(w["top"]))
        for w in page.extract_words(x_tolerance=X_TOLERANCE, keep_blank_chars=False)
    ]
    words.sort(key=lambda w: (w.top, w.x0))
    lines: list[Line] = []
    for w in words:
        if lines and abs(w.top - lines[-1].top) <= Y_TOLERANCE:
            lines[-1].words.append(w)
        else:
            lines.append(Line(page_number, w.top, [w]))
    for line in lines:
        line.words.sort(key=lambda w: w.x0)
    return lines


def pdf_lines(path) -> list[Line]:
    """Every line of every page of a PDF, in reading order."""
    out: list[Line] = []
    with pdfplumber.open(path) as pdf:
        for i, page in enumerate(pdf.pages, start=1):
            out.extend(page_lines(page, i))
    return out


# A printed whole number: "0", "7", "1,041" (thousands separators optional).
# Deliberately strict, so two numbers accidentally run together ("00",
# "1,0410") are rejected rather than read as one value.
_INT = re.compile(r"^(0|[1-9]\d{0,2}(,\d{3})*|[1-9]\d*)$")


def is_int(text: str) -> bool:
    return bool(_INT.match(text))


def to_int(text: str) -> int:
    if not is_int(text):
        raise ValueError(f"not a printed whole number: {text!r}")
    return int(text.replace(",", ""))


def clock_to_24h(clock: str, ampm: str) -> str:
    """'3:00', 'PM' -> '15:00'; '12:00', 'AM' -> '00:00'; '12:15', 'PM' -> '12:15'."""
    h, m = clock.split(":")
    h, m = int(h), int(m)
    ampm = ampm.upper()
    if ampm not in ("AM", "PM") or not (1 <= h <= 12) or not (0 <= m <= 59):
        raise ValueError(f"bad clock time {clock} {ampm}")
    if ampm == "AM":
        h = 0 if h == 12 else h
    else:
        h = 12 if h == 12 else h + 12
    return f"{h:02d}:{m:02d}"
