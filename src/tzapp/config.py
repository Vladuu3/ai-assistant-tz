import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MAX_UPLOAD_BYTES = 20 * 1024 * 1024


def data_dir() -> Path:
    raw = os.environ.get("TZ_DATA_DIR")
    path = Path(raw) if raw else ROOT / "data"
    path.mkdir(parents=True, exist_ok=True)
    return path


def db_path() -> Path:
    return data_dir() / "tz.sqlite3"


def ollama_url() -> str:
    return os.environ.get("OLLAMA_URL", "http://localhost:11434").rstrip("/")


def ollama_model() -> str:
    return os.environ.get("OLLAMA_MODEL", "qwen3:4b")


def llm_enabled() -> bool:
    return os.environ.get("SKIP_LLM", "").lower() not in {"1", "true", "yes"}


def llm_timeout() -> float:
    return float(os.environ.get("LLM_TIMEOUT", "90"))
