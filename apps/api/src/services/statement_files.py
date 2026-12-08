"""Decide how each uploaded file is read, cheapest and most private first:

1. **Locally, no AI at all**: CSV, TSV, JSON and Excel exports whose columns tabular.py
   recognizes. Nothing leaves the server.
2. **As text**: PDFs with a text layer (most bank statements) have their text pulled out here,
   keeping the layout, and only that text goes to the model. Far fewer tokens than pages as
   images, and digits aren't misread. Exports whose columns aren't recognized go as text too.
3. **With vision**: scanned PDFs and photos, where there's no text to pull.

Everything happens in memory; nothing here touches the disk or the database.
"""

import csv
import io
import json
from dataclasses import dataclass
from typing import Any

from openpyxl import load_workbook
from pypdf import PdfReader, PdfWriter
from pypdf.errors import PdfReadError

from services.ai_types import Document
from services.errors import FileNotSupported, FileUnreadable, PdfPasswordNeeded, PdfPasswordWrong
from services.tabular import Context, ParsedTable, read_grid, records_to_grid

IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp", "image/gif"}
_EXTENSIONS = {
    "pdf": "pdf",
    "csv": "delimited",
    "tsv": "delimited",
    "txt": "text",
    "ofx": "text",
    "qif": "text",
    "json": "json",
    "xlsx": "excel",
    "jpg": "image",
    "jpeg": "image",
    "png": "image",
    "webp": "image",
    "gif": "image",
}
_MEDIA = {
    "application/pdf": "pdf",
    "text/csv": "delimited",
    "text/tab-separated-values": "delimited",
    "text/plain": "text",
    "application/json": "json",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": "excel",
}
# A PDF with less real text than this per page is a scan: read it with vision.
_MIN_TEXT_PER_PAGE = 40


@dataclass(frozen=True, slots=True)
class StatementFile:
    """An upload, as it arrived. Held in memory only."""

    file_name: str
    media_type: str
    data: bytes
    password: str = ""


@dataclass(frozen=True, slots=True)
class Extracted:
    """How the file will be read. `how`: table (read here, no AI), text or vision."""

    how: str
    table: ParsedTable | None = None
    text: str = ""
    document: Document | None = None


def kind_of(upload: StatementFile) -> str:
    """pdf, delimited, text, json, excel or image, from the name, the type or the first bytes."""
    extension = upload.file_name.rsplit(".", 1)[-1].lower() if "." in upload.file_name else ""
    media = upload.media_type.split(";")[0].strip().lower()
    kind = (
        _EXTENSIONS.get(extension) or _MEDIA.get(media) or ("image" if media in IMAGE_TYPES else "")
    )
    if not kind:
        if upload.data.startswith(b"%PDF"):
            return "pdf"
        if upload.data.startswith(b"PK"):
            return "excel"
        raise FileNotSupported(media or extension or "unknown")
    return kind


def _decode(data: bytes) -> str:
    for encoding in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise FileUnreadable("text encoding")


def _delimited_grid(text: str) -> list[list[Any]]:
    sample = text[:4096]
    try:
        dialect: Any = csv.Sniffer().sniff(sample, delimiters=",;\t|")
    except csv.Error:
        dialect = csv.excel
    return list(csv.reader(io.StringIO(text), dialect))


def _json_grid(text: str) -> list[list[Any]]:
    data = json.loads(text)
    if isinstance(data, dict):
        data = next((v for v in data.values() if isinstance(v, list)), [])
    records = [item for item in data if isinstance(item, dict)] if isinstance(data, list) else []
    return records_to_grid(records)


def _excel_grid(data: bytes) -> list[list[Any]]:
    book = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    try:
        return [list(row) for sheet in book.worksheets for row in sheet.iter_rows(values_only=True)]
    finally:
        book.close()


def _grid_as_text(grid: list[list[Any]]) -> str:
    return "\n".join(" | ".join("" if c is None else str(c) for c in row) for row in grid)


def _open_pdf(upload: StatementFile) -> PdfReader:
    try:
        reader = PdfReader(io.BytesIO(upload.data))
    except (PdfReadError, ValueError, OSError) as error:
        raise FileUnreadable("pdf") from error
    if reader.is_encrypted:
        if not upload.password:
            raise PdfPasswordNeeded()
        if not reader.decrypt(upload.password):
            raise PdfPasswordWrong()
    return reader


def _pdf(upload: StatementFile) -> Extracted:
    reader = _open_pdf(upload)
    try:
        pages = [page.extract_text(extraction_mode="layout") or "" for page in reader.pages]
    except (PdfReadError, ValueError, KeyError) as error:
        raise FileUnreadable("pdf text") from error
    letters = sum(ch.isalnum() for page in pages for ch in page)
    if pages and letters >= _MIN_TEXT_PER_PAGE * len(pages):
        text = "\n\n".join(f"--- page {n} ---\n{page.rstrip()}" for n, page in enumerate(pages, 1))
        return Extracted("text", text=text)
    return Extracted("vision", document=Document(_unlocked(reader, upload), "application/pdf"))


def _unlocked(reader: PdfReader, upload: StatementFile) -> bytes:
    """The PDF's bytes, without its password when it had one (the model can't open it)."""
    if not upload.password:
        return upload.data
    writer = PdfWriter(clone_from=reader)
    out = io.BytesIO()
    writer.write(out)
    return out.getvalue()


def extract(upload: StatementFile, ctx: Context) -> Extracted:
    """Read what can be read here; say what the model has to read. CPU-bound: run in a thread."""
    kind = kind_of(upload)
    if kind == "pdf":
        return _pdf(upload)
    if kind == "image":
        media = upload.media_type if upload.media_type in IMAGE_TYPES else "image/jpeg"
        return Extracted("vision", document=Document(upload.data, media))
    try:
        if kind == "excel":
            grid = _excel_grid(upload.data)
        else:
            text = _decode(upload.data)
            if kind == "text":
                return Extracted("text", text=text)
            grid = _json_grid(text) if kind == "json" else _delimited_grid(text)
    except (ValueError, KeyError, OSError) as error:
        raise FileUnreadable(kind) from error
    table = read_grid(grid, ctx)
    if table.found and table.rows:
        return Extracted("table", table=table)
    return Extracted("text", text=_grid_as_text(grid))
