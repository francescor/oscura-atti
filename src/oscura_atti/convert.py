"""Turn other document formats into PDF before redaction.

- images (PNG, JPEG, TIFF, BMP, GIF): wrapped into a PDF, then OCR'd like a scan;
- office documents (DOC, DOCX, ODT, RTF, XLS, XLSX, ODS, PPT, PPTX, ODP): converted with
  LibreOffice in headless mode (must be installed: `soffice` on the PATH);
- plain text, CSV, XML, HTML: typeset into a simple PDF.

The redacted copy of a non-PDF document is always a PDF.
"""

from __future__ import annotations

import codecs
import re
import shutil
import subprocess
import tempfile
import textwrap
import unicodedata
from pathlib import Path

import pymupdf

IMAGE = (".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp", ".gif")
OFFICE = (".doc", ".docx", ".odt", ".rtf", ".xls", ".xlsx", ".ods", ".ppt", ".pptx", ".odp")
TEXT = (".txt", ".csv", ".xml", ".html", ".htm", ".json", ".md")
SUPPORTED = (".pdf", ".p7m") + IMAGE + OFFICE + TEXT

TEXT_SIZE, TEXT_LEADING, TEXT_MARGIN, TEXT_WIDTH = 8, 11, 40, 515   # points, on an A4 page
TEXT_COLUMNS = 105   # 8 pt Courier is 4.8 pt wide: 107 characters fit in the width
TEXT_ROWS = 65
# UTF-32 first: its little-endian mark starts with the UTF-16 one.
_BOMS = ((codecs.BOM_UTF32_LE, "utf-32"), (codecs.BOM_UTF32_BE, "utf-32"), (codecs.BOM_UTF8, "utf-8-sig"),
         (codecs.BOM_UTF16_LE, "utf-16"), (codecs.BOM_UTF16_BE, "utf-16"))
_INVISIBLE = re.compile("[\u00ad\u200b-\u200f\u2060\ufeff\x00-\x08\x0e-\x1b\x1f\x7f-\x84\x86-\x9f]")
_SPACES = re.compile("[\u00a0\u2000-\u200a\u202f\u205f\u3000]")
_SEPARATOR = re.compile(r"""[;,|<>{}\[\]"&?=]""")


class UnsupportedFormat(ValueError):
    pass


def extension(filename: str) -> str:
    name = filename.lower()
    if name.endswith(".p7m"):
        return ".p7m"
    return Path(name).suffix


def image_to_pdf(data: bytes, ext: str) -> bytes:
    img = pymupdf.open(stream=data, filetype=ext.lstrip("."))
    return img.convert_to_pdf()


def _wrap(line: str, width: int) -> list[str]:
    """Split a long line into rows of at most `width` characters.

    Never on a hyphen and, as long as there is a choice, never inside a value: tax codes, phones,
    e-mails cut in two would not be recognised. So: at spaces; then, for long strings without spaces
    (minified JSON, CSV), after a separator; anywhere only as a last resort.
    """
    rows = []
    for row in textwrap.wrap(line.expandtabs(4), width, replace_whitespace=False, break_on_hyphens=False,
                             break_long_words=False):
        while len(row) > width:
            cut = max((m.end() for m in _SEPARATOR.finditer(row, 0, width)), default=width)
            rows.append(row[:cut])
            row = row[cut:]
        rows.append(row)
    return rows or [""]


def decode_text(data: bytes) -> str:
    """Text files do not say their encoding: byte order mark, UTF-16, UTF-8, else Windows-1252.

    A wrong guess turns accented letters into other characters and can hide a name.
    """
    for bom, encoding in _BOMS:
        if data.startswith(bom):
            return data.decode(encoding, errors="replace")
    # UTF-16 without a mark: in Latin text one byte out of two is zero.
    even, odd = data[0::2].count(0), data[1::2].count(0)
    if max(even, odd) > len(data) * 0.2 and min(even, odd) < max(even, odd) * 0.1:
        return data.decode("utf-16-be" if even > odd else "utf-16-le", errors="replace")
    utf8 = data.decode("utf-8", errors="replace")
    invalid = utf8.count("\ufffd")
    if invalid and invalid > sum(1 for c in utf8 if c > "\x7f" and c != "\ufffd"):
        return data.decode("cp1252", errors="replace")   # a superset of the printable ISO-8859-1
    return utf8   # valid, or UTF-8 with a few damaged bytes


def _clean(text: str) -> str:
    """Characters that look the same get the same code: otherwise they would hide a value.

    Accents composed (NFC), special spaces and hyphens turned into the plain ones, invisible
    characters (zero-width space, soft hyphen, byte order mark) removed.
    """
    text = _INVISIBLE.sub("", unicodedata.normalize("NFC", text))
    return _SPACES.sub(" ", text).replace("\u2010", "-").replace("\u2011", "-")


def text_to_pdf(text: str) -> bytes:
    # A Unicode font (with MuPDF's own fallback fonts for other scripts), embedded: the base-14
    # fonts have Latin-1 only and print "?" for anything else (€, curly quotes, "Łukasz").
    font = pymupdf.Font("cour")
    doc = pymupdf.open()
    # Long lines are wrapped before counting the rows of a page: text out of the page would be lost.
    rows = []
    for line in _clean(text).splitlines():
        # Fallback glyphs (CJK, emoji) are wider than Courier's: fewer of them fit in a row.
        widest = max((font.glyph_advance(ord(c)) for c in set(line)), default=0) * TEXT_SIZE
        rows += _wrap(line, min(TEXT_COLUMNS, int(TEXT_WIDTH / widest)) if widest else TEXT_COLUMNS)
    rows = rows or [""]
    for start in range(0, len(rows), TEXT_ROWS):
        page = doc.new_page(width=595, height=842)
        writer = pymupdf.TextWriter(page.rect)
        for n, row in enumerate(rows[start:start + TEXT_ROWS]):
            if row:
                writer.append((TEXT_MARGIN, TEXT_MARGIN + TEXT_LEADING * (n + 1)), row, font=font,
                              fontsize=TEXT_SIZE)
        writer.write_text(page)
    return doc.tobytes(garbage=3, deflate=True)


def office_to_pdf(data: bytes, ext: str, timeout: int = 180) -> bytes:
    soffice = shutil.which("soffice") or shutil.which("libreoffice")
    if not soffice:
        raise UnsupportedFormat(f"{ext} needs LibreOffice (soffice) to be converted to PDF")
    with tempfile.TemporaryDirectory(prefix="oscura-atti-") as tmp:
        src = Path(tmp) / f"input{ext}"
        src.write_bytes(data)
        profile = Path(tmp) / "profile"   # a private profile lets conversions run in parallel
        subprocess.run([soffice, f"-env:UserInstallation=file://{profile}", "--headless", "--norestore",
                        "--convert-to", "pdf", "--outdir", tmp, str(src)],
                       check=True, timeout=timeout, capture_output=True)
        out = Path(tmp) / "input.pdf"
        if not out.exists():
            raise UnsupportedFormat(f"LibreOffice could not convert this {ext} file")
        return out.read_bytes()


def to_pdf(data: bytes, filename: str) -> tuple[bytes, str | None]:
    """Return (pdf_bytes, converted_from) where converted_from is None for PDF / .p7m input."""
    ext = extension(filename)
    if ext in (".pdf", ".p7m"):
        return data, None
    if ext in IMAGE:
        return image_to_pdf(data, ext), ext
    if ext in OFFICE:
        return office_to_pdf(data, ext), ext
    if ext in TEXT:
        return text_to_pdf(decode_text(data)), ext
    raise UnsupportedFormat(f"unsupported format: {ext or filename}")
