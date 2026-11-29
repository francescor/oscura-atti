"""Form layouts seen in real acts, rebuilt with invented data: values in columns or in records
of a business register extract, one per line."""

import pymupdf

from oscura_atti import engine, synthetic
from oscura_atti.bench import present


def lines_pdf(lines: list[str]) -> bytes:
    """Every entry on its own line, like the text layer of a form or a register extract."""
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    y = 50
    for line in lines:
        if y > 800:
            page = doc.new_page(width=595, height=842)
            y = 50
        page.insert_text((60, y), line, fontsize=9, fontname="helv")
        y += 13
    return doc.tobytes()


def copy_text(pdf: bytes) -> str:
    out, report = engine.redact(pdf)
    with pymupdf.open(stream=out, filetype="pdf") as doc:
        text = " ".join(p.get_text() for p in doc)
    return " ".join(text.lower().split()), report


SPOUSES = [
    "COMUNE DI BORGO ESEMPIO",
    "UFFICIO DELLO STATO CIVILE",
    "PUBBLICAZIONE DI MATRIMONIO",
    "L'Ufficiale dello Stato Civile del Comune di Borgo Esempio (Tv) rende noto che",
    "intendono contrarre matrimonio:",
    "SPOSO",
    "SPOSA",
    "BORTOLAN FILIPPO",
    "ZANETTI MARTA GIULIA",
    "nato in",
    "nata in",
    "Villa Prova (Tv)",
    "Castel d'Esempio (Vr)",
    "Il 03-04-1990",
    "Il 05-06-1992",
    "atto nascita",
    "atto nascita",
    "N. 123 P. 1 S. A",
    "anno 1990",
    "N. 4 P. 1 S. A",
    "anno 1992",
    "del Comune di Villa Prova (Tv)",
    "del Comune di Castel d'Esempio (Vr)",
    "residente in",
    "residente in",
    "Prato Inventato",
    "(Prov.di TV)",
    "Colle Fittizio",
    "(Prov.di TV)",
    "cittadinanza ITALIANA",
    "cittadinanza ITALIANA",
    "Data 01-10-2026",
]


def test_marriage_banns_in_two_columns():
    text, report = copy_text(lines_pdf(SPOUSES))
    for value in ("Bortolan", "Zanetti", "Villa Prova", "Castel d'Esempio", "03-04-1990", "05-06-1992",
                  "Prato Inventato", "Colle Fittizio"):
        assert not present(value, text), value
    # the issuing municipality and the date of the notice stay
    assert "comune di borgo esempio" in text and "01-10-2026" in text


def test_spouse_born_in_the_issuing_municipality_is_not_a_leak():
    # The birthplace is redacted where it is a birthplace; the municipality's own name stays in the
    # header, and that is not a leak of the birth data.
    lines = [line.replace("Villa Prova", "Borgo Esempio") for line in SPOUSES]
    text, report = copy_text(lines_pdf(lines))
    assert "comune di borgo esempio" in text and "03-04-1990" not in text
    assert report["leaks"] == []


def register_extract() -> tuple[list[str], dict[str, str]]:
    cf1 = synthetic.tax_code("BRTFPP70C03Z999")
    cf2 = synthetic.tax_code("ZNTMRT75H45Z999")
    cf3 = synthetic.tax_code("DLLLCU80A01Z999")
    lines = [
        "VISURA ORDINARIA SOCIETA' DI CAPITALE",
        "OFFICINE ESEMPIO S.R.L.",
        "Registro Imprese - Camera di Commercio di Prova",
        "Indirizzo Sede legale BORGO ESEMPIO (TV) VIA DEI MESTIERI 7 CAP 31099",
        "Amministratori",
        "Amministratore Unico",
        "BORTOLAN FILIPPO",
        "Rappresentante dell'impresa",
        "Nato a VILLA PROVA (TV)  il 03/03/1970",
        f"Codice fiscale:  {cf1}",
        "domicilio",
        "COLLE FITTIZIO (TV)",
        "VIA DELLE PROVE 12 CAP 31098",
        "carica",
        "amministratore unico",
        "Data atto di nomina: 01/02/2020",
        "Sindaci, membri organi di controllo",
        "Sindaco",
        "ZANETTI MARTA",
        "Organi di controllo",
        "collegio sindacale",
        "Sindaco",
        "ZANETTI MARTA",
        "Nato a CASTEL D'ESEMPIO (TV)  il 05/06/1975",
        f"Codice fiscale:  {cf2}",
        "domicilio",
        "PRATO INVENTATO (TV)",
        "VIALE DELLA FANTASIA 100 CAP 31097",
        "carica",
        "sindaco",
        "Data atto di nomina: 01/02/2020",
        "Consigliere Delegato",
        "DALLA COSTA LUCA",
        "Nato a VILLA PROVA (TV)  il 01/01/1980",
        f"Codice fiscale:  {cf3}",
        "domicilio",
        "BORGO ESEMPIO (TV)",
        "VIA DEI MESTIERI 7 CAP 31099",
        "carica",
        "consigliere delegato",
    ]
    return lines, {"cf1": cf1, "cf2": cf2, "cf3": cf3}


def test_people_in_a_business_register_extract():
    lines, cf = register_extract()
    text, report = copy_text(lines_pdf(lines))
    # "Sindaco" and "Consigliere" are offices of the company here, not public roles
    for value in ("Bortolan", "Zanetti", "Dalla Costa", cf["cf1"], cf["cf2"], cf["cf3"], "03/03/1970",
                  "05/06/1975", "via delle prove 12", "viale della fantasia 100"):
        assert not present(value, text), value
    # the company stays; its registered office is also a director's domicile: redacted everywhere,
    # so no copy of the value is left behind
    assert "officine esempio" in text and not present("via dei mestieri 7", text)
    assert report["leaks"] == []


def test_mayor_of_the_municipality_is_still_a_public_role():
    pdf = lines_pdf(["COMUNE DI BORGO ESEMPIO", "DECRETO N. 5 DEL 01/10/2026",
                     "Il Sindaco Mario Bianchi nomina il consiglio di amministrazione della",
                     "società partecipata Servizi Esempio S.r.l.", "Il Sindaco", "Mario Bianchi"])
    text, _ = copy_text(pdf)
    assert "mario bianchi" in text


def test_domicile_of_a_public_officer_is_private():
    # The name stays (public role), the home address in the same record does not.
    pdf = lines_pdf(["Il Sindaco Mario Bianchi, nato a Villa Prova il 01/01/1960,",
                     f"codice fiscale {synthetic.tax_code('BNCMRA60A01Z999')}, domicilio",
                     "Colle Fittizio (TV) via delle Prove 12"])
    text, _ = copy_text(pdf)
    assert "mario bianchi" in text and not present("via delle prove 12", text)


def test_company_seat_that_is_also_a_directors_domicile():
    # The seat is printed far from any person (kept as an office address) and again as the domicile in
    # a director's record (redacted). Same value: redacted everywhere, no copy left behind.
    cf = synthetic.tax_code("BRTFPP70C03Z999")
    lines = ["VISURA ORDINARIA SOCIETA' DI CAPITALE", "OFFICINE ESEMPIO S.R.L.",
             "Indirizzo Sede legale BORGO ESEMPIO (TV) VIA DEI MESTIERI 7 CAP 31099"] + \
            ["Attività prevalente: lavorazioni meccaniche di precisione per conto terzi."] * 12 + \
            ["Amministratori", "Amministratore Unico", "BORTOLAN FILIPPO", "Rappresentante dell'impresa",
             "Nato a VILLA PROVA (TV)  il 03/03/1970", f"Codice fiscale:  {cf}", "domicilio",
             "BORGO ESEMPIO (TV)", "VIA DEI MESTIERI 7 CAP 31099", "carica", "amministratore unico"]
    text, report = copy_text(lines_pdf(lines))
    assert not present("via dei mestieri 7", text) and report["leaks"] == []
    assert "officine esempio" in text
