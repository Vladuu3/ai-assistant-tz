from __future__ import annotations

from pathlib import Path

from pypdf import PdfReader
from pypdf.errors import PdfReadError

from .base import ParsedDocument, ParserError, TextBlock


def extract_text_from_pdf(pdf_path: str | Path) -> ParsedDocument:
    """Extract text page by page from a PDF.

    Text PDFs are supported. Scanned PDFs produce a warning because OCR is
    intentionally outside the MVP scope.
    """

    try:
        reader = PdfReader(str(pdf_path))
    except (PdfReadError, OSError, ValueError) as exc:
        raise ParserError(f"Не удалось открыть PDF: {exc}") from exc

    if reader.is_encrypted:
        try:
            reader.decrypt("")
        except Exception as exc:  # pragma: no cover - depends on PDF
            raise ParserError("PDF защищён паролем и не может быть прочитан.") from exc

    blocks: list[TextBlock] = []
    for page_number, page in enumerate(reader.pages, start=1):
        try:
            text = page.extract_text() or ""
        except Exception:  # pragma: no cover - malformed page
            text = ""
        text = text.strip()
        if text:
            blocks.append(
                TextBlock(index=page_number - 1, kind="page", text=text, page=page_number)
            )

    full_text = "\n\n".join(block.text for block in blocks).strip()
    warnings: list[str] = []
    if not full_text:
        warnings.append(
            "PDF не содержит извлекаемого текста. Вероятно, это скан; OCR в MVP не поддерживается."
        )

    metadata: dict[str, str] = {}
    try:
        if reader.metadata:
            if reader.metadata.title:
                metadata["title"] = str(reader.metadata.title)
            if reader.metadata.author:
                metadata["author"] = str(reader.metadata.author)
    except Exception:  # pragma: no cover - malformed metadata
        pass

    return ParsedDocument(
        text=full_text,
        blocks=blocks,
        pages=len(reader.pages),
        warnings=warnings,
        metadata=metadata,
    )
