from src.tzapp.parameters import extract_parameters


def kinds(text: str) -> set[str]:
    return {item["kind"] for item in extract_parameters(text)}


def test_extracts_temperature_pressure_and_time():
    text = "Нагрев до 90 °C, пауза 40 мин, давление газа 500 кгс/м²."
    found = kinds(text)
    assert found == {"temperature", "pressure", "time"}


def test_extracts_cyrillic_degree_bar_and_hours():
    text = "Держать 50 °С не дольше 1 ч при 2 бар."
    found = kinds(text)
    assert found == {"temperature", "pressure", "time"}


def test_ignores_years_and_headcount():
    text = "Срок 2026-2027, занято 4 человека, IRR 30%."
    assert extract_parameters(text) == []


def test_keeps_short_context():
    text = "В секции температура 60 °C после выхода теплоносителя."
    found = extract_parameters(text)
    assert found[0]["context"]
    assert "60 °C" in found[0]["raw"]
