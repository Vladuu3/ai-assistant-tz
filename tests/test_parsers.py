from __future__ import annotations

from pathlib import Path

import pytest
from docx import Document as new_document
from src.parsers import (
    ParserError,
    UnsupportedFormatError,
    extract_text_universal,
)


def test_txt_cp1251_is_decoded(tmp_path: Path) -> None:
    path = tmp_path / "tehkarta.txt"
    path.write_bytes("Процесс: пайка платы.\nТемпература 240 °C.".encode("cp1251"))

    parsed = extract_text_universal(path)

    assert "пайка платы" in parsed.text
    assert parsed.metadata["encoding"].lower().replace("-", "") in {"cp1251", "windows1251"}


def test_txt_utf8_has_no_encoding_warning(tmp_path: Path) -> None:
    path = tmp_path / "utf8.txt"
    path.write_text("Процесс: сборка.", encoding="utf-8")

    parsed = extract_text_universal(path)

    assert parsed.warnings == []


def test_docx_paragraphs_and_tables(tmp_path: Path) -> None:
    path = tmp_path / "document.docx"
    doc = new_document()
    doc.add_paragraph("Описание процесса")
    table = doc.add_table(rows=2, cols=2)
    table.cell(0, 0).text = "Параметр"
    table.cell(0, 1).text = "Значение"
    table.cell(1, 0).text = "Температура"
    table.cell(1, 1).text = "240 °C"
    doc.save(str(path))

    parsed = extract_text_universal(path)

    assert "Описание процесса" in parsed.text
    assert "Температура | 240 °C" in parsed.text
    assert parsed.metadata["tables"] == 1


def test_pdf_without_text_warns_about_scan(tmp_path: Path) -> None:
    from pypdf import PdfWriter

    path = tmp_path / "scan.pdf"
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    with path.open("wb") as handle:
        writer.write(handle)

    parsed = extract_text_universal(path)

    assert parsed.pages == 1
    assert parsed.text == ""
    assert any("скан" in warning.lower() for warning in parsed.warnings)


def test_unsupported_extension_is_rejected(tmp_path: Path) -> None:
    path = tmp_path / "document.xlsx"
    path.write_bytes(b"not used")

    with pytest.raises(UnsupportedFormatError):
        extract_text_universal(path)


def test_fake_pdf_signature_is_rejected(tmp_path: Path) -> None:
    path = tmp_path / "fake.pdf"
    path.write_bytes(b"this is not a pdf")

    with pytest.raises(ParserError):
        extract_text_universal(path)
