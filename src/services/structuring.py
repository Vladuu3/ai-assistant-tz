from __future__ import annotations

import logging
import re
from typing import Any

from sqlalchemy.orm import Session

from ..models import Project
from ..models import Session as DialogueSession
from ..schemas import AsIs, AsIsStep, StructurePayload, ToBe, ToBeChange
from .dialogue import FIELDS, _entry, field_is_answered
from .documents import build_context
from .llm import LLMError, chat_json, get_provider
from .prompts import build_structuring_messages

logger = logging.getLogger(__name__)

DEFAULT_SPECIALISTS = [
    "Системный аналитик",
    "Инженер-технолог",
    "Разработчик АСУ ТП",
    "Тестировщик",
    "Технический писатель",
]


def _value(brief: dict[str, Any], key: str) -> str:
    entry = _entry(brief, key)
    return str(entry.get("value", "")).strip()


def _split_items(value: str) -> list[str]:
    if not value:
        return []
    parts = re.split(r"[;\n]+|,\s*(?=[А-ЯA-Z])", value)
    return [part.strip(" .-–—") for part in parts if part.strip(" .-–—")]


def _skipped_fields(brief: dict[str, Any]) -> list[str]:
    return [
        f"Уточнить: {field.label}"
        for field in FIELDS
        if not field_is_answered(brief, field.key)
        or _entry(brief, field.key).get("skipped")
    ]


def fallback_structure(
    project: Project,
    brief: dict[str, Any],
    documents: list[Any] | None = None,
) -> dict[str, Any]:
    process_name = _value(brief, "process_name") or project.name
    boundaries = _value(brief, "process_boundaries")
    goal = _value(brief, "goal")
    participants = _value(brief, "participants")
    equipment = _value(brief, "equipment")
    inputs_outputs = _value(brief, "inputs_outputs")
    manual_operations = _split_items(_value(brief, "manual_operations"))
    parameters = _value(brief, "parameters")
    constraints = _value(brief, "constraints_safety")

    if not manual_operations:
        manual_operations = [
            "Операции, требующие уточнения (в документах не выделены явно)"
        ]

    steps: list[AsIsStep] = []
    changes: list[ToBeChange] = []
    for index, operation in enumerate(manual_operations, start=1):
        steps.append(
            AsIsStep(
                id=index,
                name=operation,
                description=f"Ручная операция: {operation}.",
                actor=participants,
                equipment=equipment,
                inputs=inputs_outputs,
                outputs="",
                duration="",
                manual=True,
                pain_points=["Ручной труд", "Зависимость от квалификации исполнителя"],
                source="ответы пользователя / документы проекта",
            )
        )
        changes.append(
            ToBeChange(
                step_id=index,
                change=f"Автоматизировать операцию «{operation}»",
                automation="Требуется подобрать техническое решение",
                effect="Снижение доли ручного труда и вариативности результата",
            )
        )

    summary_parts = [f"Процесс: {process_name}."]
    if boundaries:
        summary_parts.append(f"Границы: {boundaries}.")
    if inputs_outputs:
        summary_parts.append(f"Входы и выходы: {inputs_outputs}.")
    if parameters:
        summary_parts.append(f"Режимные параметры: {parameters}.")
    if constraints:
        summary_parts.append(f"Ограничения и безопасность: {constraints}.")

    payload = StructurePayload(
        as_is=AsIs(
            summary=" ".join(summary_parts),
            steps=steps,
            pain_points=[
                "Высокая доля ручных операций",
                "Зависимость качества от квалификации исполнителя",
            ],
        ),
        to_be=ToBe(
            goal=goal or "Снизить долю ручных операций и стабилизировать качество.",
            changes=changes,
            automated_functions=[f"Автоматизация: {op}" for op in manual_operations],
        ),
        manual_operations=manual_operations,
        open_questions=_skipped_fields(brief),
        specialists=DEFAULT_SPECIALISTS,
    )
    logger.info("structure_fallback project_id=%d steps=%d", project.id, len(steps))
    return payload.model_dump()


def build_structure(
    db: Session,
    project: Project,
    session: DialogueSession,
) -> dict[str, Any]:
    brief = session.brief or {}
    documents = list(project.documents)
    context = build_context(documents)

    provider = get_provider()
    messages = build_structuring_messages(
        project.name,
        project.description,
        brief,
        context,
    )

    try:
        payload = chat_json(provider, messages, StructurePayload)
    except LLMError as exc:
        logger.warning("structure_llm_failed project_id=%d error=%s", project.id, exc)
        return fallback_structure(project, brief, documents)

    if not payload.as_is.steps:
        logger.warning("structure_empty_steps project_id=%d", project.id)
        return fallback_structure(project, brief, documents)

    source_default = "документы проекта / ответы пользователя"
    for step in payload.as_is.steps:
        if not step.source:
            step.source = source_default

    if not payload.manual_operations:
        payload.manual_operations = _split_items(_value(brief, "manual_operations"))
    if not payload.specialists:
        payload.specialists = DEFAULT_SPECIALISTS

    skipped = _skipped_fields(brief)
    for question in skipped:
        if question not in payload.open_questions:
            payload.open_questions.append(question)

    logger.info(
        "structure_built project_id=%d session_id=%d steps=%d changes=%d",
        project.id,
        session.id,
        len(payload.as_is.steps),
        len(payload.to_be.changes),
    )
    return payload.model_dump()
