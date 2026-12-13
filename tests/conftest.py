import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("TZ_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("SKIP_LLM", "1")
    from src.tzapp.api import create_app

    with TestClient(create_app()) as test_client:
        yield test_client
