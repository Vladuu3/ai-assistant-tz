from docx import Document

from src.tzapp.parsing import extract_document


def test_reads_utf8_and_cp1251(tmp_path):
    utf8 = tmp_path / "utf8.txt"
    utf8.write_text("Температура 80 °C", encoding="utf-8")
    cp1251 = tmp_path / "legacy.txt"
    cp1251.write_bytes("Давление 2 бар".encode("cp1251"))
    assert "80 °C" in extract_document(utf8).text
    assert "2 бар" in extract_document(cp1251).text


def test_reads_docx_paragraph_and_table(tmp_path):
    path = tmp_path / "card.docx"
    document = Document()
    document.add_paragraph("Выдержка 15 мин")
    table = document.add_table(rows=1, cols=2)
    table.rows[0].cells[0].text = "Давление"
    table.rows[0].cells[1].text = "2 бар"
    document.save(path)
    text = extract_document(path).text
    assert "15 мин" in text
    assert "2 бар" in text


def test_reads_pdf_text_layer(tmp_path):
    import fitz

    path = tmp_path / "card.pdf"
    document = fitz.open()
    page = document.new_page()
    page.insert_text((72, 72), "Температура мойки 70 °C, цикл 12 мин, давление 2 бар на линии.")
    document.save(path)
    document.close()
    parsed = extract_document(path)
    assert "70 °C" in parsed.text
    assert parsed.ocr_pages == 0


def test_scan_without_tesseract_warns(tmp_path, monkeypatch):
    import fitz

    monkeypatch.setattr("src.tzapp.parsing.tesseract_path", lambda: None)
    path = tmp_path / "scan.pdf"
    document = fitz.open()
    page = document.new_page()
    page.draw_rect(fitz.Rect(100, 100, 220, 180))
    document.save(path)
    document.close()
    parsed = extract_document(path)
    assert parsed.warnings
    assert parsed.ocr_pages == 0
