from __future__ import annotations

import json
import logging
import re
import time
from functools import lru_cache
from typing import Any, Protocol, TypeVar

import httpx
from pydantic import BaseModel, ValidationError

from ..config import get_settings

logger = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)


class LLMError(Exception):
    """LLM provider is unavailable or returned an empty response."""


class LLMFormatError(LLMError):
    """LLM returned data that does not match the expected JSON schema."""


class LLMProvider(Protocol):
    name: str

    def chat(
        self,
        messages: list[dict[str, str]],
        *,
        json_mode: bool = False,
        temperature: float | None = None,
        max_tokens: int = 2048,
    ) -> str: ...


class OllamaProvider:
    name = "ollama"

    def __init__(self, base_url: str, model: str, timeout: float, num_ctx: int) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.num_ctx = num_ctx
        self.client = httpx.Client(
            timeout=httpx.Timeout(timeout, connect=5.0),
            trust_env=False,
        )

    def chat(
        self,
        messages: list[dict[str, str]],
        *,
        json_mode: bool = False,
        temperature: float | None = None,
        max_tokens: int = 2048,
    ) -> str:
        settings = get_settings()
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "options": {
                "temperature": settings.llm_temperature if temperature is None else temperature,
                "num_ctx": self.num_ctx,
                "num_predict": max_tokens,
            },
        }
        if json_mode:
            payload["format"] = "json"

        started = time.perf_counter()
        try:
            response = self.client.post(f"{self.base_url}/api/chat", json=payload)
            response.raise_for_status()
            data = response.json()
        except httpx.HTTPError as exc:
            raise LLMError(
                f"Ollama недоступна по адресу {self.base_url}. "
                "Проверьте, что сервис запущен и модель загружена."
            ) from exc
        except ValueError as exc:
            raise LLMError("Ollama вернула некорректный ответ.") from exc

        content = (data.get("message") or {}).get("content", "")
        if not isinstance(content, str) or not content.strip():
            raise LLMError("Ollama вернула пустой ответ.")

        logger.info(
            "llm_request provider=%s model=%s json=%s duration=%.2fs chars=%d",
            self.name,
            self.model,
            json_mode,
            time.perf_counter() - started,
            len(content),
        )
        return content


class MockProvider:
    """Deterministic provider for tests and offline demos."""

    name = "mock"

    EXTRACTION = {
        "process_name": "Сборка электронного блока",
        "process_boundaries": "От выдачи комплектующих до упаковки готового блока",
        "goal": "Снизить долю ручных операций и уровень брака",
        "participants": ["Оператор", "Контролёр", "Мастер участка"],
        "equipment": ["Паяльная станция", "Тестер", "Рабочее место"],
        "inputs_outputs": "Вход: плата и компоненты; выход: собранный и проверенный блок",
        "manual_operations": [
            "Установка компонентов на плату",
            "Пайка выводов",
            "Визуальный контроль",
            "Упаковка готового изделия",
        ],
        "parameters": ["Температура пайки 240–260 °C", "Время пайки 3–5 с"],
        "constraints_safety": "Соблюдать антистатику, температурный режим и охрану труда",
        "success_criteria": "Снижение брака не менее чем на 20%",
    }

    STRUCTURE = {
        "as_is": {
            "summary": (
                "Сборка электронного блока выполняется вручную на участке "
                "с паяльной станцией."
            ),
            "steps": [
                {
                    "id": 1,
                    "name": "Установка компонентов",
                    "description": "Оператор вручную устанавливает компоненты на плату.",
                    "actor": "Оператор",
                    "equipment": "Рабочее место, антистатическая оснастка",
                    "inputs": "Плата, компоненты",
                    "outputs": "Плата с установленными компонентами",
                    "duration": "5–7 мин",
                    "manual": True,
                    "pain_points": ["Высокая доля ручного труда", "Риск ошибки установки"],
                    "source": "документы проекта",
                },
                {
                    "id": 2,
                    "name": "Пайка",
                    "description": "Оператор паяет выводы при температуре 240–260 °C.",
                    "actor": "Оператор",
                    "equipment": "Паяльная станция",
                    "inputs": "Плата с компонентами",
                    "outputs": "Собранный блок",
                    "duration": "3–5 с на контакт",
                    "manual": True,
                    "pain_points": ["Зависимость качества от квалификации"],
                    "source": "документы проекта",
                },
                {
                    "id": 3,
                    "name": "Контроль и упаковка",
                    "description": "Контролёр проверяет блок и упаковывает изделие.",
                    "actor": "Контролёр",
                    "equipment": "Тестер, упаковочное место",
                    "inputs": "Собранный блок",
                    "outputs": "Готовая упаковка",
                    "duration": "3–5 мин",
                    "manual": True,
                    "pain_points": ["Субъективность визуального контроля"],
                    "source": "документы проекта",
                },
            ],
            "pain_points": [
                "Высокая доля ручных операций",
                "Зависимость качества от квалификации оператора",
                "Субъективный визуальный контроль",
            ],
        },
        "to_be": {
            "goal": "Автоматизировать установку компонентов и контроль, снизить брак.",
            "changes": [
                {
                    "step_id": 1,
                    "change": "Внедрить автоматическую установку компонентов",
                    "automation": "Установщик SMD-компонентов",
                    "effect": "Снижение времени и ошибок установки",
                },
                {
                    "step_id": 2,
                    "change": "Автоматизировать пайку и контроль температурного профиля",
                    "automation": "Печь оплавления / роботизированная пайка",
                    "effect": "Стабильность качества",
                },
                {
                    "step_id": 3,
                    "change": "Внедрить автоматическую оптическую инспекцию",
                    "automation": "AOI-система",
                    "effect": "Объективный контроль",
                },
            ],
            "automated_functions": [
                "Автоматическая установка компонентов",
                "Контроль температурного профиля пайки",
                "Автоматическая оптическая инспекция",
                "Учёт и прослеживаемость партий",
            ],
        },
        "manual_operations": [
            "Установка компонентов на плату",
            "Пайка выводов",
            "Визуальный контроль",
            "Упаковка готового изделия",
        ],
        "open_questions": [
            "Требуется уточнить бюджет автоматизации",
            "Требуется уточнить требования к интеграции с учётной системой",
        ],
        "specialists": [
            "Системный аналитик",
            "Инженер-технолог",
            "Разработчик АСУ ТП",
            "Тестировщик",
            "Технический писатель",
        ],
    }

    def chat(
        self,
        messages: list[dict[str, str]],
        *,
        json_mode: bool = False,
        temperature: float | None = None,
        max_tokens: int = 2048,
    ) -> str:
        text = "\n".join(message.get("content", "") for message in messages).lower()
        if "as-is" in text or "to-be" in text or "структурир" in text:
            return json.dumps(self.STRUCTURE, ensure_ascii=False)
        return json.dumps(self.EXTRACTION, ensure_ascii=False)


@lru_cache
def get_provider() -> LLMProvider:
    settings = get_settings()
    if settings.llm_provider.lower() == "mock":
        return MockProvider()
    return OllamaProvider(
        base_url=settings.ollama_url,
        model=settings.ollama_model,
        timeout=settings.llm_timeout,
        num_ctx=settings.llm_num_ctx,
    )


def _find_balanced_json(text: str) -> str | None:
    for start, char in enumerate(text):
        if char not in "{[":
            continue
        stack: list[str] = []
        in_string = False
        escaped = False
        for index in range(start, len(text)):
            current = text[index]
            if in_string:
                if escaped:
                    escaped = False
                elif current == "\\":
                    escaped = True
                elif current == '"':
                    in_string = False
                continue
            if current == '"':
                in_string = True
            elif current in "{[":
                stack.append(current)
            elif current in "}]":
                if not stack:
                    break
                opening = stack.pop()
                if (opening == "{" and current != "}") or (
                    opening == "[" and current != "]"
                ):
                    break
                if not stack:
                    return text[start : index + 1]
    return None


def extract_json(raw: str) -> Any:
    """Extract a JSON object/array from an LLM response.

    Models often wrap JSON in Markdown fences or add a short explanation. This
    function tries strict parsing first, then fenced blocks, then a balanced
    brace/bracket scan.
    """

    raw = raw.strip()
    candidates: list[str] = [raw]
    candidates.extend(
        match.group(1).strip()
        for match in re.finditer(r"```(?:json)?\s*(.*?)```", raw, re.DOTALL)
    )

    for candidate in candidates:
        try:
            return json.loads(candidate)
        except json.JSONDecodeError:
            pass
        balanced = _find_balanced_json(candidate)
        if balanced is not None:
            try:
                return json.loads(balanced)
            except json.JSONDecodeError:
                pass

    raise LLMFormatError("Модель вернула ответ, который не удалось разобрать как JSON.")


def chat_json(
    provider: LLMProvider,
    messages: list[dict[str, str]],
    model_class: type[T],
    *,
    retries: int = 1,
) -> T:
    working = [dict(message) for message in messages]
    last_error: Exception | None = None

    for attempt in range(retries + 1):
        raw = provider.chat(working, json_mode=True)
        try:
            return model_class.model_validate(extract_json(raw))
        except (LLMFormatError, ValidationError, ValueError, TypeError) as exc:
            last_error = exc
            logger.warning("llm_json_parse_failed attempt=%d error=%s", attempt + 1, exc)
            if attempt < retries:
                working.extend(
                    [
                        {"role": "assistant", "content": raw},
                        {
                            "role": "user",
                            "content": (
                                f"Ответ не соответствует схеме: {last_error}. "
                                "Верни только валидный JSON без Markdown, "
                                "пояснений и лишних полей."
                            ),
                        },
                    ]
                )

    raise LLMFormatError(f"Не удалось получить валидный JSON от модели: {last_error}")
