from __future__ import annotations

import re
from datetime import datetime
from typing import Annotated, Any, Literal

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field
from pydantic.alias_generators import to_camel


def _as_text(value: Any) -> str:
    """Normalize LLM output to a single string.

    Small local models sometimes return arrays where the schema asks for a
    string (for example ``inputs_outputs``). Joining them keeps the extraction
    usable instead of rejecting the whole response.
    """

    if value is None:
        return ""
    if isinstance(value, (list, tuple, set)):
        parts = [text for item in value if (text := _as_text(item))]
        return "; ".join(parts)
    if isinstance(value, dict):
        parts = []
        for key, item in value.items():
            text = _as_text(item)
            if text:
                parts.append(f"{key}: {text}")
        return "; ".join(parts)
    return str(value).strip()


def _as_list(value: Any) -> list[str]:
    """Normalize a string or array to a clean list of strings."""

    if value is None:
        return []
    if isinstance(value, (list, tuple, set)):
        return [text for item in value if (text := _as_text(item))]
    if isinstance(value, str):
        return [part.strip() for part in re.split(r"[;\n]", value) if part.strip()]
    text = _as_text(value)
    return [text] if text else []


_TRUE_VALUES = {"1", "true", "yes", "y", "да", "истина", "верно"}
_FALSE_VALUES = {"0", "false", "no", "n", "нет", "ложь", "неверно", ""}


def _as_bool(value: Any) -> bool:
    """Accept booleans as well as Russian/English words and 0/1."""

    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    if isinstance(value, str):
        normalized = value.strip().lower().replace("ё", "е")
        if normalized in _TRUE_VALUES:
            return True
        if normalized in _FALSE_VALUES:
            return False
    return False


TextValue = Annotated[str, BeforeValidator(_as_text)]
ListValue = Annotated[list[str], BeforeValidator(_as_list)]
BoolValue = Annotated[bool, BeforeValidator(_as_bool)]


class APIModel(BaseModel):
    model_config = ConfigDict(
        from_attributes=True,
        alias_generator=to_camel,
        populate_by_name=True,
    )


# ---------------------------------------------------------------------------
# Projects
# ---------------------------------------------------------------------------


class ProjectCreate(APIModel):
    name: str = Field(min_length=3, max_length=200)
    description: str = Field(default="", max_length=5000)
    customer: str = Field(default="", max_length=200)


class ProjectUpdate(APIModel):
    name: str | None = Field(default=None, min_length=3, max_length=200)
    description: str | None = Field(default=None, max_length=5000)
    customer: str | None = Field(default=None, max_length=200)


class ProjectRead(APIModel):
    id: int
    name: str
    description: str
    customer: str
    document_count: int
    session_count: int
    created_at: datetime
    updated_at: datetime


# ---------------------------------------------------------------------------
# Documents
# ---------------------------------------------------------------------------


class DocumentRead(APIModel):
    id: int
    project_id: int
    filename: str
    content_type: str
    size: int
    char_count: int
    pages: int
    warnings: list[str]
    created_at: datetime


# ---------------------------------------------------------------------------
# Dialogue
# ---------------------------------------------------------------------------


class MessageCreate(APIModel):
    content: str = Field(min_length=1, max_length=10000)


class MessageRead(APIModel):
    id: int
    role: Literal["user", "assistant", "system"]
    content: str
    created_at: datetime


class Progress(APIModel):
    filled: int
    total: int
    percent: int


class SessionSummary(APIModel):
    id: int
    project_id: int
    status: Literal["collecting", "ready", "generated"]
    progress: Progress
    current_question: str | None
    created_at: datetime
    updated_at: datetime


class SessionRead(SessionSummary):
    messages: list[MessageRead]
    brief: dict[str, Any]
    structure: StructurePayload | None = None
    tz_documents: list[TzRead] = Field(default_factory=list)


class ChatResponse(APIModel):
    message: MessageRead
    session: SessionRead


class StructureResponse(APIModel):
    structure: StructurePayload


# ---------------------------------------------------------------------------
# Structured process description (AS-IS / TO-BE)
# ---------------------------------------------------------------------------


class AsIsStep(APIModel):
    id: int
    name: TextValue
    description: TextValue = ""
    actor: TextValue = ""
    equipment: TextValue = ""
    inputs: TextValue = ""
    outputs: TextValue = ""
    duration: TextValue = ""
    manual: BoolValue = False
    pain_points: ListValue = Field(default_factory=list)
    source: TextValue = ""


class AsIs(APIModel):
    summary: TextValue = ""
    steps: list[AsIsStep] = Field(default_factory=list)
    pain_points: ListValue = Field(default_factory=list)


class ToBeChange(APIModel):
    step_id: int | None = None
    change: TextValue
    automation: TextValue = ""
    effect: TextValue = ""


class ToBe(APIModel):
    goal: TextValue = ""
    changes: list[ToBeChange] = Field(default_factory=list)
    automated_functions: ListValue = Field(default_factory=list)


class StructurePayload(APIModel):
    as_is: AsIs
    to_be: ToBe
    manual_operations: ListValue = Field(default_factory=list)
    open_questions: ListValue = Field(default_factory=list)
    specialists: ListValue = Field(default_factory=list)


# ---------------------------------------------------------------------------
# LLM extraction result
# ---------------------------------------------------------------------------


class ExtractionResult(BaseModel):
    """Fields that can be extracted from uploaded process documents."""

    process_name: TextValue = ""
    process_boundaries: TextValue = ""
    goal: TextValue = ""
    participants: ListValue = Field(default_factory=list)
    equipment: ListValue = Field(default_factory=list)
    inputs_outputs: TextValue = ""
    manual_operations: ListValue = Field(default_factory=list)
    parameters: ListValue = Field(default_factory=list)
    constraints_safety: TextValue = ""
    success_criteria: TextValue = ""


# ---------------------------------------------------------------------------
# Generated TZ documents
# ---------------------------------------------------------------------------


class TzRead(APIModel):
    id: int
    session_id: int
    version: int
    filename: str
    download_url: str
    created_at: datetime


class ProjectDetail(ProjectRead):
    documents: list[DocumentRead]
    sessions: list[SessionSummary]


# ---------------------------------------------------------------------------
# Misc
# ---------------------------------------------------------------------------


class HealthRead(APIModel):
    status: str
    version: str
    llm_provider: str


class DemoCaseRead(APIModel):
    key: str
    title: str
    description: str


# Resolve forward references (SessionRead uses TzRead, StructurePayload).
SessionRead.model_rebuild()
