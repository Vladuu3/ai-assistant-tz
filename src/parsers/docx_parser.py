from __future__ import annotations

from pathlib import Path

from docx import Document as DocxDocument
from docx.table import Table
from docx.text.paragraph import Paragraph

from .base import ParsedDocument, ParserError, TextBlock


def extract_text_from_docx(docx_path: str | Path) -> ParsedDocument:
    """Extract paragraphs, tables, headers and footers from a DOCX file."""

    try:
        doc = DocxDocument(str(docx_path))
    except Exception as exc:  # pragma: no cover - depends on corrupt input
        raise ParserError(f"Не удалось открыть DOCX: {exc}") from exc

    blocks: list[TextBlock] = []
    index = 0

    for element in doc.element.body:
        if element.tag.endswith("}p"):
            paragraph = Paragraph(element, doc)
            text = paragraph.text.strip()
            if text:
                blocks.append(TextBlock(index=index, kind="paragraph", text=text))
                index += 1
        elif element.tag.endswith("}tbl"):
            table = Table(element, doc)
            rows: list[str] = []
            for row in table.rows:
                cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
                if cells:
                    rows.append(" | ".join(cells))
            if rows:
                blocks.append(TextBlock(index=index, kind="table", text="\n".join(rows)))
                index += 1

    for section in doc.sections:
        for container_name, container in (
            ("header", section.header),
            ("footer", section.footer),
        ):
            for paragraph in container.paragraphs:
                text = paragraph.text.strip()
                if text:
                    blocks.append(
                        TextBlock(index=index, kind=container_name, text=text)
                    )
                    index += 1

    text = "\n".join(block.text for block in blocks).strip()
    warnings: list[str] = []
    if not text:
        warnings.append("DOCX не содержит извлекаемого текста.")
    if any(block.kind == "table" for block in blocks):
        warnings.append("Таблицы извлечены построчно через разделитель ' | '.")

    return ParsedDocument(
        text=text,
        blocks=blocks,
        pages=0,
        warnings=warnings,
        metadata={
            "paragraphs": sum(1 for b in blocks if b.kind == "paragraph"),
            "tables": sum(1 for b in blocks if b.kind == "table"),
        },
    )
