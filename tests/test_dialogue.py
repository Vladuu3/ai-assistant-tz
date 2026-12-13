import pytest

from src.tzapp.dialogue import QUESTIONS, DialogueError, apply_answer, initial_state
from src.tzapp.schemas import slot_aliases


def test_slot_keys_match_the_form():
    assert slot_aliases() == {question.key for question in QUESTIONS}
    assert len(QUESTIONS) == 10


def test_dialogue_reaches_ready_state():
    state = initial_state()
    reply = ""
    for number in range(10):
        state, reply = apply_answer(state, f"ответ {number}", [])
    assert state.status == "ready"
    assert len(state.slots) == 10
    assert "формировать" in reply


def test_parameters_are_shown_on_their_question():
    state = initial_state()
    reply = ""
    for _ in range(6):
        state, reply = apply_answer(state, "описание процесса", [{"raw": "90 °C"}])
    assert "90 °C" in reply


def test_empty_answer_is_rejected():
    with pytest.raises(DialogueError):
        apply_answer(initial_state(), "   ", [])
