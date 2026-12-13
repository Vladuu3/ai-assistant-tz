from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path
from typing import Any

from docx import Document as new_document
from docx.document import Document as DocxDocument
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt

from ..config import get_settings
from ..models import Project
from ..models import Session as DialogueSession
from .dialogue import FIELDS, _entry

settings = get_settings()

FONT_NAME = "Times New Roman"
BODY_SIZE = Pt(14)
TABLE_SIZE = Pt(10)


def _as_dict(structure: Any) -> dict[str, Any]:
    if structure is None:
        return {}
    if hasattr(structure, "model_dump"):
        return structure.model_dump()
    if isinstance(structure, dict):
        return structure
    return {}


def _get(data: dict[str, Any], *path: str, default: Any = "") -> Any:
    current: Any = data
    for key in path:
        if not isinstance(current, dict) or key not in current:
            return default
        current = current[key]
    return current if current is not None else default


def _text(value: Any, default: str = "не указано") -> str:
    if isinstance(value, list):
        items = [str(item).strip() for item in value if str(item).strip()]
        return "; ".join(items) if items else default
    text = str(value).strip() if value is not None else ""
    return text or default


def _slug(value: str) -> str:
    value = value.lower().replace("ё", "е")
    value = re.sub(r"[^a-zа-я0-9]+", "_", value)
    return value.strip("_")[:40] or "project"


def _set_run(run: Any, *, size: Any = BODY_SIZE, bold: bool = False) -> None:
    run.font.name = FONT_NAME
    run.font.size = size
    run.bold = bold
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.get_or_add_rFonts()
    rfonts.set(qn("w:eastAsia"), FONT_NAME)


def _setup_document(doc: DocxDocument) -> None:
    section = doc.sections[0]
    section.page_width = Cm(21)
    section.page_height = Cm(29.7)
    section.top_margin = Cm(2)
    section.bottom_margin = Cm(2)
    section.left_margin = Cm(2.5)
    section.right_margin = Cm(1.5)
    section.different_first_page_header_footer = True

    normal = doc.styles["Normal"]
    normal.font.name = FONT_NAME
    normal.font.size = BODY_SIZE
    normal.paragraph_format.line_spacing = 1.5
    normal.paragraph_format.space_after = Pt(0)
    normal.paragraph_format.first_line_indent = Cm(1.25)
    normal.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    rpr = normal.element.get_or_add_rPr()
    rfonts = rpr.get_or_add_rFonts()
    rfonts.set(qn("w:eastAsia"), FONT_NAME)

    _add_page_number(section.footer.paragraphs[0])


def _add_page_number(paragraph: Any) -> None:
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    paragraph.paragraph_format.first_line_indent = Cm(0)
    run = paragraph.add_run()
    _set_run(run, size=Pt(10))
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    instruction = OxmlElement("w:instrText")
    instruction.set(qn("xml:space"), "preserve")
    instruction.text = "PAGE"
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    run._r.append(begin)
    run._r.append(instruction)
    run._r.append(end)


def _paragraph(
    doc: DocxDocument,
    text: str,
    *,
    bold: bool = False,
    center: bool = False,
    indent: bool = True,
    size: Any = BODY_SIZE,
    space_after: int = 0,
) -> Any:
    paragraph = doc.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER if center else WD_ALIGN_PARAGRAPH.JUSTIFY
    paragraph.paragraph_format.first_line_indent = Cm(1.25 if indent else 0)
    paragraph.paragraph_format.space_after = Pt(space_after)
    run = paragraph.add_run(text)
    _set_run(run, size=size, bold=bold)
    return paragraph


def _heading(doc: DocxDocument, text: str, level: int = 1) -> Any:
    paragraph = doc.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.LEFT
    paragraph.paragraph_format.first_line_indent = Cm(0)
    paragraph.paragraph_format.space_before = Pt(12 if level == 1 else 8)
    paragraph.paragraph_format.space_after = Pt(6)
    run = paragraph.add_run(text)
    _set_run(run, size=Pt(16 if level == 1 else 14), bold=True)
    return paragraph


def _bullets(doc: DocxDocument, items: list[str]) -> None:
    for item in items:
        paragraph = doc.add_paragraph()
        paragraph.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        paragraph.paragraph_format.first_line_indent = Cm(0)
        paragraph.paragraph_format.left_indent = Cm(1.0)
        paragraph.paragraph_format.space_after = Pt(0)
        run = paragraph.add_run("– " + item)
        _set_run(run)


def _table(
    doc: DocxDocument,
    headers: list[str],
    rows: list[list[str]],
    widths: list[float] | None = None,
) -> Any:
    table = doc.add_table(rows=1, cols=len(headers))
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = True

    header_cells = table.rows[0].cells
    for index, header in enumerate(headers):
        header_cells[index].text = ""
        paragraph = header_cells[index].paragraphs[0]
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        paragraph.paragraph_format.first_line_indent = Cm(0)
        run = paragraph.add_run(header)
        _set_run(run, size=TABLE_SIZE, bold=True)

    for row in rows:
        cells = table.add_row().cells
        for index, value in enumerate(row):
            cells[index].text = ""
            paragraph = cells[index].paragraphs[0]
            paragraph.paragraph_format.first_line_indent = Cm(0)
            run = paragraph.add_run(str(value))
            _set_run(run, size=TABLE_SIZE)

    if widths:
        for row in table.rows:
            for index, width in enumerate(widths):
                row.cells[index].width = Cm(width)
    return table


def _title_page(doc: DocxDocument, project: Project, version: int) -> None:
    for _ in range(4):
        doc.add_paragraph()

    _paragraph(
        doc,
        "ТЕХНИЧЕСКОЕ ЗАДАНИЕ",
        bold=True,
        center=True,
        indent=False,
        size=Pt(20),
        space_after=6,
    )
    _paragraph(
        doc,
        "на создание автоматизированной системы",
        center=True,
        indent=False,
        size=Pt(14),
        space_after=24,
    )
    _paragraph(
        doc,
        f"«{project.name}»",
        bold=True,
        center=True,
        indent=False,
        size=Pt(16),
        space_after=24,
    )
    _paragraph(doc, "ГОСТ 34.602-89", center=True, indent=False, size=Pt(14), space_after=6)
    _paragraph(
        doc,
        f"Версия {version} · {datetime.now().strftime('%d.%m.%Y')}",
        center=True,
        indent=False,
        size=Pt(12),
        space_after=6,
    )

    for _ in range(6):
        doc.add_paragraph()

    _paragraph(
        doc,
        "Разработано с помощью ИИ-ассистента подготовки технических заданий",
        center=True,
        indent=False,
        size=Pt(10),
    )
    doc.add_page_break()


def _section_general(doc: DocxDocument, project: Project, version: int) -> None:
    _heading(doc, "1. Общие сведения")
    rows = [
        ["Наименование системы", f"АС «{project.name}»"],
        ["Шифр разработки", f"TZ-{project.id:04d}-v{version}"],
        ["Заказчик", project.customer or "не указан"],
        ["Разработчик", "Команда проекта / ИИ-ассистент подготовки ТЗ"],
        ["Основание для разработки", "Заявка на автоматизацию производственного процесса"],
        ["Дата разработки", datetime.now().strftime("%d.%m.%Y")],
    ]
    _table(doc, ["Параметр", "Значение"], rows, widths=[6.0, 11.0])


def _section_purpose(doc: DocxDocument, structure: dict[str, Any]) -> None:
    _heading(doc, "2. Назначение и цели создания системы")
    goal = _get(structure, "to_be", "goal", default="")
    _paragraph(
        doc,
        "Назначение системы — информационная и организационная поддержка автоматизации "
        "производственного процесса, снижение доли ручных операций и повышение "
        "стабильности качества.",
    )
    _paragraph(doc, f"Цель автоматизации: {_text(goal)}.")
    automated = _get(structure, "to_be", "automated_functions", default=[])
    if isinstance(automated, list) and automated:
        _paragraph(doc, "Автоматизируемые функции:")
        _bullets(doc, [str(item) for item in automated])


def _section_object(doc: DocxDocument, brief: dict[str, Any]) -> None:
    _heading(doc, "3. Характеристика объекта автоматизации")
    rows = [
        ["Процесс", _text(_entry(brief, "process_name").get("value"))],
        ["Границы процесса", _text(_entry(brief, "process_boundaries").get("value"))],
        ["Участники", _text(_entry(brief, "participants").get("value"))],
        ["Оборудование", _text(_entry(brief, "equipment").get("value"))],
        ["Входы и выходы", _text(_entry(brief, "inputs_outputs").get("value"))],
        ["Режимные параметры", _text(_entry(brief, "parameters").get("value"))],
        ["Ограничения и безопасность", _text(_entry(brief, "constraints_safety").get("value"))],
    ]
    _table(doc, ["Характеристика", "Описание"], rows, widths=[5.5, 11.5])


def _section_requirements(
    doc: DocxDocument, structure: dict[str, Any], brief: dict[str, Any]
) -> None:
    _heading(doc, "4. Требования к системе")

    _heading(doc, "4.1. Требования к системе в целом", level=2)
    _bullets(
        doc,
        [
            "Система должна обеспечивать сбор, хранение и обработку сведений "
            "о производственном процессе.",
            "Система должна поддерживать подготовку технического задания "
            "по ГОСТ 34.602-89.",
            "Система должна обеспечивать прослеживаемость выводов к исходным "
            "документам и ответам пользователя.",
            "Система должна работать в локальной инфраструктуре без передачи данных "
            "во внешние облачные сервисы.",
            "Система должна сохранять работоспособность при недоступности языковой модели, "
            "переходя в режим ручного заполнения.",
        ],
    )
    _paragraph(
        doc,
        "Требования к надёжности: система должна корректно обрабатывать ошибки ввода, "
        "повреждённые файлы и недоступность LLM, не теряя введённые пользователем данные.",
    )
    _paragraph(
        doc,
        "Требования безопасности: доступ к системе предоставляется авторизованному "
        "пользователю; загруженные документы хранятся локально; персональные данные "
        "и коммерческая тайна не передаются третьим лицам.",
    )

    _heading(doc, "4.2. Требования к функциям, выполняемым системой", level=2)
    functions = _get(structure, "to_be", "automated_functions", default=[])
    if not isinstance(functions, list) or not functions:
        functions = [
            "Загрузка и разбор технологических документов",
            "Диалоговое уточнение сведений о процессе",
            "Формирование описания AS-IS и TO-BE",
            "Генерация технического задания по шаблону ГОСТ 34.602-89",
        ]
    _bullets(doc, [str(item) for item in functions])
    _paragraph(
        doc,
        "Система должна обеспечивать экспорт итогового документа в формате DOCX "
        "с сохранением версии и исходных источников.",
    )

    _heading(doc, "4.3. Требования к видам обеспечения", level=2)
    _heading(doc, "4.3.1. Информационное обеспечение", level=2)
    _paragraph(
        doc,
        "Источники данных: технологические карты, регламенты, инструкции и ответы "
        "пользователя. Данные должны храниться в структурированном виде и быть "
        "доступны для повторного формирования ТЗ.",
    )
    _heading(doc, "4.3.2. Программное обеспечение", level=2)
    _paragraph(
        doc,
        "Веб-приложение на React, backend на FastAPI, база данных SQLite/PostgreSQL, "
        "локальная языковая модель через Ollama. Внешние облачные LLM не используются.",
    )
    _heading(doc, "4.3.3. Техническое обеспечение", level=2)
    _paragraph(
        doc,
        "Персональный компьютер или сервер с CPU не ниже 4 ядер, ОЗУ не менее 16 ГБ, "
        "диск не менее 20 ГБ. Для ускорения локальной модели рекомендуется GPU.",
    )
    _heading(doc, "4.3.4. Лингвистическое обеспечение", level=2)
    _paragraph(
        doc,
        "Язык интерфейса и документов — русский. Термины должны соответствовать "
        "предметной области заказчика; сложные технические термины вводятся по мере "
        "необходимости.",
    )
    _heading(doc, "4.3.5. Организационное обеспечение", level=2)
    _paragraph(
        doc,
        "Определяются роли технолога, эксперта и руководителя проекта. "
        "Предусматривается обучение пользователей и регламент проверки сгенерированного ТЗ.",
    )


def _section_work(doc: DocxDocument) -> None:
    _heading(doc, "5. Состав и содержание работ по созданию системы")
    rows = [
        ["1", "Анализ документов и обследование процесса", "1–2 недели"],
        ["2", "Разработка и согласование технического задания", "1 неделя"],
        ["3", "Проектирование и разработка прототипа", "4–6 недель"],
        ["4", "Внедрение, обучение и пилотная эксплуатация", "2 недели"],
        ["5", "Испытания и приёмка", "1–2 недели"],
    ]
    _table(doc, ["Этап", "Содержание работ", "Срок"], rows, widths=[1.5, 11.5, 4.0])


def _section_acceptance(doc: DocxDocument, brief: dict[str, Any]) -> None:
    _heading(doc, "6. Порядок контроля и приёмки системы")
    _paragraph(
        doc,
        "Приёмка проводится по результатам функционального тестирования, проверки "
        "полноты и корректности сгенерированного ТЗ, а также пилотной эксплуатации "
        "на реальном или смоделированном процессе.",
    )
    criteria = _text(_entry(brief, "success_criteria").get("value"))
    _paragraph(doc, f"Критерии успеха: {criteria}.")
    _bullets(
        doc,
        [
            "Полнота обязательных разделов ТЗ по ГОСТ 34.602-89.",
            "Отсутствие вымышленных фактов и наличие ссылок на источники.",
            "Возможность выгрузки итогового документа в DOCX.",
            "Удобство диалога и понятность вопросов для технолога.",
        ],
    )


def _section_preparation(doc: DocxDocument) -> None:
    _heading(doc, "7. Требования к подготовке объекта автоматизации")
    _bullets(
        doc,
        [
            "Назначить ответственного за предоставление исходных документов и ответы на вопросы.",
            "Актуализировать технологические карты и регламенты до начала автоматизации.",
            "Обучить пользователей работе с веб-интерфейсом и проверке сгенерированного ТЗ.",
            "Определить порядок хранения и резервного копирования загруженных документов.",
        ],
    )


def _section_documents(doc: DocxDocument) -> None:
    _heading(doc, "8. Требования к документированию")
    _bullets(
        doc,
        [
            "Техническое задание по ГОСТ 34.602-89.",
            "Руководство пользователя.",
            "Программа и методика испытаний.",
            "Акт приёмки опытной эксплуатации.",
            "Регламент подготовки исходных документов.",
        ],
    )


def _section_sources(doc: DocxDocument, project: Project) -> None:
    _heading(doc, "9. Источники разработки")
    sources = [f"Документ: {document.filename}" for document in project.documents]
    sources.append("ГОСТ 34.602-89. Техническое задание на создание автоматизированной системы.")
    sources.append("Ответы пользователя в диалоге с ИИ-ассистентом.")
    _bullets(doc, sources)


def _appendix_as_is(doc: DocxDocument, structure: dict[str, Any]) -> None:
    doc.add_page_break()
    _heading(doc, "Приложение А. Описание текущего состояния (AS-IS)")
    summary = _text(_get(structure, "as_is", "summary", default=""))
    _paragraph(doc, f"Краткое описание: {summary}.")

    steps = _get(structure, "as_is", "steps", default=[])
    rows: list[list[str]] = []
    if isinstance(steps, list):
        for step in steps:
            if not isinstance(step, dict):
                continue
            rows.append(
                [
                    str(step.get("id", "")),
                    _text(step.get("name")),
                    _text(step.get("actor")),
                    _text(step.get("equipment")),
                    "да" if step.get("manual") else "нет",
                    _text(step.get("source")),
                ]
            )
    _table(
        doc,
        ["№", "Шаг", "Участник", "Оборудование", "Ручная", "Источник"],
        rows or [["", "Нет данных", "", "", "", ""]],
        widths=[1.0, 4.5, 3.0, 3.5, 1.5, 3.5],
    )

    pain_points = _get(structure, "as_is", "pain_points", default=[])
    if isinstance(pain_points, list) and pain_points:
        _paragraph(doc, "Ключевые проблемы:")
        _bullets(doc, [str(item) for item in pain_points])


def _appendix_to_be(doc: DocxDocument, structure: dict[str, Any]) -> None:
    doc.add_page_break()
    _heading(doc, "Приложение Б. Целевое состояние (TO-BE) и ручные операции")
    changes = _get(structure, "to_be", "changes", default=[])
    rows: list[list[str]] = []
    if isinstance(changes, list):
        for change in changes:
            if not isinstance(change, dict):
                continue
            rows.append(
                [
                    str(change.get("step_id") or ""),
                    _text(change.get("change")),
                    _text(change.get("automation")),
                    _text(change.get("effect")),
                ]
            )
    _table(
        doc,
        ["Шаг", "Изменение", "Автоматизация", "Ожидаемый эффект"],
        rows or [["", "Нет данных", "", ""]],
        widths=[1.5, 5.5, 4.5, 5.5],
    )

    manual = _get(structure, "manual_operations", default=[])
    if isinstance(manual, list) and manual:
        _paragraph(doc, "Перечень ручных операций:")
        _bullets(doc, [str(item) for item in manual])

    questions = _get(structure, "open_questions", default=[])
    if isinstance(questions, list) and questions:
        _paragraph(doc, "Открытые вопросы:")
        _bullets(doc, [str(item) for item in questions])


def _appendix_specialists(doc: DocxDocument, structure: dict[str, Any]) -> None:
    doc.add_page_break()
    _heading(doc, "Приложение В. Рекомендуемые специалисты")
    specialists = _get(structure, "specialists", default=[])
    if not isinstance(specialists, list) or not specialists:
        specialists = [
            "Системный аналитик",
            "Инженер-технолог",
            "Разработчик АСУ ТП",
            "Тестировщик",
            "Технический писатель",
        ]
    _bullets(doc, [str(item) for item in specialists])


def _appendix_traceability(doc: DocxDocument, brief: dict[str, Any]) -> None:
    doc.add_page_break()
    _heading(doc, "Приложение Г. Трассируемость исходных данных")
    rows: list[list[str]] = []
    for field in FIELDS:
        entry = _entry(brief, field.key)
        value = str(entry.get("value", "")).strip()
        if not value:
            value = "не указано" if entry.get("skipped") else ""
        if value:
            rows.append([field.label, value, str(entry.get("source", "")).strip() or "—"])
    _table(
        doc,
        ["Поле", "Значение", "Источник"],
        rows or [["Нет данных", "", ""]],
        widths=[5.0, 8.0, 4.0],
    )


def build_gost_tz(
    project: Project,
    session: DialogueSession,
    version: int,
) -> tuple[Path, str]:
    structure = _as_dict(session.structure)
    brief = session.brief or {}

    output_dir = settings.storage_dir / "tz" / f"session_{session.id}"
    output_dir.mkdir(parents=True, exist_ok=True)
    filename = f"TZ_{project.id:04d}_{_slug(project.name)}_v{version}.docx"
    path = output_dir / filename

    doc = new_document()
    _setup_document(doc)
    doc.core_properties.title = f"Техническое задание — {project.name}"
    doc.core_properties.subject = "Техническое задание по ГОСТ 34.602-89"
    doc.core_properties.author = "AI Assistant TZ"
    doc.core_properties.comments = "Сгенерировано ИИ-ассистентом; требуется экспертная проверка."

    _title_page(doc, project, version)
    _section_general(doc, project, version)
    _section_purpose(doc, structure)
    _section_object(doc, brief)
    _section_requirements(doc, structure, brief)
    _section_work(doc)
    _section_acceptance(doc, brief)
    _section_preparation(doc)
    _section_documents(doc)
    _section_sources(doc, project)
    _appendix_as_is(doc, structure)
    _appendix_to_be(doc, structure)
    _appendix_specialists(doc, structure)
    _appendix_traceability(doc, brief)

    doc.save(str(path))
    return path, filename
