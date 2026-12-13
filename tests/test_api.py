import base64
import io

from docx import Document

ANSWERS = [
    "Участок фасовки",
    "Линия укупорки",
    "Инициатива цеха",
    "Убрать ручное взвешивание",
    "Оператор взвешивает мешки на напольных весах",
    "Очередь в конце смены",
    "70 °C подтверждаю",
    "Перенести контроль веса в линию",
    "Рецептуру не менять",
    "Нужен инженер КИПиА, срок квартал",
]


def test_health(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["ok"] is True
    assert body["model"] == "qwen3:4b"
    assert body["ollama"] is False


def test_interview_builds_docx(client):
    created = client.post("/api/sessions", json={}).json()
    session_id = created["id"]
    assert created["questionCount"] == 10
    assert created["status"] == "interview"

    current = created
    for answer in ANSWERS:
        response = client.post(f"/api/sessions/{session_id}/messages", json={"text": answer})
        assert response.status_code == 200
        current = response.json()

    assert current["status"] == "ready"
    assert current["title"] == "Линия укупорки"
    generated = client.post(f"/api/sessions/{session_id}/generate")
    assert generated.status_code == 200
    assert generated.json()["hasDocument"] is True

    document = client.get(f"/api/sessions/{session_id}/document")
    assert document.status_code == 200
    text = "\n".join(paragraph.text for paragraph in Document(io.BytesIO(document.content)).paragraphs)
    assert "ЗАДАНИЕ НА ПРОЕКТИРОВАНИЕ" in text
    assert "Убрать ручное взвешивание" in text
    assert "Линия укупорки" in text


def test_upload_txt_extracts_parameters(client):
    session_id = client.post("/api/sessions", json={}).json()["id"]
    response = client.post(
        f"/api/sessions/{session_id}/files",
        files={"file": ("note.txt", "Температура 80 °C в течение 15 мин.".encode(), "text/plain")},
    )
    assert response.status_code == 200
    body = response.json()
    assert {item["kind"] for item in body["parameters"]} == {"temperature", "time"}
    assert body["files"][0]["charCount"] > 0


def test_rejects_unknown_extension_and_blank_answer(client):
    session_id = client.post("/api/sessions", json={}).json()["id"]
    rejected = client.post(
        f"/api/sessions/{session_id}/files",
        files={"file": ("sheet.xlsx", b"abc", "application/octet-stream")},
    )
    assert rejected.status_code == 400
    blank = client.post(f"/api/sessions/{session_id}/messages", json={"text": "   "})
    assert blank.status_code == 400


def test_direct_endpoint_for_n8n(client):
    response = client.post(
        "/api/sessions/direct",
        json={
            "title": "Фасовка",
            "sourceText": "Температура мойки 70 °C, цикл 12 мин.",
            "slots": {
                "shop": "Участок фасовки",
                "objectName": "Линия укупорки",
                "basis": "Инициатива цеха",
                "goal": "Убрать ручное взвешивание",
                "asIs": "Оператор взвешивает мешки",
                "bottlenecks": "Очередь в конце смены",
                "parametersNotes": "70 °C подтверждаю",
                "changes": "Перенести контроль веса в линию",
                "boundaries": "Рецептуру не менять",
                "safetyAndPeople": "Инженер КИПиА, срок квартал",
            },
        },
    )
    assert response.status_code == 201
    body = response.json()
    assert body["hasDocument"] is True
    assert {item["kind"] for item in body["parameters"]} >= {"temperature", "time"}


def test_parser_and_detective_mark_the_active_agent(client):
    session_id = client.post("/api/sessions", json={}).json()["id"]
    parsed = client.post(
        "/api/agents/parse",
        json={
            "sessionId": session_id,
            "filename": "note.txt",
            "contentBase64": base64.b64encode("Температура 80 °C".encode()).decode(),
        },
    )
    assert parsed.status_code == 200
    assert parsed.json()["activeAgent"] == "parser"
    detective = client.post("/api/agents/detective", json={"sessionId": session_id})
    assert detective.status_code == 200
    assert detective.json()["activeAgent"] == "detective"


def test_archive_and_delete(client):
    session_id = client.post("/api/sessions", json={"title": "Черновик"}).json()["id"]
    listing = client.get("/api/sessions")
    assert listing.status_code == 200
    assert listing.json()[0]["id"] == session_id
    assert client.delete(f"/api/sessions/{session_id}").status_code == 204
    assert client.get(f"/api/sessions/{session_id}").status_code == 404
