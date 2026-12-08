"""How each file is read: locally when its columns are recognized, as text when it has a text
layer, with vision only for scans and photos. Passwords open protected PDFs, in memory."""

import json

import pytest

from services.errors import FileNotSupported, PdfPasswordNeeded, PdfPasswordWrong
from services.statement_files import StatementFile, extract
from services.tabular import Context
from tests.files import encrypted, png, scanned_pdf, text_pdf, xlsx
from datetime import date

CTX = Context(date(2026, 12, 8), "ARS", ("ARS", "USD", "EUR", "BRL"))
STATEMENT = [
    "VISA GALICIA - RESUMEN DE CUENTA",
    "05-Dic-25  FARMACITY 215        12.400,00",
    "06-Dic-25  DLO*RAPPI            8.990,00",
]


def _file(name: str, data: bytes, media: str = "", password: str = "") -> StatementFile:
    return StatementFile(name, media, data, password)


def test_a_csv_with_known_columns_is_read_here_without_any_ai():
    csv = "Fecha;Detalle;Importe\n01/12/2026;COTO CICSA SUC 112;12.500,50\n02/12/2026;DLO*UBER RIDES;4.870,00\n"
    found = extract(_file("movimientos.csv", csv.encode("cp1252")), CTX)
    assert found.how == "table" and found.table is not None
    assert [(r.descriptor, r.amount_minor) for r in found.table.rows] == [
        ("COTO CICSA SUC 112", 1_250_050),
        ("DLO*UBER RIDES", 487_000),
    ]


def test_json_records_and_excel_sheets_are_read_here_too():
    records = {
        "movements": [
            {"date": "2026-12-01", "description": "STEAM", "amount": 12.5, "currency": "USD"}
        ]
    }
    found = extract(_file("export.json", json.dumps(records).encode()), CTX)
    assert found.how == "table" and [(r.currency, r.amount_minor) for r in found.table.rows] == [
        ("USD", 1250)
    ]
    sheet = xlsx([["Fecha", "Concepto", "Monto"], [date(2026, 12, 3), "FREDDO SA 0077", 9800]])
    found = extract(_file("resumen.xlsx", sheet), CTX)
    assert found.how == "table" and [(r.occurred_on, r.amount_minor) for r in found.table.rows] == [
        (date(2026, 12, 3), 980_000)
    ]


def test_unknown_columns_go_to_the_model_as_text():
    found = extract(_file("raro.csv", b"a,b,c\n1,2,3\n"), CTX)
    assert found.how == "text" and "1 | 2 | 3" in found.text


def test_a_pdf_with_a_text_layer_sends_its_text_not_its_pages():
    found = extract(_file("resumen.pdf", text_pdf(STATEMENT), "application/pdf"), CTX)
    assert found.how == "text" and found.document is None
    assert "FARMACITY 215" in found.text and "--- page 1 ---" in found.text


def test_a_scan_or_a_photo_goes_to_vision():
    assert extract(_file("scan.pdf", scanned_pdf()), CTX).how == "vision"
    photo = extract(_file("ticket.png", png(), "image/png"), CTX)
    assert (
        photo.how == "vision"
        and photo.document is not None
        and photo.document.media_type == "image/png"
    )


def test_a_protected_pdf_needs_its_password_and_opens_with_it():
    locked = encrypted(text_pdf(STATEMENT), "30111222")
    with pytest.raises(PdfPasswordNeeded):
        extract(_file("resumen.pdf", locked), CTX)
    with pytest.raises(PdfPasswordWrong):
        extract(_file("resumen.pdf", locked, password="nope"), CTX)
    assert "FARMACITY" in extract(_file("resumen.pdf", locked, password="30111222"), CTX).text


def test_a_protected_scan_goes_to_vision_without_its_password():
    found = extract(_file("scan.pdf", encrypted(scanned_pdf(), "1"), password="1"), CTX)
    assert found.how == "vision" and found.document is not None
    assert b"/Encrypt" not in found.document.data


def test_other_files_are_refused():
    with pytest.raises(FileNotSupported):
        extract(_file("song.mp3", b"ID3...", "audio/mpeg"), CTX)
