import base64
import json

from .config import MAX_UPLOAD_BYTES
from .db import connection
from .dialogue import QUESTIONS, DialogueError, DialogueState, apply_answer, prompt_for
from .documents import NARRATIVE_KEYS, fallback_narrative
from .llm import LLMError, complete_json
from .service import (
    DEFAULT_TITLE,
    SessionError,
    _add_message,
    _now,
    _require_id,
    _row,
    _source_text,
    _write_document,
    add_file,
    get_session,
)

FACTS_LIMIT = 1500


def run_parser(session_id: str, filename: str, content_base64: str):
    _require_id(session_id)
    _mark(session_id, "parser")
    try:
        raw = base64.b64decode(content_base64, validate=False)
    except ValueError as exc:
        raise SessionError("Файл не прочитан") from exc
    if len(raw) > MAX_UPLOAD_BYTES:
        raise SessionError("Файл больше 20 МБ")
    session = add_file(session_id, filename, raw)
    _mark(session_id, "parser")
    return session


def run_detective(session_id: str):
    _require_id(session_id)
    _mark(session_id, "detective")
    excerpt = _source_text(session_id)[:3000]
    parameters = _parameters(session_id)
    try:
        data = complete_json(
            "Ты детектив предпроектного задания. Извлеки только факты из текста. "
            "Верни JSON: process (строка), manualOperations (массив), "
            "parameters (массив строк), gaps (массив строк). "
            "Не добавляй фамилии, телефоны и марки оборудования, которых нет в тексте.",
            excerpt or "Текст документа пуст.",
        )
        facts = {
            "process": _text(data.get("process"))[:2000],
            "manualOperations": _strings(data.get("manualOperations") or data.get("manual_operations")),
            "parameters": _strings(data.get("parameters")) or [item["raw"] for item in parameters],
            "gaps": _strings(data.get("gaps")),
        }
        warning = ""
    except LLMError as exc:
        facts = {
            "process": excerpt[:400],
            "manualOperations": [],
            "parameters": [item["raw"] for item in parameters],
            "gaps": ["Модель не ответила, факты ограничены текстом парсера."],
        }
        warning = str(exc)
    _save_agent(session_id, "detective", facts, warning)
    _save_suggestions(session_id, facts["process"], facts["manualOperations"])
    return get_session(session_id)


def run_classifier(session_id: str):
    _require_id(session_id)
    _mark(session_id, "classifier")
    detective = _agent_blob(session_id).get("detective") or {}
    if not isinstance(detective, dict):
        detective = {}
    try:
        data = complete_json(
            "Ты классификатор действий. Раздели операции на ручные и уже механизированные. "
            "Не придумывай автоматизацию, которой нет во входе. "
            "Верни JSON: manual (массив), mechanized (массив).",
            json.dumps(detective, ensure_ascii=False)[:FACTS_LIMIT],
        )
        manual = _strings(data.get("manual")) or _strings(detective.get("manualOperations"))
        classified = {
            "manual": manual,
            "mechanized": _strings(data.get("mechanized")),
        }
        warning = ""
    except LLMError as exc:
        classified = {"manual": _strings(detective.get("manualOperations")), "mechanized": []}
        warning = str(exc)
    _save_agent(session_id, "classifier", classified, warning)
    return get_session(session_id)


def run_facilitator(session_id: str, answer: str | None):
    _require_id(session_id)
    _mark(session_id, "facilitator")
    if answer is not None:
        return _accept_answer(session_id, answer)
    return _ask_current(session_id)


def run_structurer(session_id: str):
    _require_ready(session_id)
    _mark(session_id, "structurer")
    slots = _slots(session_id)
    try:
        data = complete_json(
            "Ты структурировщик. Опиши текущее и целевое состояние процесса. "
            "Верни JSON с непустыми строками asIs и toBe. Только факты из ответов.",
            json.dumps(slots, ensure_ascii=False),
        )
        structured = {
            "asIs": _text(data.get("asIs") or data.get("as_is")) or slots.get("asIs", ""),
            "toBe": _text(data.get("toBe") or data.get("to_be")) or slots.get("changes", ""),
        }
        warning = ""
    except LLMError as exc:
        structured = {"asIs": slots.get("asIs", ""), "toBe": slots.get("changes", "")}
        warning = str(exc)
    _save_agent(session_id, "structurer", structured, warning)
    return get_session(session_id)


def run_minimizer(session_id: str):
    _require_ready(session_id)
    _mark(session_id, "minimizer")
    slots = _slots(session_id)
    structured = _agent_blob(session_id).get("structurer") or {}
    try:
        data = complete_json(
            "Ты минимайзер. Сократи предлагаемое решение. "
            "Убери марки оборудования, которых нет во входе, и лишнюю детализацию. "
            "Верни JSON: proposedSolution (строка), removed (массив строк).",
            json.dumps({"slots": slots, "structure": structured}, ensure_ascii=False)[:3000],
        )
        minimized = {
            "proposedSolution": _text(data.get("proposedSolution")) or slots.get("changes", ""),
            "removed": _strings(data.get("removed")),
        }
        warning = ""
    except LLMError as exc:
        minimized = {"proposedSolution": slots.get("changes", ""), "removed": []}
        warning = str(exc)
    _save_agent(session_id, "minimizer", minimized, warning)
    return get_session(session_id)


def run_translator(session_id: str):
    _require_ready(session_id)
    _mark(session_id, "translator")
    slots = _slots(session_id)
    parameters = _parameters(session_id)
    narrative = fallback_narrative(slots, parameters)
    blob = _agent_blob(session_id)
    if blob.get("structurer", {}).get("asIs"):
        narrative["current_state"] = blob["structurer"]["asIs"]
    if blob.get("minimizer", {}).get("proposedSolution"):
        narrative["proposed_solution"] = blob["minimizer"]["proposedSolution"]
    try:
        data = complete_json(
            "Ты переводчик с языка технолога на язык задания для проектировщика. "
            "Пиши официально и коротко. Не добавляй факты. "
            "Верни JSON с непустыми строками: " + ", ".join(NARRATIVE_KEYS) + ".",
            json.dumps(narrative, ensure_ascii=False),
        )
        translated = {}
        for key in NARRATIVE_KEYS:
            value = _text(data.get(key))
            translated[key] = value or narrative[key]
        warning = ""
    except LLMError as exc:
        translated = narrative
        warning = str(exc)
    with connection() as con:
        con.execute(
            "UPDATE sessions SET narrative_json = ?, model_warning = ?, active_agent = ? WHERE id = ?",
            (json.dumps(translated, ensure_ascii=False), warning, "translator", session_id),
        )
    return get_session(session_id)


def run_documentalist(session_id: str):
    _require_ready(session_id)
    _mark(session_id, "documentalist")
    _write_document(session_id, _slots(session_id))
    _mark(session_id, "documentalist")
    return get_session(session_id)


def run_document_chain(session_id: str):
    run_structurer(session_id)
    run_minimizer(session_id)
    run_translator(session_id)
    return run_documentalist(session_id)


def _accept_answer(session_id: str, answer: str):
    with connection() as con:
        row = _row(con, session_id)
        parameters = json.loads(row["parameters_json"])
        state = DialogueState(
            question_index=row["question_index"],
            slots=json.loads(row["slots_json"]),
            status=row["status"],
        )
        try:
            updated, canned = apply_answer(state, answer, parameters)
        except DialogueError as exc:
            raise SessionError(str(exc)) from exc
        created = _now()
        _add_message(con, session_id, "user", answer.strip(), created)
        if updated.status == "ready":
            reply = canned
        else:
            reply = _phrase(updated.question_index, parameters, _facts_text(session_id))
        _add_message(con, session_id, "assistant", reply, created)
        title = row["title"]
        if title == DEFAULT_TITLE and updated.slots.get("objectName"):
            title = updated.slots["objectName"][:120]
        con.execute(
            """
            UPDATE sessions
            SET question_index = ?, slots_json = ?, status = ?, title = ?, active_agent = ?
            WHERE id = ?
            """,
            (
                updated.question_index,
                json.dumps(updated.slots, ensure_ascii=False),
                updated.status,
                title,
                "facilitator",
                session_id,
            ),
        )
    return get_session(session_id)


def _ask_current(session_id: str):
    with connection() as con:
        row = _row(con, session_id)
        status = row["status"]
        index = row["question_index"]
        parameters = json.loads(row["parameters_json"])
    if status != "interview" or index >= len(QUESTIONS):
        return get_session(session_id)
    question = _phrase(index, parameters, _facts_text(session_id))
    with connection() as con:
        last = con.execute(
            "SELECT id, role FROM messages WHERE session_id = ? ORDER BY id DESC LIMIT 1",
            (session_id,),
        ).fetchone()
        if last is not None and last["role"] == "assistant":
            con.execute("UPDATE messages SET body = ? WHERE id = ?", (question, last["id"]))
        else:
            _add_message(con, session_id, "assistant", question, _now())
        con.execute(
            "UPDATE sessions SET active_agent = ? WHERE id = ?",
            ("facilitator", session_id),
        )
    return get_session(session_id)


def _phrase(index: int, parameters: list[dict], facts: str) -> str:
    fallback = prompt_for(index, parameters)
    try:
        data = complete_json(
            "Ты фасилитатор. Задай один короткий вопрос на русском только по указанной теме. "
            "Верни JSON: {\"question\": \"...\"}.",
            f"Тема:\n{QUESTIONS[index].prompt}\n\nФакты:\n{facts[:FACTS_LIMIT]}",
        )
        question = _text(data.get("question"))
        if question:
            return question
    except LLMError:
        return fallback
    return fallback


def _facts_text(session_id: str) -> str:
    blob = _agent_blob(session_id)
    return json.dumps(
        {"detective": blob.get("detective"), "classifier": blob.get("classifier")},
        ensure_ascii=False,
    )


def _require_ready(session_id: str) -> None:
    _require_id(session_id)
    with connection() as con:
        row = _row(con, session_id)
        status = row["status"]
        index = row["question_index"]
    if status == "interview":
        left = len(QUESTIONS) - index
        raise SessionError(f"Сначала ответьте на оставшиеся вопросы: {left}")


def _slots(session_id: str) -> dict:
    with connection() as con:
        row = _row(con, session_id)
        raw = row["slots_json"]
    return json.loads(raw)


def _parameters(session_id: str) -> list[dict]:
    with connection() as con:
        row = _row(con, session_id)
        raw = row["parameters_json"]
    return json.loads(raw)


def _agent_blob(session_id: str) -> dict:
    with connection() as con:
        row = _row(con, session_id)
        raw = row["agent_json"] if "agent_json" in row.keys() else "{}"  # noqa: SIM118
    try:
        data = json.loads(raw or "{}")
    except (json.JSONDecodeError, TypeError):
        return {}
    return data if isinstance(data, dict) else {}


def _save_agent(session_id: str, name: str, payload: dict, warning: str) -> None:
    blob = _agent_blob(session_id)
    blob[name] = payload
    with connection() as con:
        con.execute(
            """
            UPDATE sessions
            SET agent_json = ?, active_agent = ?, model_warning = ?
            WHERE id = ?
            """,
            (json.dumps(blob, ensure_ascii=False), name, warning, session_id),
        )


def _save_suggestions(session_id: str, summary: str, operations: list[str]) -> None:
    suggestions = {"summary": summary, "manualOperations": operations}
    with connection() as con:
        con.execute(
            "UPDATE sessions SET suggestions_json = ? WHERE id = ?",
            (json.dumps(suggestions, ensure_ascii=False), session_id),
        )


def _mark(session_id: str, agent: str) -> None:
    with connection() as con:
        _row(con, session_id)
        con.execute(
            "UPDATE sessions SET active_agent = ? WHERE id = ?",
            (agent, session_id),
        )


def _text(value) -> str:
    return value.strip() if isinstance(value, str) else ""


def _strings(value) -> list[str]:
    if not isinstance(value, list):
        return []
    return [item.strip()[:300] for item in value if isinstance(item, str) and item.strip()][:8]
