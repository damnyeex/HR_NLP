from pathlib import Path

from docx import Document

from core.extraction.parser import extract_text


def test_extract_utf8_txt(tmp_path: Path) -> None:
    source = tmp_path / "resume.txt"
    source.write_text("Иван Иванов\nPython разработчик", encoding="utf-8")
    text, error = extract_text(source)
    assert error is None
    assert "Иван Иванов" in text


def test_extract_windows_1251_txt(tmp_path: Path) -> None:
    source = tmp_path / "resume.txt"
    source.write_bytes("Опыт работы: пять лет".encode("cp1251"))
    text, error = extract_text(source)
    assert error is None
    assert "Опыт работы" in text


def test_extract_docx_including_table(tmp_path: Path) -> None:
    source = tmp_path / "resume.docx"
    document = Document()
    document.add_paragraph("Резюме кандидата")
    table = document.add_table(rows=1, cols=2)
    table.cell(0, 0).text = "Навык"
    table.cell(0, 1).text = "Python"
    document.save(source)

    text, error = extract_text(source)
    assert error is None
    assert "Резюме кандидата" in text
    assert "Python" in text


def test_empty_and_unsupported_files_return_user_errors(tmp_path: Path) -> None:
    empty = tmp_path / "empty.txt"
    empty.touch()
    text, error = extract_text(empty)
    assert text == ""
    assert error and "пустой" in error.lower()

    unsupported = tmp_path / "document.rtf"
    unsupported.write_text("text", encoding="utf-8")
    text, error = extract_text(unsupported)
    assert text == ""
    assert error and "неподдерживаемый формат" in error.lower()


def test_nonexistent_file_returns_user_error(tmp_path: Path) -> None:
    text, error = extract_text(tmp_path / "missing.pdf")
    assert text == ""
    assert error and "не найден" in error.lower()


def test_scanned_or_image_only_pdf_returns_ocr_message(tmp_path: Path) -> None:
    from pypdf import PdfWriter

    source = tmp_path / "scan.pdf"
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    with source.open("wb") as file:
        writer.write(file)
    text, error = extract_text(source)
    assert text == ""
    assert error and "текстовый слой" in error.lower()


def test_corrupt_pdf_returns_user_facing_error(tmp_path: Path) -> None:
    source = tmp_path / "broken.pdf"
    source.write_bytes(b"not a pdf")
    text, error = extract_text(source)
    assert text == ""
    assert error and "поврежд" in error.lower()


def test_extract_pdf_with_text_layer(tmp_path: Path) -> None:
    from pypdf import PdfWriter
    from pypdf.generic import DictionaryObject, DecodedStreamObject, NameObject

    source = tmp_path / "text.pdf"
    writer = PdfWriter()
    page = writer.add_blank_page(width=300, height=300)
    font = DictionaryObject({
        NameObject("/Type"): NameObject("/Font"),
        NameObject("/Subtype"): NameObject("/Type1"),
        NameObject("/BaseFont"): NameObject("/Helvetica"),
    })
    font_ref = writer._add_object(font)
    page[NameObject("/Resources")] = DictionaryObject({
        NameObject("/Font"): DictionaryObject({NameObject("/F1"): font_ref})
    })
    stream = DecodedStreamObject()
    stream.set_data(b"BT /F1 12 Tf 72 240 Td (Resume text layer) Tj ET")
    page[NameObject("/Contents")] = writer._add_object(stream)
    with source.open("wb") as file:
        writer.write(file)

    text, error = extract_text(source)
    assert error is None
    assert "Resume text layer" in text
