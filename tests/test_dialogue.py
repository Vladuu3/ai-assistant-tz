from __future__ import annotations

from src.services import dialogue


def _brief() -> dict[str, object]:
    return {}


def test_extraction_comes_from_documents() -> None:
    brief = {
        "process_name": {"value": "Сборка", "source": "документы проекта", "skipped": False},
        "goal": {"value": "Снизить брак", "source": "документы проекта", "skipped": False},
    }

    assert dialogue.field_is_answered(brief, "process_name")
    assert not dialogue.field_is_answered(brief, "participants")


def test_question_flow_and_progress() -> None:
    brief = _brief()
    first = dialogue.next_field(brief)
    assert first is not None
    brief[first.key] = {"value": "", "source": "пользователь", "skipped": True}
    brief["_current_field"] = "goal"

    progress = dialogue.progress(brief)
    assert progress.filled == 1
    assert progress.total == 10
    assert progress.percent == 10


def test_skip_phrase_marks_field_skipped() -> None:
    brief = {"_current_field": "process_name"}
    updated, answer, status = dialogue.handle_message(brief, "Не знаю")

    assert updated["process_name"]["skipped"] is True
    assert "Вопрос 2 из 10" in answer
    assert status == "collecting"


def test_generate_phrase_finishes_collection() -> None:
    brief = {"_current_field": "parameters"}
    updated, answer, status = dialogue.handle_message(brief, "Сформировать ТЗ")

    assert updated["_confirmed"] is True
    assert status == "ready"
    assert "AS-IS" in answer


def test_answers_are_stored_with_source() -> None:
    brief = {"_current_field": "goal"}
    updated, _answer, _status = dialogue.handle_message(brief, "Снизить брак на 20%")

    assert updated["goal"]["value"] == "Снизить брак на 20%"
    assert updated["goal"]["source"] == "ответ пользователя"


def test_unknown_text_asks_for_confirmation_when_ready() -> None:
    brief: dict[str, object] = {"_confirmed": False}
    for field in dialogue.FIELDS:
        brief[field.key] = {"value": "значение", "source": "тест", "skipped": False}

    updated, answer, status = dialogue.handle_message(brief, "Что-то непонятное")

    assert status == "ready"
    assert "подтвердите" in answer.lower()
    assert updated["_confirmed"] is False
