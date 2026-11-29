"""Other formats: images, office documents, text."""

import shutil
import subprocess

import pymupdf
import pytest

from oscura_atti import service, synthetic
from oscura_atti.bench import output_text, present
from oscura_atti.convert import TEXT_COLUMNS, UnsupportedFormat, _wrap, decode_text, text_to_pdf, to_pdf

HAS_SOFFICE = shutil.which("soffice") is not None
HAS_TESSERACT = shutil.which("tesseract") is not None


def test_text_file():
    out, rep = service.redact_file("Il sig. Mario Rossi, nato a Treviso il 01/02/1960.".encode(), "nota.txt")
    text = output_text(out, ocr=False)
    assert "rossi" not in text and rep["converted_from"] == ".txt"


@pytest.mark.parametrize("length", [20, 105, 106, 107, 108, 150, 400, 5000])
def test_text_with_long_lines_is_not_lost(length):
    # Pages whose wrapped lines did not fit used to come out empty, without an error.
    text = "\n".join(" ".join(f"w{n}x{i}" for i in range(length // 6 + 1))[:length] for n in range(70))
    with pymupdf.open(stream=text_to_pdf(text), filetype="pdf") as doc:
        assert "".join("".join(p.get_text() for p in doc).split()) == "".join(text.split())


@pytest.mark.parametrize("text", ["x" * 20000, "a;b,c|" * 3000, "\t".join(["col"] * 2000), "àèìòù" * 2000,
                                  "\n" * 300 + "end", ""])
def test_text_without_spaces_is_not_lost(text):
    with pymupdf.open(stream=text_to_pdf(text), filetype="pdf") as doc:
        assert "".join("".join(p.get_text() for p in doc).split()) == "".join(text.split())


def test_wrap_does_not_cut_values():
    code = synthetic.tax_code("RSSMRA60B01Z999")
    for pad in range(TEXT_COLUMNS + 1):
        for line in ("x" * pad + " " + code + " tel. 0423-555-123 " + "y " * 60,
                     "x" * pad + ";" + code + ";0423-555-123;" + "y;" * 60):
            rows = _wrap(line, TEXT_COLUMNS)
            assert max(map(len, rows)) <= TEXT_COLUMNS
            assert any(code in r for r in rows) and any("0423-555-123" in r for r in rows)


def test_text_long_line_is_redacted():
    code = synthetic.tax_code("RSSMRA60B01Z999")
    for pad in range(0, TEXT_COLUMNS + 1, 3):
        line = ("atto " * 30)[:pad].ljust(pad, "o") + f" il sig. Mario Rossi, codice fiscale {code}, " + "testo " * 40
        out, _ = service.redact_file(line.encode(), "nota.txt")
        text = output_text(out, ocr=False)
        assert "rossi" not in text and not present(code, text) and "testo" in text, pad


@pytest.mark.parametrize("text", ["€ 100 – “x” l’atto … • № ™", "Łukasz Żak, Ștefan Țăran, Győző", "Иван Петров",
                                  "Γιώργος", "你好世界", "☐ ☑ ─"])
def test_text_characters_outside_latin1(text):
    # They used to come out as "?".
    with pymupdf.open(stream=text_to_pdf(text), filetype="pdf") as doc:
        assert doc[0].get_text().strip() == text


@pytest.mark.parametrize("char", ["你", "😀", "Ж", "W"])
def test_text_stays_inside_the_page(char):
    with pymupdf.open(stream=text_to_pdf(char * 900), filetype="pdf") as doc:
        for page in doc:
            for word in page.get_text("words", clip=pymupdf.INFINITE_RECT()):
                assert pymupdf.Rect(word[:4]) in page.rect


@pytest.mark.parametrize("hidden", ["\u200b", "\u00ad", "\ufeff", "\u2060", "\x00"])
def test_invisible_characters_do_not_hide_a_value(hidden):
    code = synthetic.tax_code("RSSMRA60B01Z999")
    out, _ = service.redact_file(f"codice fiscale {code[:6]}{hidden}{code[6:]}.".encode(), "nota.txt")
    text = output_text(out, ocr=False)
    assert code.lower() not in text and code[6:].lower() not in text


@pytest.mark.parametrize("name", ["Łukasz Wójcik", "Mario D’Angelo", "Mario\u00a0Rossi", "Nicolo\u0300 Rossi"])
def test_text_unicode_names_are_redacted(name):
    out, _ = service.redact_file(f"Vista l’istanza del sig. {name}, residente a Treviso.".encode(), "nota.txt")
    text = output_text(out, ocr=False)
    assert "persona 1" in text
    for part in ("ukasz", "wójcik", "wojcik", "angelo", "mario", "rossi", "nicol"):
        assert part not in text


ACCENTED = "Cognome;Città\r\nNicolò D’Angelò;Forlì – perché € 100\r\n"


@pytest.mark.parametrize("encoding", ["utf-8", "utf-8-sig", "cp1252", "utf-16", "utf-16-le", "utf-16-be", "utf-32"])
def test_text_encodings(encoding):
    assert decode_text(ACCENTED.encode(encoding)) == ACCENTED


@pytest.mark.parametrize("text", ["", "a", "plain", "Forlì", "è"])
def test_short_texts(text):
    assert decode_text(text.encode()) == text
    assert decode_text(text.encode("cp1252")) == text


def test_damaged_utf8_is_still_utf8():
    assert decode_text(ACCENTED.encode() + b"\xc3") == ACCENTED + "\ufffd"


@pytest.mark.parametrize("encoding", ["utf-8", "cp1252", "utf-16", "utf-16-le"])
def test_accented_names_are_redacted_in_every_encoding(encoding):
    data = "Vista l'istanza del sig. Nicolò Cantù, residente a Forlì.".encode(encoding)
    out, _ = service.redact_file(data, "elenco.csv")
    text = output_text(out, ocr=False)
    assert "persona 1" in text and "nicol" not in text and "cant" not in text


@pytest.mark.skipif(not HAS_TESSERACT, reason="tesseract not installed")
def test_image_file():
    doc = synthetic.generate(1, kind="contribution")
    png = pymupdf.open(stream=doc.pdf, filetype="pdf")[0].get_pixmap(dpi=200).tobytes("png")
    out, rep = service.redact_file(png, "scan.png")
    assert rep["ocr_pages"] == [1]
    text = output_text(out, ocr=True)
    first_page = pymupdf.open(stream=doc.pdf, filetype="pdf")[0].get_text()
    leaks = [v for v in doc.private_values if present(v, text) and present(v, first_page.replace("\n", " "))]
    assert not leaks


@pytest.mark.skipif(not HAS_SOFFICE, reason="LibreOffice not installed")
def test_office_file(tmp_path):
    # The .docx is built by LibreOffice itself from a text file: no binary fixture in the repo.
    src = tmp_path / "lettera.txt"
    src.write_text("Vista l'istanza del sig. Mario Rossi, codice fiscale "
                   + synthetic.tax_code("RSSMRA60B01Z999") + ".")
    subprocess.run(["soffice", f"-env:UserInstallation=file://{tmp_path}/p", "--headless", "--convert-to", "docx",
                    "--outdir", str(tmp_path), str(src)], check=True, capture_output=True, timeout=180)
    out, rep = service.redact_file((tmp_path / "lettera.docx").read_bytes(), "lettera.docx")
    text = output_text(out, ocr=False)
    assert "rossi" not in text and "persona 1" in text and rep["converted_from"] == ".docx"


def test_unsupported():
    with pytest.raises(UnsupportedFormat):
        to_pdf(b"x", "archive.rar")
