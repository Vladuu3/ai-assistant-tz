from __future__ import annotations

import copy
import logging
from dataclasses import dataclass
from typing import Any

from ..models import Document, Project
from ..schemas import ExtractionResult, Progress
from .documents import build_context
from .llm import LLMError, LLMFormatError, chat_json, get_provider
from .prompts import build_extraction_messages

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class FieldSpec:
    key: str
    label: str
    question: str
    example: str
    required: bool = True


FIELDS: list[FieldSpec] = [
    FieldSpec(
        key="process_name",
        label="Название процесса",
        question="Как называется производственный процесс и где он выполняется?",
        example="Сборка электронного блока БП-24 на участке №2",
    ),
    FieldSpec(
        key="process_boundaries",
        label="Границы процесса",
        question="Где начинается и где заканчивается процесс? Что входит в его границы?",
        example=(
            "От выдачи комплектующих со склада до передачи упакованного блока "
            "на склад готовой продукции"
        ),
    ),
    FieldSpec(
        key="goal",
        label="Цель автоматизации",
        question="Какую цель должна решить автоматизация? Что хотите улучшить?",
        example="Снизить брак на 20% и сократить время сборки на 15%",
    ),
    FieldSpec(
        key="participants",
        label="Участники",
        question="Кто участвует в процессе и какие роли выполняет?",
        example="Оператор монтажа, контролёр ОТК, мастер участка",
    ),
    FieldSpec(
        key="equipment",
        label="Оборудование",
        question="Какое оборудование, инструменты и программные средства используются?",
        example="Паяльная станция, тестер, антистатическое рабочее место",
    ),
    FieldSpec(
        key="inputs_outputs",
        label="Входы и выходы",
        question="Что поступает на вход процесса и что получается на выходе?",
        example="Вход: плата и компоненты; выход: собранный и проверенный блок",
    ),
    FieldSpec(
        key="manual_operations",
        label="Ручные операции",
        question="Какие операции выполняются вручную? Перечислите их по шагам.",
        example="Установка компонентов, пайка, визуальный контроль, упаковка",
    ),
    FieldSpec(
        key="parameters",
        label="Режимные параметры",
        question="Какие режимные параметры важны: температура, давление, время, скорость и т.п.?",
        example="Температура пайки 240–260 °C, время пайки 3–5 с",
    ),
    FieldSpec(
        key="constraints_safety",
        label="Ограничения и безопасность",
        question="Какие есть ограничения, требования охраны труда и безопасности?",
        example="Антистатическая оснастка, местная вентиляция, СИЗ",
    ),
    FieldSpec(
        key="success_criteria",
        label="Критерии успеха",
        question="По каким показателям поймёте, что автоматизация удалась?",
        example="Снижение брака на 20%, сокращение времени цикла на 15%",
    ),
]

FIELD_BY_KEY = {field.key: field for field in FIELDS}
REQUIRED_TOTAL = sum(1 for field in FIELDS if field.required)

SKIP_PHRASES = {
    "не знаю",
    "незнаю",
    "пропустить",
    "пропусти",
    "нет данных",
    "неизвестно",
    "skip",
    "-",
}
GENERATE_PHRASES = {
    "сгенерировать",
    "сгенерируй",
    "создать тз",
    "создай тз",
    "сформировать тз",
    "сформируй тз",
    "generate",
}
CONFIRM_PHRASES = {
    "готово",
    "да",
    "подтверждаю",
    "верно",
    "всё верно",
    "все верно",
    "ок",
    "ok",
    "yes",
}


def _normalize(text: str) -> str:
    return " ".join(text.strip().lower().replace("ё", "е").split())


def is_skip(text: str) -> bool:
    return _normalize(text) in {_normalize(item) for item in SKIP_PHRASES}


def is_generate(text: str) -> bool:
    return _normalize(text) in {_normalize(item) for item in GENERATE_PHRASES}


def is_confirm(text: str) -> bool:
    return _normalize(text) in {_normalize(item) for item in CONFIRM_PHRASES}


def get_field(key: str) -> FieldSpec:
    return FIELD_BY_KEY[key]


def format_value(value: Any) -> str:
    if isinstance(value, list):
        return "; ".join(str(item).strip() for item in value if str(item).strip())
    if value is None:
        return ""
    return str(value).strip()


def _entry(brief: dict[str, Any], key: str) -> dict[str, Any]:
    value = brief.get(key)
    if isinstance(value, dict):
        return value
    return {"value": "", "source": "", "skipped": False}


def _set_value(
    brief: dict[str, Any],
    key: str,
    value: str,
    *,
    source: str,
    skipped: bool = False,
) -> None:
    brief[key] = {"value": value, "source": source, "skipped": skipped}


def field_is_answered(brief: dict[str, Any], key: str) -> bool:
    entry = _entry(brief, key)
    return bool(str(entry.get("value", "")).strip()) or bool(entry.get("skipped"))


def next_field(brief: dict[str, Any]) -> FieldSpec | None:
    for field in FIELDS:
        if field.required and not field_is_answered(brief, field.key):
            return field
    return None


def progress(brief: dict[str, Any]) -> Progress:
    filled = sum(1 for field in FIELDS if field.required and field_is_answered(brief, field.key))
    total = REQUIRED_TOTAL
    percent = round(filled * 100 / total) if total else 100
    return Progress(filled=filled, total=total, percent=percent)


def current_question(brief: dict[str, Any]) -> str | None:
    key = brief.get("_current_field")
    if not isinstance(key, str) or key not in FIELD_BY_KEY:
        return None
    return FIELD_BY_KEY[key].question


def summary(brief: dict[str, Any]) -> str:
    lines: list[str] = []
    for field in FIELDS:
        entry = _entry(brief, field.key)
        if entry.get("skipped"):
            lines.append(f"— {field.label}: не указано")
        elif str(entry.get("value", "")).strip():
            lines.append(f"— {field.label}: {entry['value']}")
    return "\n".join(lines) if lines else "Пока нет заполненных полей."


def _question_message(field: FieldSpec, brief: dict[str, Any]) -> str:
    answered = sum(1 for item in FIELDS if item.required and field_is_answered(brief, item.key))
    number = min(answered + 1, REQUIRED_TOTAL)
    return (
        f"Вопрос {number} из {REQUIRED_TOTAL}. {field.question}\n"
        f"Пример: {field.example}\n"
        "Если данных нет — напишите «Не знаю»."
    )


def _welcome(project: Project, brief: dict[str, Any]) -> str:
    lines = [
        "Здравствуйте! Я помогу подготовить техническое задание по ГОСТ 34.602-89.",
        "Сначала я изучаю загруженные документы, затем задаю уточняющие вопросы.",
    ]

    extracted = [
        field.label
        for field in FIELDS
        if str(_entry(brief, field.key).get("value", "")).strip()
    ]
    if extracted:
        lines.append("Из документов удалось извлечь: " + ", ".join(extracted) + ".")
    else:
        lines.append("В документах не удалось найти готовых ответов — задам вопросы вручную.")

    warning = brief.get("_extraction_warning")
    if isinstance(warning, str) and warning:
        lines.append(f"Предупреждение: {warning}")

    lines.append("Отвечайте кратко. Если чего-то нет — напишите «Не знаю».")
    return "\n\n".join(lines)


def extract_brief(project: Project, documents: list[Document]) -> dict[str, Any]:
    brief: dict[str, Any] = {}
    if not documents:
        return brief

    context = build_context(documents)
    if not context.strip():
        brief["_extraction_warning"] = (
            "Документы не содержат извлекаемого текста. Проверьте, не являются ли PDF сканами."
        )
        return brief

    provider = get_provider()
    messages = build_extraction_messages(project.name, context)
    try:
        extracted = chat_json(provider, messages, ExtractionResult)
    except LLMFormatError as exc:
        logger.warning(
            "document_extraction_format_failed project_id=%d error=%s",
            project.id,
            exc,
        )
        brief["_extraction_warning"] = (
            "Модель ответила, но формат данных не распознан. "
            "Заполните поля вручную или начните новый диалог."
        )
        return brief
    except LLMError as exc:
        logger.warning("document_extraction_failed project_id=%d error=%s", project.id, exc)
        brief["_extraction_warning"] = (
            "Не удалось автоматически проанализировать документы. "
            "Проверьте, что Ollama запущена и модель загружена."
        )
        return brief

    for field in FIELDS:
        raw = getattr(extracted, field.key, None)
        value = format_value(raw)
        if value:
            _set_value(brief, field.key, value, source="документы проекта")

    return brief


def create_session_data(
    project: Project, documents: list[Document]
) -> tuple[dict[str, Any], list[dict[str, str]], str]:
    brief = extract_brief(project, documents)
    brief["_confirmed"] = False

    welcome = _welcome(project, brief)
    messages: list[dict[str, str]] = [{"role": "assistant", "content": welcome}]

    next_spec = next_field(brief)
    if next_spec is not None:
        brief["_current_field"] = next_spec.key
        messages.append(
            {"role": "assistant", "content": _question_message(next_spec, brief)}
        )
        return brief, messages, "collecting"

    brief["_current_field"] = None
    messages.append(
        {
            "role": "assistant",
            "content": (
                "Все обязательные поля уже заполнены по документам. Проверьте сводку:\n\n"
                f"{summary(brief)}\n\n"
                "Напишите «Готово», чтобы перейти к формированию AS-IS/TO-BE, "
                "или уточните нужные пункты."
            ),
        }
    )
    return brief, messages, "ready"


def handle_message(
    brief: dict[str, Any], text: str
) -> tuple[dict[str, Any], str, str]:
    updated = copy.deepcopy(brief)
    text = text.strip()
    current_key = updated.get("_current_field")
    current_field = (
        get_field(current_key)
        if isinstance(current_key, str) and current_key in FIELD_BY_KEY
        else None
    )

    if is_generate(text):
        updated["_confirmed"] = True
        updated["_current_field"] = None
        return (
            updated,
            "Принято. Перехожу к формированию структуры AS-IS/TO-BE. "
            "Нажмите «Сформировать AS-IS/TO-BE», проверьте результат и сгенерируйте ТЗ.",
            "ready",
        )

    if current_field is not None and is_skip(text):
        _set_value(updated, current_field.key, "", source="пользователь: пропущено", skipped=True)
        updated["_current_field"] = None
        next_spec = next_field(updated)
        if next_spec is not None:
            updated["_current_field"] = next_spec.key
            return (
                updated,
                f"Хорошо, отметил как «не указано».\n\n{_question_message(next_spec, updated)}",
                "collecting",
            )
        return (
            updated,
            "Спасибо. Все обязательные вопросы пройдены.\n\n"
            f"Сводка:\n{summary(updated)}\n\n"
            "Напишите «Готово» или нажмите «Сформировать AS-IS/TO-BE».",
            "ready",
        )

    if current_field is not None:
        _set_value(updated, current_field.key, text, source="ответ пользователя")
        updated["_current_field"] = None
        next_spec = next_field(updated)
        if next_spec is not None:
            updated["_current_field"] = next_spec.key
            return (
                updated,
                f"Спасибо.\n\n{_question_message(next_spec, updated)}",
                "collecting",
            )
        return (
            updated,
            "Спасибо. Все обязательные поля собраны.\n\n"
            f"Сводка:\n{summary(updated)}\n\n"
            "Напишите «Готово» или нажмите «Сформировать AS-IS/TO-BE».",
            "ready",
        )

    if not updated.get("_confirmed"):
        if is_confirm(text):
            updated["_confirmed"] = True
            return (
                updated,
                "Отлично. Данные подтверждены. Нажмите «Сформировать AS-IS/TO-BE», "
                "затем «Сгенерировать ТЗ».",
                "ready",
            )
        return (
            updated,
            "Пожалуйста, подтвердите собранные данные: напишите «Готово» "
            "или уточните, что нужно изменить.",
            "ready",
        )

    return (
        updated,
        "Данные уже собраны. Нажмите «Сформировать AS-IS/TO-BE» "
        "или «Сгенерировать ТЗ».",
        "ready",
    )
