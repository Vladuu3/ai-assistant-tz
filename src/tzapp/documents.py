import io

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Cm, Pt, RGBColor

NARRATIVE_KEYS = (
    "current_state",
    "manual_operations",
    "parameters_block",
    "proposed_solution",
    "boundaries",
    "safety_and_people",
)


def fallback_narrative(slots: dict[str, str], parameters: list[dict]) -> dict[str, str]:
    listed = "\n".join(f"— {item['raw']}" for item in parameters) or "Из документов не извлечены."
    notes = slots.get("parametersNotes", "").strip()
    block = listed if not notes else f"{listed}\n{notes}"
    return {
        "current_state": slots.get("asIs", "").strip() or "Не указано",
        "manual_operations": slots.get("bottlenecks", "").strip() or "Не указано",
        "parameters_block": block,
        "proposed_solution": slots.get("changes", "").strip() or "Не указано",
        "boundaries": slots.get("boundaries", "").strip() or "Не указано",
        "safety_and_people": slots.get("safetyAndPeople", "").strip() or "Не указано",
    }


def build_docx(slots: dict[str, str], narrative: dict[str, str]) -> bytes:
    document = Document()
    section = document.sections[0]
    section.top_margin = Cm(1.8)
    section.bottom_margin = Cm(1.8)
    section.left_margin = Cm(2.2)
    section.right_margin = Cm(2)
    normal = document.styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(12)

    title = document.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = title.add_run("ЗАДАНИЕ НА ПРОЕКТИРОВАНИЕ")
    run.bold = True
    run.font.size = Pt(16)
    run.font.color.rgb = RGBColor(0x1C, 0x24, 0x30)

    subtitle = document.add_paragraph()
    subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
    subtitle.add_run(slots.get("objectName") or "Объект не указан")

    fields = (
        ("Наименование производства, цеха", slots.get("shop", "")),
        ("Наименование объекта проектирования", slots.get("objectName", "")),
        ("Основание для проектирования", slots.get("basis", "")),
        ("Цель и особые требования", slots.get("goal", "")),
        ("Существующее положение", narrative["current_state"]),
        ("Выявленные ручные операции и узкие места", narrative["manual_operations"]),
        ("Режимные параметры", narrative["parameters_block"]),
        ("Краткое описание предлагаемого решения", narrative["proposed_solution"]),
        ("Границы изменений", narrative["boundaries"]),
        ("Безопасность, компетенции и срок", narrative["safety_and_people"]),
    )
    for label, value in fields:
        heading = document.add_paragraph()
        heading_run = heading.add_run(label)
        heading_run.bold = True
        heading_run.font.size = Pt(12)
        document.add_paragraph((value or "").strip() or "Не указано")

    note = document.add_paragraph(
        "Черновик собран из ответов технолога и текста документов. "
        "Представителя подразделения и подпись заполняет заказчик после проверки."
    )
    if note.runs:
        note.runs[0].italic = True

    footer = section.footer.paragraphs[0]
    footer.text = "Черновик предпроектного задания"

    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()
