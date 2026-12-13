"""Run all three demo scenarios end to end.

Uses the deterministic mock LLM provider, so the script works without Ollama.
Generated DOCX files are copied to ``data/demo/<case>.docx``.
"""

from __future__ import annotations

import io
import os
import shutil
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUTPUT_DIR = ROOT / "data" / "demo"

tmp_dir = Path(tempfile.mkdtemp(prefix="tz-simulation-"))
os.environ["DATABASE_URL"] = f"sqlite:///{(tmp_dir / 'demo.db').as_posix()}"
os.environ["STORAGE_DIR"] = str(tmp_dir / "storage")
os.environ["LLM_PROVIDER"] = "mock"
os.environ["LOG_LEVEL"] = "WARNING"

from docx import Document as new_document  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from src.main import app  # noqa: E402
from src.services.samples import SAMPLES  # noqa: E402

REQUIRED_SECTIONS = [
    "1. Общие сведения",
    "2. Назначение и цели создания системы",
    "3. Характеристика объекта автоматизации",
    "4. Требования к системе",
    "5. Состав и содержание работ по созданию системы",
    "6. Порядок контроля и приёмки системы",
    "7. Требования к подготовке объекта автоматизации",
    "8. Требования к документированию",
    "9. Источники разработки",
    "Приложение А. Описание текущего состояния (AS-IS)",
    "Приложение Б. Целевое состояние (TO-BE) и ручные операции",
    "Приложение В. Рекомендуемые специалисты",
    "Приложение Г. Трассируемость исходных данных",
]


def run_case(client: TestClient, key: str) -> dict[str, object]:
    project = client.post("/api/v1/projects/demo", params={"case": key})
    project.raise_for_status()
    project_data = project.json()

    session = client.post(f"/api/v1/projects/{project_data['id']}/sessions")
    session.raise_for_status()
    session_data = session.json()
    assert session_data["status"] == "ready", session_data["status"]
    assert session_data["progress"]["percent"] == 100, session_data["progress"]

    structure = client.post(f"/api/v1/sessions/{session_data['id']}/structure")
    structure.raise_for_status()
    structure_data = structure.json()
    assert structure_data["asIs"]["steps"], "AS-IS must contain steps"
    assert structure_data["toBe"]["changes"], "TO-BE must contain changes"

    generated = client.post(f"/api/v1/sessions/{session_data['id']}/generate")
    generated.raise_for_status()
    tz = generated.json()

    download = client.get(tz["downloadUrl"])
    download.raise_for_status()

    document = new_document(io.BytesIO(download.content))
    text = "\n".join(paragraph.text for paragraph in document.paragraphs)
    missing = [section for section in REQUIRED_SECTIONS if section not in text]
    assert not missing, f"missing sections: {missing}"

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    output_path = OUTPUT_DIR / f"{key}.docx"
    source = (
        tmp_dir
        / "storage"
        / "tz"
        / f"session_{session_data['id']}"
        / tz["filename"]
    )
    shutil.copyfile(source, output_path)

    return {
        "case": key,
        "title": SAMPLES[key].title,
        "project_id": project_data["id"],
        "session_id": session_data["id"],
        "as_is_steps": len(structure_data["asIs"]["steps"]),
        "to_be_changes": len(structure_data["toBe"]["changes"]),
        "tz_version": tz["version"],
        "docx_kb": round(len(download.content) / 1024, 1),
        "output": str(output_path.relative_to(ROOT)),
    }


def main() -> None:
    results: list[dict[str, object]] = []
    with TestClient(app) as client:
        for key in SAMPLES:
            results.append(run_case(client, key))

    print("\nСмоделированные кейсы (mock LLM, без Ollama):\n")
    for result in results:
        print(
            f"- {result['case']}: {result['title']}\n"
            f"  проект #{result['project_id']}, диалог #{result['session_id']}, "
            f"AS-IS шагов: {result['as_is_steps']}, TO-BE изменений: {result['to_be_changes']}\n"
            f"  DOCX v{result['tz_version']}: {result['docx_kb']} КБ, файл: {result['output']}"
        )
    print(f"\nВсе {len(results)} кейса успешно сгенерированы. Временная БД: {tmp_dir}")
    shutil.rmtree(tmp_dir, ignore_errors=True)


if __name__ == "__main__":
    main()
