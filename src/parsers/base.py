from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


class ParserError(Exception):
    """Raised when a document cannot be parsed."""


class UnsupportedFormatError(ParserError):
    """Raised for unsupported file extensions."""


@dataclass
class TextBlock:
    index: int
    kind: str
    text: str
    page: int | None = None


@dataclass
class ParsedDocument:
    text: str
    blocks: list[TextBlock] = field(default_factory=list)
    pages: int = 0
    warnings: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)
