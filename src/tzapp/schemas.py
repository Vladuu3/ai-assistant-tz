from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from .dialogue import QUESTIONS

Status = Literal["interview", "ready", "generated"]
ParameterKind = Literal["temperature", "pressure", "time"]


class SlotsIn(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    shop: str = Field(min_length=1, max_length=4000)
    object_name: str = Field(alias="objectName", min_length=1, max_length=4000)
    basis: str = Field(min_length=1, max_length=4000)
    goal: str = Field(min_length=1, max_length=4000)
    as_is: str = Field(alias="asIs", min_length=1, max_length=4000)
    bottlenecks: str = Field(min_length=1, max_length=4000)
    parameters_notes: str = Field(alias="parametersNotes", min_length=1, max_length=4000)
    changes: str = Field(min_length=1, max_length=4000)
    boundaries: str = Field(min_length=1, max_length=4000)
    safety_and_people: str = Field(alias="safetyAndPeople", min_length=1, max_length=4000)

    def as_public(self) -> dict[str, str]:
        return self.model_dump(by_alias=True)


def slot_aliases() -> set[str]:
    aliases = set()
    for name, field in SlotsIn.model_fields.items():
        aliases.add(field.alias or name)
    return aliases


assert slot_aliases() == {question.key for question in QUESTIONS}


class SessionCreate(BaseModel):
    title: str | None = Field(default=None, max_length=120)


class MessageIn(BaseModel):
    text: str = Field(min_length=1, max_length=4000)


class ParseIn(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    session_id: str = Field(alias="sessionId")
    filename: str = Field(min_length=1, max_length=180)
    content_base64: str = Field(alias="contentBase64", min_length=1)


class SessionIdIn(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    session_id: str = Field(alias="sessionId")


class FacilitateIn(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    session_id: str = Field(alias="sessionId")
    answer: str | None = Field(default=None, max_length=4000)


class DirectIn(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    title: str | None = Field(default=None, max_length=120)
    source_text: str = Field(default="", alias="sourceText", max_length=200_000)
    slots: SlotsIn


class ParameterOut(BaseModel):
    kind: ParameterKind
    raw: str
    context: str


class Suggestions(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    summary: str = ""
    manual_operations: list[str] = Field(default_factory=list, alias="manualOperations")


class MessageOut(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    role: Literal["user", "assistant"]
    text: str
    created_at: str = Field(alias="createdAt")


class FileInfo(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    filename: str
    char_count: int = Field(alias="charCount")
    ocr_pages: int = Field(alias="ocrPages")
    warnings: list[str]


class SessionOut(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: str
    title: str
    created_at: str = Field(alias="createdAt")
    status: Status
    question_index: int = Field(alias="questionIndex")
    question_count: int = Field(alias="questionCount")
    current_question: str | None = Field(alias="currentQuestion")
    slots: dict[str, str]
    parameters: list[ParameterOut]
    suggestions: Suggestions
    messages: list[MessageOut]
    files: list[FileInfo]
    excerpt: str
    has_document: bool = Field(alias="hasDocument")
    model_warning: str | None = Field(default=None, alias="modelWarning")
    active_agent: str | None = Field(default=None, alias="activeAgent")


class SessionSummary(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: str
    title: str
    created_at: str = Field(alias="createdAt")
    status: Status
    file_count: int = Field(alias="fileCount")
    has_document: bool = Field(alias="hasDocument")


class HealthOut(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    ok: bool
    ollama: bool
    model: str
    tesseract: bool
    ocr_languages: list[str] = Field(alias="ocrLanguages")
