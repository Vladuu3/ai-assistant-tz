import json
import re

import requests

from .config import llm_enabled, llm_timeout, ollama_model, ollama_url
from .documents import NARRATIVE_KEYS

MODEL_UNAVAILABLE = "Модель сейчас недоступна. Документ собран из ответов диалога."


class LLMError(RuntimeError):
    pass


def ollama_reachable() -> bool:
    if not llm_enabled():
        return False
    try:
        response = requests.get(f"{ollama_url()}/api/tags", timeout=1.5)
        return response.ok
    except requests.RequestException:
        return False


def suggest_from_text(excerpt: str) -> dict:
    if not excerpt.strip():
        return {"summary": "", "manualOperations": []}
    data = _complete_json(
        "Извлеки из производственного текста только то, что в нём есть. "
        "Верни JSON с ключами summary (строка) и manualOperations (массив коротких строк). "
        "Не добавляй фамилии, телефоны и марки оборудования, которых нет в тексте. "
        "Если фактов нет, верни пустую строку и пустой массив.",
        excerpt[:3000],
    )
    operations = data.get("manualOperations") or data.get("manual_operations") or []
    if not isinstance(operations, list):
        operations = []
    cleaned = []
    for item in operations[:8]:
        if isinstance(item, str) and item.strip():
            cleaned.append(item.strip()[:300])
    summary = data.get("summary") if isinstance(data.get("summary"), str) else ""
    return {"summary": summary.strip()[:2000], "manualOperations": cleaned}


def polish(slots: dict[str, str], parameters: list[dict], excerpt: str) -> dict[str, str]:
    parameter_lines = "\n".join(f"- {item['raw']}" for item in parameters) or "нет"
    answers = "\n".join(f"{key}: {value}" for key, value in slots.items())
    data = _complete_json(
        "Ты редактор предпроектных заданий на русском языке. "
        "Пиши официально и коротко, только по фактам из ответов и фрагмента. "
        "Не добавляй марки оборудования, фамилии и телефоны, которых нет во входе. "
        "Верни JSON с непустыми строками по ключам: "
        + ", ".join(NARRATIVE_KEYS)
        + ".",
        f"Ответы:\n{answers}\n\nПараметры:\n{parameter_lines}\n\nФрагмент:\n{excerpt[:3000]}",
    )
    narrative = {key: data.get(key) for key in NARRATIVE_KEYS}
    if any(not isinstance(value, str) or not value.strip() for value in narrative.values()):
        raise LLMError("Модель вернула неполный текст")
    return {key: str(value).strip() for key, value in narrative.items()}


def complete_json(system: str, user: str) -> dict:
    return _complete_json(system, user)


def _complete_json(system: str, user: str) -> dict:
    if not llm_enabled():
        raise LLMError(MODEL_UNAVAILABLE)
    payload = {
        "model": ollama_model(),
        "stream": False,
        "think": False,
        "format": "json",
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "options": {"temperature": 0.2, "num_ctx": 4096},
    }
    try:
        response = requests.post(
            f"{ollama_url()}/api/chat",
            json=payload,
            timeout=llm_timeout(),
        )
        response.raise_for_status()
        message = response.json().get("message") or {}
        content = message.get("content")
        if content is None:
            content = message.get("thinking") or ""
        if not isinstance(content, str):
            content = json.dumps(content, ensure_ascii=False)
    except (requests.RequestException, KeyError, ValueError, TypeError) as exc:
        raise LLMError(MODEL_UNAVAILABLE) from exc
    try:
        parsed = _parse_json(content)
    except (json.JSONDecodeError, TypeError, ValueError) as exc:
        raise LLMError(MODEL_UNAVAILABLE) from exc
    if not isinstance(parsed, dict):
        raise LLMError(MODEL_UNAVAILABLE)
    return parsed


def _parse_json(content: str):
    text = re.sub(r"<think>.*?</think>", "", content, flags=re.DOTALL).strip()
    fenced = re.search(r"```(?:json)?\s*(.*?)```", text, flags=re.DOTALL | re.IGNORECASE)
    if fenced:
        text = fenced.group(1).strip()
    return json.loads(text)
