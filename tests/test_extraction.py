from __future__ import annotations

import json
from types import SimpleNamespace
from typing import Any

import pytest
from src.schemas import ExtractionResult, StructurePayload
from src.services import dialogue
from src.services.llm import LLMError


class StubProvider:
    name = "stub"

    def __init__(self, response: Any) -> None:
        self.response = response
        self.calls = 0

    def chat(
        self,
        messages: list[dict[str, str]],
        *,
        json_mode: bool = False,
        temperature: float | None = None,
        max_tokens: int = 2048,
    ) -> str:
        self.calls += 1
        if isinstance(self.response, Exception):
            raise self.response
        return self.response  # type: ignore[no-any-return]


def _project() -> Any:
    return SimpleNamespace(id=1, name="Тестовый проект")


def _document() -> Any:
    return SimpleNamespace(
        filename="process.txt",
        text="Вход: плата и компоненты. Выход: собранный блок.",
        meta={},
    )


def test_extraction_result_normalizes_llm_types() -> None:
    result = ExtractionResult.model_validate(
        {
            "process_name": ["Сборка", "блока"],
            "participants": "Оператор; Контролёр",
            "inputs_outputs": ["Вход: плата", "Выход: блок"],
            "manual_operations": "Пайка\nКонтроль",
            "success_criteria": 20,
        }
    )

    assert result.process_name == "Сборка; блока"
    assert result.participants == ["Оператор", "Контролёр"]
    assert result.inputs_outputs == "Вход: плата; Выход: блок"
    assert result.manual_operations == ["Пайка", "Контроль"]
    assert result.success_criteria == "20"


def test_structure_payload_normalizes_llm_types() -> None:
    payload = StructurePayload.model_validate(
        {
            "as_is": {
                "steps": [
                    {
                        "id": "1",
                        "name": "Пайка",
                        "equipment": ["Паяльная станция", "Тестер"],
                        "manual": "да",
                    }
                ]
            },
            "to_be": {
                "changes": [{"step_id": "1", "change": "Автоматизировать пайку"}],
                "automated_functions": "Пайка; Контроль",
            },
        }
    )

    step = payload.as_is.steps[0]
    assert step.id == 1
    assert step.equipment == "Паяльная станция; Тестер"
    assert step.manual is True
    assert payload.to_be.changes[0].step_id == 1
    assert payload.to_be.automated_functions == ["Пайка", "Контроль"]


def test_extract_brief_accepts_list_values(monkeypatch: pytest.MonkeyPatch) -> None:
    provider = StubProvider(
        json.dumps(
            {
                "process_name": "Обработка шлаковых ковшей",
                "inputs_outputs": ["Шлаковые ковши", "Обработанные ковши"],
                "participants": ["Оператор", "Мастер"],
                "manual_operations": "Загрузка; Выгрузка",
            },
            ensure_ascii=False,
        )
    )
    monkeypatch.setattr(dialogue, "get_provider", lambda: provider)

    brief = dialogue.extract_brief(_project(), [_document()])

    assert "_extraction_warning" not in brief
    assert brief["inputs_outputs"]["value"] == "Шлаковые ковши; Обработанные ковши"
    assert brief["participants"]["value"] == "Оператор; Мастер"
    assert brief["manual_operations"]["value"] == "Загрузка; Выгрузка"


def test_extract_brief_reports_format_problem(monkeypatch: pytest.MonkeyPatch) -> None:
    provider = StubProvider("это не JSON")
    monkeypatch.setattr(dialogue, "get_provider", lambda: provider)

    brief = dialogue.extract_brief(_project(), [_document()])

    warning = str(brief["_extraction_warning"])
    assert "формат" in warning.lower()
    assert "Ollama" not in warning
    assert provider.calls == 2


def test_extract_brief_reports_connection_problem(monkeypatch: pytest.MonkeyPatch) -> None:
    provider = StubProvider(LLMError("Ollama недоступна"))
    monkeypatch.setattr(dialogue, "get_provider", lambda: provider)

    brief = dialogue.extract_brief(_project(), [_document()])

    assert "Ollama" in str(brief["_extraction_warning"])
