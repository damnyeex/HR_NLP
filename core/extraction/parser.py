"""Local text extraction from PDF, DOCX and TXT documents."""

from __future__ import annotations

import logging
from pathlib import Path

LOGGER = logging.getLogger(__name__)
MAX_DOCUMENT_SIZE = 50 * 1024 * 1024  # 50 MiB
SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".txt"}


def _read_txt(path: Path) -> str:
    raw = path.read_bytes()
    if not raw:
        return ""

    # UTF-8 is preferred; Windows-1251 is common in older Russian HR documents.
    for encoding in ("utf-8-sig", "utf-8", "cp1251"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def _read_docx(path: Path) -> str:
    try:
        from docx import Document
    except ImportError as exc:  # pragma: no cover - depends on installation
        raise RuntimeError("Для чтения DOCX установите пакет python-docx.") from exc

    document = Document(str(path))
    parts: list[str] = []
    for paragraph in document.paragraphs:
        value = paragraph.text.strip()
        if value:
            parts.append(value)

    # Resumes are often laid out in tables, so include their cells as well.
    for table in document.tables:
        for row in table.rows:
            cells = [cell.text.strip().replace("\n", " ") for cell in row.cells]
            row_text = " | ".join(value for value in cells if value)
            if row_text:
                parts.append(row_text)

    return "\n".join(parts)


def _read_pdf(path: Path) -> str:
    try:
        from pypdf import PdfReader
    except ImportError as exc:  # pragma: no cover - depends on installation
        raise RuntimeError("Для чтения PDF установите пакет pypdf.") from exc

    reader = PdfReader(str(path), strict=False)
    if reader.is_encrypted:
        try:
            decrypted = reader.decrypt("")
        except Exception as exc:
            raise ValueError("PDF защищён паролем и не может быть прочитан.") from exc
        if not decrypted:
            raise ValueError("PDF защищён паролем и не может быть прочитан.")

    pages: list[str] = []
    for page in reader.pages:
        try:
            text = page.extract_text(extraction_mode="layout") or ""
        except (TypeError, KeyError):  # Older versions / empty pages can reject layout mode.
            text = page.extract_text() or ""
        if text.strip():
            pages.append(text.strip())
    return "\n\n".join(pages)


def extract_text(file_path: str | Path) -> tuple[str, str | None]:
    """Return ``(text, None)`` or ``('', user_facing_error)``.

    The function never logs document contents because they may contain personal
    data. Exceptions are converted to short Russian messages for the UI.
    """
    path = Path(file_path)
    if not path.exists() or not path.is_file():
        return "", "Файл не найден. Проверьте путь и выберите документ ещё раз."
    if path.suffix.lower() not in SUPPORTED_EXTENSIONS:
        return "", "Неподдерживаемый формат. Выберите PDF, DOCX или TXT."

    try:
        size = path.stat().st_size
        if size == 0:
            return "", "Файл пустой. Выберите документ, содержащий текст."
        if size > MAX_DOCUMENT_SIZE:
            return "", "Размер файла превышает 50 МБ. Выберите документ меньшего размера."

        extension = path.suffix.lower()
        if extension == ".txt":
            text = _read_txt(path)
        elif extension == ".docx":
            text = _read_docx(path)
        else:
            text = _read_pdf(path)

        text = text.replace("\x00", "").strip()
        if not text:
            if extension == ".pdf":
                return "", (
                    "В PDF не найден текстовый слой. Возможно, это скан или фотография. "
                    "OCR в текущей версии не поддерживается; загрузите PDF с текстом, DOCX или TXT."
                )
            return "", "В документе не найден текст. Проверьте файл и попробуйте другой."
        return text, None
    except (ValueError, PermissionError, OSError) as exc:
        LOGGER.warning("Не удалось прочитать файл %s: %s", path.name, type(exc).__name__)
        return "", f"Не удалось прочитать файл «{path.name}». Проверьте, что файл не повреждён и не занят другой программой."
    except Exception as exc:
        LOGGER.warning("Ошибка обработки файла %s: %s", path.name, type(exc).__name__)
        return "", f"Файл «{path.name}» повреждён или имеет неподдерживаемую структуру. Попробуйте сохранить его заново."
