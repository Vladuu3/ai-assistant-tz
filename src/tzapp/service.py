import json
import re
import shutil
import uuid
from datetime import UTC, datetime
from pathlib import Path

from .config import data_dir
from .db import connection
from .dialogue import QUESTIONS, DialogueError, DialogueState, apply_answer, prompt_for
from .documents import NARRATIVE_KEYS, build_docx, fallback_narrative
from .llm import MODEL_UNAVAILABLE, LLMError, polish, suggest_from_text
from .parameters import extract_parameters
from .parsing import ParseError, extract_document
from .schemas import (
    DirectIn,
    FileInfo,
    MessageOut,
    ParameterOut,
    SessionOut,
    SessionSummary,
    Suggestions,
)

DEFAULT_TITLE = "Новое задание"


class SessionNotFound(Exception):
    pass


class SessionError(Exception):
    pass


def health_flags() -> dict:
    from .config import ollama_model
    from .llm import ollama_reachable
    from .parsing import _ocr_languages, tesseract_path

    languages = sorted(_ocr_languages())
    return {
        "ok": True,
        "ollama": ollama_reachable(),
        "model": ollama_model(),
        "tesseract": tesseract_path() is not None,
        "ocrLanguages": languages,
    }


def list_sessions() -> list[SessionSummary]:
    with connection() as con:
        rows = con.execute(
            """
            SELECT s.id, s.title, s.created_at, s.status, s.docx_path,
                   (SELECT COUNT(*) FROM documents d WHERE d.session_id = s.id) AS file_count
            FROM sessions s
            ORDER BY s.created_at DESC
            """
        ).fetchall()
    return [
        SessionSummary.model_validate(
            {
                "id": row["id"],
                "title": row["title"],
                "createdAt": row["created_at"],
                "status": row["status"],
                "fileCount": row["file_count"],
                "hasDocument": _file_ready(row["docx_path"]),
            }
        )
        for row in rows
    ]


def create_session(title: str | None) -> SessionOut:
    session_id = uuid.uuid4().hex
    created = _now()
    label = (title or "").strip()[:120] or DEFAULT_TITLE
    first = prompt_for(0, [])
    with connection() as con:
        con.execute(
            """
            INSERT INTO sessions (
                id, title, created_at, status, question_index, slots_json,
                parameters_json, suggestions_json, narrative_json, model_warning
            ) VALUES (?, ?, ?, 'interview', 0, '{}', '[]', '{}', '{}', '')
            """,
            (session_id, label, created),
        )
        _add_message(con, session_id, "assistant", first, created)
    return get_session(session_id)


def get_session(session_id: str) -> SessionOut:
    _require_id(session_id)
    with connection() as con:
        return _load(con, session_id)


def delete_session(session_id: str) -> None:
    _require_id(session_id)
    with connection() as con:
        row = con.execute("SELECT id FROM sessions WHERE id = ?", (session_id,)).fetchone()
        if row is None:
            raise SessionNotFound()
        con.execute("DELETE FROM sessions WHERE id = ?", (session_id,))
    shutil.rmtree(session_dir(session_id), ignore_errors=True)


def add_file(session_id: str, filename: str, raw: bytes) -> SessionOut:
    _require_id(session_id)
    if not raw:
        raise SessionError("Пустой файл")
    stored_name = _safe_name(filename)
    suffix = Path(stored_name).suffix.lower()
    if suffix not in {".pdf", ".docx", ".txt"}:
        raise SessionError("Нужен файл PDF, DOCX или TXT")
    get_session(session_id)
    path = _unique_path(session_dir(session_id) / "uploads", stored_name)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(raw)
    try:
        parsed = extract_document(path)
    except ParseError as exc:
        path.unlink(missing_ok=True)
        raise SessionError(str(exc)) from exc
    _append_source(session_id, path.name, parsed.text)
    with connection() as con:
        con.execute(
            """
            INSERT INTO documents (session_id, filename, char_count, ocr_pages, warnings_json)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                session_id,
                path.name,
                len(parsed.text),
                parsed.ocr_pages,
                json.dumps(parsed.warnings, ensure_ascii=False),
            ),
        )
        _refresh_parameters(con, session_id)
    return get_session(session_id)


def analyze(session_id: str) -> SessionOut:
    record = get_session(session_id)
    excerpt = _source_text(session_id)[:3000]
    warning = ""
    suggestions = {"summary": "", "manualOperations": []}
    try:
        suggestions = suggest_from_text(excerpt)
    except LLMError as exc:
        warning = str(exc)
    with connection() as con:
        con.execute(
            "UPDATE sessions SET suggestions_json = ?, model_warning = ? WHERE id = ?",
            (json.dumps(suggestions, ensure_ascii=False), warning, record.id),
        )
    return get_session(session_id)


def add_message(session_id: str, text: str) -> SessionOut:
    _require_id(session_id)
    with connection() as con:
        row = _row(con, session_id)
        parameters = json.loads(row["parameters_json"])
        state = DialogueState(
            question_index=row["question_index"],
            slots=json.loads(row["slots_json"]),
            status=row["status"],
        )
        try:
            updated, reply = apply_answer(state, text, parameters)
        except DialogueError as exc:
            raise SessionError(str(exc)) from exc
        created = _now()
        _add_message(con, session_id, "user", text.strip(), created)
        _add_message(con, session_id, "assistant", reply, created)
        title = row["title"]
        if title == DEFAULT_TITLE and updated.slots.get("objectName"):
            title = updated.slots["objectName"][:120]
        con.execute(
            """
            UPDATE sessions
            SET question_index = ?, slots_json = ?, status = ?, title = ?
            WHERE id = ?
            """,
            (
                updated.question_index,
                json.dumps(updated.slots, ensure_ascii=False),
                updated.status,
                title,
                session_id,
            ),
        )
    return get_session(session_id)


def generate(session_id: str) -> SessionOut:
    _require_id(session_id)
    with connection() as con:
        row = _row(con, session_id)
    if row["status"] == "interview":
        left = len(QUESTIONS) - row["question_index"]
        raise SessionError(f"Сначала ответьте на оставшиеся вопросы: {left}")
    _write_document(session_id, json.loads(row["slots_json"]))
    return get_session(session_id)


def create_direct(payload: DirectIn) -> SessionOut:
    session_id = uuid.uuid4().hex
    slots = payload.slots.as_public()
    title = (payload.title or slots["objectName"]).strip()[:120] or DEFAULT_TITLE
    created = _now()
    with connection() as con:
        con.execute(
            """
            INSERT INTO sessions (
                id, title, created_at, status, question_index, slots_json,
                parameters_json, suggestions_json, narrative_json, model_warning
            ) VALUES (?, ?, ?, 'ready', ?, ?, '[]', '{}', '{}', '')
            """,
            (
                session_id,
                title,
                created,
                len(QUESTIONS),
                json.dumps(slots, ensure_ascii=False),
            ),
        )
        _add_message(con, session_id, "assistant", "Документ собран из переданных ответов.", created)
    if payload.source_text.strip():
        _append_source(session_id, "text.txt", payload.source_text)
        with connection() as con:
            con.execute(
                """
                INSERT INTO documents (session_id, filename, char_count, ocr_pages, warnings_json)
                VALUES (?, 'text.txt', ?, 0, '[]')
                """,
                (session_id, len(payload.source_text)),
            )
            _refresh_parameters(con, session_id)
    _write_document(session_id, slots)
    return get_session(session_id)


def document_path(session_id: str) -> Path:
    session = get_session(session_id)
    if not session.has_document:
        raise SessionError("Документ ещё не собран")
    with connection() as con:
        row = _row(con, session_id)
    path = Path(row["docx_path"])
    if not path.is_file():
        raise SessionError("Файл документа не найден")
    return path


def session_dir(session_id: str) -> Path:
    return data_dir() / "sessions" / session_id


def _write_document(session_id: str, slots: dict[str, str]) -> None:
    with connection() as con:
        row = _row(con, session_id)
        parameters = json.loads(row["parameters_json"])
        stored = json.loads(row["narrative_json"] or "{}")
        warning = row["model_warning"] or ""
    narrative = stored if _narrative_ready(stored) else fallback_narrative(slots, parameters)
    if not _narrative_ready(stored):
        try:
            narrative = polish(slots, parameters, _source_text(session_id)[:3000])
            warning = ""
        except LLMError as exc:
            warning = str(exc) or MODEL_UNAVAILABLE
    target = session_dir(session_id) / "tz.docx"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(build_docx(slots, narrative))
    with connection() as con:
        con.execute(
            """
            UPDATE sessions
            SET status = 'generated', narrative_json = ?, model_warning = ?, docx_path = ?
            WHERE id = ?
            """,
            (
                json.dumps(narrative, ensure_ascii=False),
                warning,
                str(target),
                session_id,
            ),
        )


def _load(con, session_id: str) -> SessionOut:
    row = _row(con, session_id)
    messages = con.execute(
        "SELECT role, body, created_at FROM messages WHERE session_id = ? ORDER BY id",
        (session_id,),
    ).fetchall()
    files = con.execute(
        """
        SELECT filename, char_count, ocr_pages, warnings_json
        FROM documents WHERE session_id = ? ORDER BY id
        """,
        (session_id,),
    ).fetchall()
    parameters = json.loads(row["parameters_json"])
    index = row["question_index"]
    current = None
    if row["status"] == "interview":
        spoken = [item["body"] for item in messages if item["role"] == "assistant"]
        current = spoken[-1] if spoken else prompt_for(index, parameters)
    return SessionOut.model_validate(
        {
            "id": row["id"],
            "title": row["title"],
            "createdAt": row["created_at"],
            "status": row["status"],
            "questionIndex": index,
            "questionCount": len(QUESTIONS),
            "currentQuestion": current,
            "slots": json.loads(row["slots_json"]),
            "parameters": [ParameterOut.model_validate(item) for item in parameters],
            "suggestions": Suggestions.model_validate(json.loads(row["suggestions_json"]) or {}),
            "messages": [
                MessageOut.model_validate(
                    {"role": item["role"], "text": item["body"], "createdAt": item["created_at"]}
                )
                for item in messages
            ],
            "files": [
                FileInfo.model_validate(
                    {
                        "filename": item["filename"],
                        "charCount": item["char_count"],
                        "ocrPages": item["ocr_pages"],
                        "warnings": json.loads(item["warnings_json"]),
                    }
                )
                for item in files
            ],
            "excerpt": _source_text(session_id)[:400].strip(),
            "hasDocument": _file_ready(row["docx_path"]),
            "modelWarning": row["model_warning"] or None,
            "activeAgent": (row["active_agent"] if "active_agent" in row.keys() else "") or None,  # noqa: SIM118
        }
    )


def _row(con, session_id: str):
    row = con.execute("SELECT * FROM sessions WHERE id = ?", (session_id,)).fetchone()
    if row is None:
        raise SessionNotFound()
    return row


def _add_message(con, session_id: str, role: str, body: str, created: str) -> None:
    con.execute(
        "INSERT INTO messages (session_id, role, body, created_at) VALUES (?, ?, ?, ?)",
        (session_id, role, body, created),
    )


def _append_source(session_id: str, filename: str, text: str) -> None:
    path = session_dir(session_id) / "source.txt"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(f"===== {filename} =====\n{text.strip()}\n\n")


def _refresh_parameters(con, session_id: str) -> None:
    parameters = extract_parameters(_source_text(session_id))
    con.execute(
        "UPDATE sessions SET parameters_json = ? WHERE id = ?",
        (json.dumps(parameters, ensure_ascii=False), session_id),
    )


def _source_text(session_id: str) -> str:
    path = session_dir(session_id) / "source.txt"
    if not path.is_file():
        return ""
    return path.read_text(encoding="utf-8")


def _unique_path(directory: Path, filename: str) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    candidate = directory / filename
    if not candidate.exists():
        return candidate
    stem, suffix = candidate.stem, candidate.suffix
    for number in range(2, 50):
        alt = directory / f"{stem}-{number}{suffix}"
        if not alt.exists():
            return alt
    raise SessionError("Слишком много файлов с одним именем")


def _safe_name(filename: str) -> str:
    base = Path(filename or "file").name
    cleaned = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", base).strip(" .")
    return (cleaned or "file")[:120]


def _require_id(session_id: str) -> None:
    if not re.fullmatch(r"[0-9a-f]{32}", session_id or ""):
        raise SessionNotFound()


def _narrative_ready(payload: dict) -> bool:
    return all(isinstance(payload.get(key), str) and payload[key].strip() for key in NARRATIVE_KEYS)


def _file_ready(path: str | None) -> bool:
    return bool(path) and Path(path).is_file()


def _now() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")
