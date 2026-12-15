# extraction/ — извлечение текста

**Владелец:** Dev 1 (Backend/парсинг)

## Файлы
- `parser.py` — `extract_text(file_path) -> tuple[str, str | None]`

## Контракт
- Возвращает `(text, None)` при успехе.
- Возвращает `("", "понятное сообщение")` при ошибке (скан, повреждённый файл, неподдерживаемый формат).

## Зависимости
- `contextifier`

## Тесты
- `tests/test_parser.py` — PDF, DOCX, TXT, скан-PDF (ошибка)