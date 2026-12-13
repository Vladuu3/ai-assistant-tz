from contextlib import asynccontextmanager

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

from .agents import (
    run_classifier,
    run_detective,
    run_document_chain,
    run_documentalist,
    run_facilitator,
    run_minimizer,
    run_parser,
    run_structurer,
    run_translator,
)
from .config import MAX_UPLOAD_BYTES
from .db import init_db
from .schemas import (
    DirectIn,
    FacilitateIn,
    HealthOut,
    MessageIn,
    ParseIn,
    SessionCreate,
    SessionIdIn,
    SessionOut,
    SessionSummary,
)
from .service import (
    SessionError,
    SessionNotFound,
    add_file,
    analyze,
    create_direct,
    create_session,
    delete_session,
    document_path,
    get_session,
    health_flags,
    list_sessions,
)

REQUIRED_FILE = File(...)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


def create_app() -> FastAPI:
    app = FastAPI(title="Ассистент задания на проектирование", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/api/health", response_model=HealthOut)
    def health():
        return HealthOut.model_validate(health_flags())

    @app.get("/api/sessions", response_model=list[SessionSummary])
    def sessions():
        return list_sessions()

    @app.post("/api/sessions", response_model=SessionOut, status_code=201)
    def open_session(payload: SessionCreate):
        return create_session(payload.title)

    @app.post("/api/sessions/direct", response_model=SessionOut, status_code=201)
    def direct(payload: DirectIn):
        return _run(lambda: create_direct(payload))

    @app.get("/api/sessions/{session_id}", response_model=SessionOut)
    def read_session(session_id: str):
        return _run(lambda: get_session(session_id))

    @app.delete("/api/sessions/{session_id}", status_code=204)
    def remove_session(session_id: str):
        _run(lambda: delete_session(session_id))

    @app.post("/api/sessions/{session_id}/files", response_model=SessionOut)
    async def upload(session_id: str, file: UploadFile = REQUIRED_FILE):
        raw = await file.read()
        if len(raw) > MAX_UPLOAD_BYTES:
            raise HTTPException(413, "Файл больше 20 МБ")
        return _run(lambda: add_file(session_id, file.filename or "file", raw))

    @app.post("/api/sessions/{session_id}/analyze", response_model=SessionOut)
    def analyze_session(session_id: str):
        return _run(lambda: analyze(session_id))

    @app.post("/api/agents/parse", response_model=SessionOut)
    def agent_parse(payload: ParseIn):
        return _run(lambda: run_parser(payload.session_id, payload.filename, payload.content_base64))

    @app.post("/api/agents/detective", response_model=SessionOut)
    def agent_detective(payload: SessionIdIn):
        return _run(lambda: run_detective(payload.session_id))

    @app.post("/api/agents/classify", response_model=SessionOut)
    def agent_classify(payload: SessionIdIn):
        return _run(lambda: run_classifier(payload.session_id))

    @app.post("/api/agents/facilitate", response_model=SessionOut)
    def agent_facilitate(payload: FacilitateIn):
        return _run(lambda: run_facilitator(payload.session_id, payload.answer))

    @app.post("/api/agents/structure", response_model=SessionOut)
    def agent_structure(payload: SessionIdIn):
        return _run(lambda: run_structurer(payload.session_id))

    @app.post("/api/agents/minimize", response_model=SessionOut)
    def agent_minimize(payload: SessionIdIn):
        return _run(lambda: run_minimizer(payload.session_id))

    @app.post("/api/agents/translate", response_model=SessionOut)
    def agent_translate(payload: SessionIdIn):
        return _run(lambda: run_translator(payload.session_id))

    @app.post("/api/agents/document", response_model=SessionOut)
    def agent_document(payload: SessionIdIn):
        return _run(lambda: run_documentalist(payload.session_id))

    @app.post("/api/sessions/{session_id}/messages", response_model=SessionOut)
    def answer(session_id: str, payload: MessageIn):
        return _run(lambda: run_facilitator(session_id, payload.text))

    @app.post("/api/sessions/{session_id}/generate", response_model=SessionOut)
    def build(session_id: str):
        return _run(lambda: run_document_chain(session_id))

    @app.get("/api/sessions/{session_id}/document")
    def download(session_id: str):
        path = _run(lambda: document_path(session_id))
        return FileResponse(
            path,
            media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            filename="Задание на проектирование.docx",
        )

    return app


def _run(action):
    try:
        return action()
    except SessionNotFound:
        raise HTTPException(404, "Сессия не найдена") from None
    except SessionError as exc:
        raise HTTPException(400, str(exc)) from None


app = create_app()
