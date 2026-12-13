from __future__ import annotations

import io
from pathlib import Path

from fastapi.testclient import TestClient
from src.config import get_settings

API = "/api/v1"


def test_demo_cases_are_listed(client: TestClient) -> None:
    response = client.get(f"{API}/projects/demo")
    assert response.status_code == 200
    assert set(response.json()) == {"assembly", "bakery", "galvanic"}


def test_upload_txt_document(client: TestClient, project: dict[str, object]) -> None:
    project_id = project["id"]
    response = client.post(
        f"{API}/projects/{project_id}/documents",
        files={
            "files": (
                "tehkarta.txt",
                "Процесс: сборка. Оборудование: паяльная станция.".encode("cp1251"),
                "text/plain",
            )
        },
    )

    assert response.status_code == 201, response.text
    documents = response.json()
    assert documents[0]["filename"] == "tehkarta.txt"
    assert documents[0]["charCount"] > 0

    detail = client.get(f"{API}/projects/{project_id}").json()
    assert detail["documentCount"] == 1


def test_duplicate_upload_is_idempotent(
    client: TestClient, project: dict[str, object]
) -> None:
    project_id = project["id"]
    content = "Процесс: контроль качества.".encode()
    first = client.post(
        f"{API}/projects/{project_id}/documents",
        files={"files": ("process.txt", content, "text/plain")},
    )
    second = client.post(
        f"{API}/projects/{project_id}/documents",
        files={"files": ("process-copy.txt", content, "text/plain")},
    )

    assert first.status_code == 201
    assert second.status_code == 201
    assert first.json()[0]["id"] == second.json()[0]["id"]
    assert client.get(f"{API}/projects/{project_id}").json()["documentCount"] == 1


def test_unsupported_upload_is_rejected(client: TestClient, project: dict[str, object]) -> None:
    response = client.post(
        f"{API}/projects/{project['id']}/documents",
        files={"files": ("malware.exe", b"MZ", "application/octet-stream")},
    )

    assert response.status_code == 400
    assert "не поддерживается" in response.json()["detail"].lower()


def test_full_gost_workflow_with_mock_llm(client: TestClient) -> None:
    created = client.post(
        f"{API}/projects/demo",
        params={"case": "assembly"},
    )
    assert created.status_code == 201, created.text
    project_id = created.json()["id"]

    session_response = client.post(f"{API}/projects/{project_id}/sessions")
    assert session_response.status_code == 201, session_response.text
    session = session_response.json()
    session_id = session["id"]

    # The mock provider extracts all required fields from the demo document.
    assert session["status"] == "ready"
    assert session["progress"]["percent"] == 100
    assert any("Из документов удалось извлечь" in item["content"] for item in session["messages"])

    structure_response = client.post(f"{API}/sessions/{session_id}/structure")
    assert structure_response.status_code == 200, structure_response.text
    structure = structure_response.json()
    assert len(structure["asIs"]["steps"]) == 3
    assert structure["toBe"]["automatedFunctions"]

    generate = client.post(f"{API}/sessions/{session_id}/generate")
    assert generate.status_code == 201, generate.text
    document = generate.json()
    assert document["version"] == 1
    assert document["filename"].endswith(".docx")

    download = client.get(document["downloadUrl"])
    assert download.status_code == 200
    assert download.content[:2] == b"PK"
    assert len(download.content) > 10_000

    generated_session = client.get(f"{API}/sessions/{session_id}").json()
    assert generated_session["status"] == "generated"
    assert len(generated_session["tzDocuments"]) == 1

    blocked = client.post(
        f"{API}/sessions/{session_id}/messages",
        json={"content": "Ещё правка"},
    )
    assert blocked.status_code == 409


def test_collecting_dialogue_fills_fields_and_generates_second_version(
    client: TestClient, project: dict[str, object]
) -> None:
    project_id = project["id"]
    session = client.post(f"{API}/projects/{project_id}/sessions").json()
    session_id = session["id"]
    assert session["status"] == "collecting"
    assert session["currentQuestion"]

    # The project has no documents, so all ten questions must be answered or skipped.
    for _ in range(10):
        response = client.post(
            f"{API}/sessions/{session_id}/messages",
            json={"content": "Не знаю"},
        )
        assert response.status_code == 200, response.text
        session = response.json()["session"]

    assert session["progress"]["percent"] == 100

    confirm = client.post(
        f"{API}/sessions/{session_id}/messages",
        json={"content": "Готово"},
    )
    assert confirm.status_code == 200
    assert confirm.json()["session"]["status"] == "ready"

    structure = client.post(f"{API}/sessions/{session_id}/structure")
    assert structure.status_code == 200, structure.text
    assert structure.json()["openQuestions"]

    first = client.post(f"{API}/sessions/{session_id}/generate")
    second = client.post(f"{API}/sessions/{session_id}/generate")
    assert first.status_code == 201
    assert second.status_code == 201
    assert second.json()["version"] == 2

    listing = client.get(f"{API}/sessions/{session_id}/tz")
    assert [item["version"] for item in listing.json()] == [1, 2]


def test_generate_requires_structure(client: TestClient, project: dict[str, object]) -> None:
    session = client.post(f"{API}/projects/{project['id']}/sessions").json()

    response = client.post(f"{API}/sessions/{session['id']}/generate")

    assert response.status_code == 409
    assert "структуру" in response.json()["detail"].lower()


def test_missing_project_returns_404(client: TestClient) -> None:
    assert client.get(f"{API}/projects/999999").status_code == 404
    assert client.get(f"{API}/sessions/999999").status_code == 404


def test_health(client: TestClient) -> None:
    response = client.get(f"{API}/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["llmProvider"] == "mock"


def test_delete_session_unblocks_new_dialogue(
    client: TestClient, project: dict[str, object]
) -> None:
    project_id = project["id"]
    session = client.post(f"{API}/projects/{project_id}/sessions").json()
    session_id = session["id"]

    blocked = client.post(f"{API}/projects/{project_id}/sessions")
    assert blocked.status_code == 409

    session_dir = Path(get_settings().storage_dir) / "tz" / f"session_{session_id}"
    session_dir.mkdir(parents=True, exist_ok=True)
    (session_dir / "tz.docx").write_bytes(b"PK")

    deleted = client.delete(f"{API}/sessions/{session_id}")
    assert deleted.status_code == 204
    assert client.get(f"{API}/sessions/{session_id}").status_code == 404
    assert not session_dir.exists()

    recreated = client.post(f"{API}/projects/{project_id}/sessions")
    assert recreated.status_code == 201


def test_docx_contains_gost_sections(client: TestClient) -> None:
    from docx import Document as new_document

    project = client.post(f"{API}/projects/demo", params={"case": "galvanic"}).json()
    session = client.post(f"{API}/projects/{project['id']}/sessions").json()
    client.post(f"{API}/sessions/{session['id']}/structure")
    generated = client.post(f"{API}/sessions/{session['id']}/generate").json()

    download = client.get(generated["downloadUrl"])
    document = new_document(io.BytesIO(download.content))
    text = "\n".join(paragraph.text for paragraph in document.paragraphs)

    assert "attachment" in download.headers["content-disposition"]
    assert ".docx" in download.headers["content-disposition"]
    assert "ТЕХНИЧЕСКОЕ ЗАДАНИЕ" in text
    assert "1. Общие сведения" in text
    assert "4. Требования к системе" in text
    assert "Приложение А. Описание текущего состояния (AS-IS)" in text
    assert "Приложение Г. Трассируемость исходных данных" in text
    assert len(document.tables) >= 4
