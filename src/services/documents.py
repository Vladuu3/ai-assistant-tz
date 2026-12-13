from __future__ import annotations

import hashlib
import logging
from dataclasses import asdict
from pathlib import Path
from typing import Any

from fastapi import UploadFile
from sqlalchemy.orm import Session

from ..config import get_settings
from ..models import Document
from ..parsers import (
    SUPPORTED_EXTENSIONS,
    ParserError,
    UnsupportedFormatError,
    extract_text_universal,
)

logger = logging.getLogger(__name__)
settings = get_settings()


class DocumentError(ValueError):
    """User-facing document validation/parsing error."""


def ensure_storage() -> Path:
    settings.storage_dir.mkdir(parents=True, exist_ok=True)
    return settings.storage_dir


def safe_filename(filename: str | None) -> str:
    name = Path(filename or "document").name.strip()
    name = "".join(char for char in name if char not in "\x00\r\n\t")
    return (name or "document")[:200]


def _extension(filename: str) -> str:
    return Path(filename).suffix.lower()


def _validate_extension(filename: str) -> str:
    ext = _extension(filename)
    if ext not in SUPPORTED_EXTENSIONS:
        raise DocumentError(
            f"Формат {ext or 'без расширения'} не поддерживается. "
            f"Допустимо: {', '.join(sorted(SUPPORTED_EXTENSIONS))}."
        )
    return ext


def store_bytes(
    db: Session,
    project_id: int,
    filename: str,
    content_type: str,
    data: bytes,
) -> Document:
    if not data:
        raise DocumentError("Файл пуст.")

    max_bytes = settings.max_upload_mb * 1024 * 1024
    if len(data) > max_bytes:
        raise DocumentError(f"Файл больше {settings.max_upload_mb} МБ.")

    clean_name = safe_filename(filename)
    ext = _validate_extension(clean_name)
    digest = hashlib.sha256(data).hexdigest()

    existing = (
        db.query(Document)
        .filter(Document.project_id == project_id, Document.sha256 == digest)
        .first()
    )
    if existing is not None:
        logger.info(
            "document_duplicate project_id=%d filename=%s document_id=%d",
            project_id,
            clean_name,
            existing.id,
        )
        return existing

    target_dir = ensure_storage() / "projects" / str(project_id)
    target_dir.mkdir(parents=True, exist_ok=True)
    target_path = target_dir / f"{digest}{ext}"
    target_path.write_bytes(data)

    try:
        parsed = extract_text_universal(target_path, ext)
    except (ParserError, UnsupportedFormatError) as exc:
        target_path.unlink(missing_ok=True)
        raise DocumentError(str(exc)) from exc

    document = Document(
        project_id=project_id,
        filename=clean_name,
        content_type=content_type or "",
        size=len(data),
        sha256=digest,
        storage_path=str(target_path),
        text=parsed.text,
        meta={
            "pages": parsed.pages,
            "warnings": parsed.warnings,
            "metadata": parsed.metadata,
            "blocks": [asdict(block) for block in parsed.blocks],
        },
    )
    db.add(document)
    db.commit()
    db.refresh(document)
    logger.info(
        "document_stored project_id=%d filename=%s chars=%d pages=%d",
        project_id,
        clean_name,
        len(parsed.text),
        parsed.pages,
    )
    return document


def store_upload(db: Session, project_id: int, upload: UploadFile) -> Document:
    filename = safe_filename(upload.filename)
    max_bytes = settings.max_upload_mb * 1024 * 1024
    data = upload.file.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise DocumentError(f"Файл больше {settings.max_upload_mb} МБ.")
    return store_bytes(
        db,
        project_id=project_id,
        filename=filename,
        content_type=upload.content_type or "",
        data=data,
    )


def store_text(
    db: Session,
    project_id: int,
    filename: str,
    text: str,
    *,
    content_type: str = "text/plain",
) -> Document:
    return store_bytes(
        db,
        project_id=project_id,
        filename=filename,
        content_type=content_type,
        data=text.encode("utf-8"),
    )


def build_context(documents: list[Document], max_chars: int | None = None) -> str:
    """Build an LLM-friendly context with source markers."""

    limit = max_chars or settings.llm_context_chars
    parts: list[str] = []
    used = 0

    for document in documents:
        header = f"=== ДОКУМЕНТ: {document.filename} ==="
        body = ""
        blocks = document.meta.get("blocks") if document.meta else None
        if isinstance(blocks, list) and blocks:
            block_parts: list[str] = []
            for block in blocks:
                if not isinstance(block, dict):
                    continue
                text = str(block.get("text", "")).strip()
                if not text:
                    continue
                page = block.get("page")
                index = block.get("index", 0)
                prefix = f"[стр. {page}] " if page else f"[блок {index}] "
                block_parts.append(prefix + text)
            body = "\n".join(block_parts)
        if not body:
            body = document.text

        warnings = document.meta.get("warnings") if document.meta else None
        warning_line = ""
        if isinstance(warnings, list) and warnings:
            warning_line = "\n[ПРЕДУПРЕЖДЕНИЯ: " + "; ".join(map(str, warnings)) + "]"

        chunk = f"{header}{warning_line}\n{body}\n"
        if used + len(chunk) > limit:
            remaining = max(0, limit - used)
            if remaining > 200:
                parts.append(chunk[:remaining])
                parts.append("\n[... контекст документов усечён ...]")
            break
        parts.append(chunk)
        used += len(chunk)

    return "\n".join(parts).strip()


def document_to_dict(document: Document) -> dict[str, Any]:
    return {
        "id": document.id,
        "project_id": document.project_id,
        "filename": document.filename,
        "content_type": document.content_type,
        "size": document.size,
        "char_count": document.char_count,
        "pages": document.pages,
        "warnings": document.warnings,
        "created_at": document.created_at,
    }
