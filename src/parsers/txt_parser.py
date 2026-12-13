from __future__ import annotations

import re
from pathlib import Path

from charset_normalizer import from_bytes

from .base import ParsedDocument, ParserError, TextBlock


def _decode(data: bytes) -> tuple[str, str]:
    best = from_bytes(data).best()
    if best is not None:
        return str(best), best.encoding or "unknown"

    for encoding in ("utf-8", "cp1251", "latin-1"):
        try:
            return data.decode(encoding), encoding
        except UnicodeDecodeError:
            continue
    raise ParserError("Не удалось определить кодировку текстового файла.")


def extract_text_from_txt(txt_path: str | Path) -> ParsedDocument:
    try:
        data = Path(txt_path).read_bytes()
    except OSError as exc:
        raise ParserError(f"Не удалось прочитать TXT: {exc}") from exc

    text, encoding = _decode(data)
    text = text.replace("\x00", "").strip()
    if not text:
        return ParsedDocument(
            text="",
            pages=0,
            warnings=["Текстовый файл пуст."],
            metadata={"encoding": encoding},
        )

    paragraphs = [part.strip() for part in re.split(r"\n\s*\n", text) if part.strip()]
    if not paragraphs:
        paragraphs = [line.strip() for line in text.splitlines() if line.strip()]

    blocks = [
        TextBlock(index=index, kind="paragraph", text=paragraph)
        for index, paragraph in enumerate(paragraphs)
    ]
    warnings: list[str] = []
    normalized = encoding.lower().replace("-", "").replace("_", "")
    if normalized not in {"utf8", "ascii"}:
        warnings.append(f"Файл прочитан в кодировке {encoding}.")

    return ParsedDocument(
        text="\n\n".join(paragraphs),
        blocks=blocks,
        pages=0,
        warnings=warnings,
        metadata={"encoding": encoding},
    )
