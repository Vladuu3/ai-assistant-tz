from __future__ import annotations

import re
from pathlib import Path

from .base import ParsedDocument, ParserError, UnsupportedFormatError
from .docx_parser import extract_text_from_docx
from .pdf_parser import extract_text_from_pdf
from .txt_parser import extract_text_from_txt

SUPPORTED_EXTENSIONS = {".docx", ".pdf", ".txt", ".md"}


def _normalize(text: str) -> str:
    text = text.replace("\x00", "").replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def extract_text_universal(file_path: str | Path, extension: str | None = None) -> ParsedDocument:
    path = Path(file_path)
    ext = (extension or path.suffix).lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise UnsupportedFormatError(
            f"Неподдерживаемый формат: {ext or 'без расширения'}. "
            f"Допустимо: {', '.join(sorted(SUPPORTED_EXTENSIONS))}."
        )

    head = path.read_bytes()[:8]
    if ext == ".pdf" and not head.startswith(b"%PDF"):
        raise ParserError("Файл не похож на PDF (неверная сигнатура).")
    if ext == ".docx" and not head.startswith(b"PK"):
        raise ParserError("Файл не похож на DOCX (неверная сигнатура).")

    if ext == ".docx":
        parsed = extract_text_from_docx(path)
    elif ext == ".pdf":
        parsed = extract_text_from_pdf(path)
    else:
        parsed = extract_text_from_txt(path)

    parsed.text = _normalize(parsed.text)
    for block in parsed.blocks:
        block.text = _normalize(block.text)
    parsed.blocks = [block for block in parsed.blocks if block.text]

    if not parsed.text and not parsed.warnings:
        parsed.warnings.append("Документ не содержит извлекаемого текста.")

    return parsed
