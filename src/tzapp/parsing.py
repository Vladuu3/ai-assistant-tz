import os
import shutil
from dataclasses import dataclass, field
from pathlib import Path

MAX_OCR_PAGES = 40
TEXT_LAYER_MIN = 40


class ParseError(ValueError):
    pass


@dataclass
class ParsedDocument:
    text: str
    ocr_pages: int = 0
    warnings: list[str] = field(default_factory=list)


def tesseract_path() -> str | None:
    candidates = [
        os.environ.get("TESSERACT_CMD"),
        shutil.which("tesseract"),
        r"C:\Program Files\Tesseract-OCR\tesseract.exe",
        r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
    ]
    for candidate in candidates:
        if candidate and Path(candidate).is_file():
            return str(candidate)
    return None


def extract_document(path: Path) -> ParsedDocument:
    suffix = path.suffix.lower()
    if suffix == ".txt":
        return ParsedDocument(text=read_text(path))
    if suffix == ".docx":
        return ParsedDocument(text=read_docx(path))
    if suffix == ".pdf":
        return read_pdf(path)
    raise ParseError("Нужен файл PDF, DOCX или TXT")


def read_text(path: Path) -> str:
    raw = path.read_bytes()
    if not raw.strip():
        raise ParseError("Текстовый файл пустой")
    for encoding in ("utf-8-sig", "utf-8"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw.decode("cp1251")


def read_docx(path: Path) -> str:
    from docx import Document
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    try:
        document = Document(str(path))
    except Exception as exc:
        raise ParseError("Не удалось прочитать DOCX") from exc

    parts: list[str] = []
    for element in document.element.body:
        if element.tag.endswith("p"):
            paragraph = Paragraph(element, document)
            if paragraph.text.strip():
                parts.append(paragraph.text.strip())
        elif element.tag.endswith("tbl"):
            table = Table(element, document)
            for row in table.rows:
                cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
                if cells:
                    parts.append(" | ".join(cells))
    text = "\n".join(parts).strip()
    if not text:
        raise ParseError("В DOCX не найден текст")
    return text


def read_pdf(path: Path) -> ParsedDocument:
    import fitz

    try:
        document = fitz.open(path)
    except Exception as exc:
        raise ParseError("Не удалось прочитать PDF") from exc

    parts: list[str] = []
    warnings: list[str] = []
    ocr_pages = 0
    ocr_ready = tesseract_path() is not None
    missing_text_without_ocr = False
    try:
        for index, page in enumerate(document):
            layer = page.get_text("text").strip()
            if len(layer) >= TEXT_LAYER_MIN:
                parts.append(layer)
                continue
            if not ocr_ready or ocr_pages >= MAX_OCR_PAGES:
                missing_text_without_ocr = True
                if layer:
                    parts.append(layer)
                continue
            recognized = ocr_page(page)
            ocr_pages += 1
            if recognized.strip():
                parts.append(recognized.strip())
            elif layer:
                parts.append(layer)
    finally:
        document.close()

    if missing_text_without_ocr and not ocr_ready:
        warnings.append(
            "Часть страниц без текстового слоя. Для сканов установите Tesseract с языком rus."
        )
    elif missing_text_without_ocr:
        warnings.append(f"OCR выполнен не больше чем для {MAX_OCR_PAGES} страниц.")
    if ocr_pages and not _has_russian_ocr():
        warnings.append("В Tesseract нет языка rus, русский скан может прочитаться с ошибками.")

    text = "\n\n".join(parts).strip()
    if not text:
        warnings.append("Текст из PDF не извлечён.")
    return ParsedDocument(text=text, ocr_pages=ocr_pages, warnings=warnings)


def ocr_page(page) -> str:
    import pytesseract
    from PIL import Image

    command = tesseract_path()
    if command:
        pytesseract.pytesseract.tesseract_cmd = command
    pixmap = page.get_pixmap(dpi=200)
    image = Image.open(__import__("io").BytesIO(pixmap.tobytes("png")))
    return pytesseract.image_to_string(image, lang=_ocr_lang())


def _ocr_lang() -> str:
    languages = _ocr_languages()
    if "rus" in languages and "eng" in languages:
        return "rus+eng"
    if "rus" in languages:
        return "rus"
    return "eng"


def _has_russian_ocr() -> bool:
    return "rus" in _ocr_languages()


def _ocr_languages() -> set[str]:
    command = tesseract_path()
    if not command:
        return set()
    try:
        import pytesseract

        pytesseract.pytesseract.tesseract_cmd = command
        return set(pytesseract.get_languages(config=""))
    except (ImportError, OSError, RuntimeError, ValueError):
        return set()
