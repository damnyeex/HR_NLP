# storage/ — хранение и экспорт

**Владелец:** Dev 1 (Backend/парсинг)

## Файлы
- `storage.py` — `init_db()`, `save_result()`, `load_results()`
- `export.py` — `export_csv()`, `export_json()`

## Контракт
- SQLite-файл в `%LOCALAPPDATA%/HRNLP/hrnlp.sqlite`.
- Экспорт CSV — UTF-8 BOM (открывается в Excel без искажений).

## Зависимости
- `sqlite3` (stdlib)
- `platformdirs`

## Тесты
- `tests/test_storage.py`