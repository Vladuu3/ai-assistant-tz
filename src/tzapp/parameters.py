import re

TEMPERATURE_RE = re.compile(
    r"-?\d+(?:[.,]\d+)?\s*(?:°\s*[CСcс]|℃)",
)
PRESSURE_RE = re.compile(
    r"\d+(?:[.,]\d+)?\s*(?:кгс\s*/\s*(?:см|м)\s*[²2]|[Мм]Па|[Кк]Па|бар|атм)(?!\w)",
    re.IGNORECASE,
)
TIME_RE = re.compile(
    r"\b\d+(?:[.,]\d+)?\s*(?:минут[аы]?|мин\.?|часов|часа|час|секунд[аы]?|сек\.?|ч)\b",
    re.IGNORECASE,
)


def extract_parameters(text: str) -> list[dict]:
    found: list[dict] = []
    seen: set[tuple[str, str]] = set()
    patterns = (
        ("temperature", TEMPERATURE_RE),
        ("pressure", PRESSURE_RE),
        ("time", TIME_RE),
    )
    for kind, pattern in patterns:
        for match in pattern.finditer(text):
            raw = " ".join(match.group(0).split())
            key = (kind, raw.lower().replace(" ", ""))
            if key in seen:
                continue
            seen.add(key)
            start = max(0, match.start() - 60)
            end = min(len(text), match.end() + 60)
            context = " ".join(text[start:end].split())
            found.append({"kind": kind, "raw": raw, "context": context})
    return found
