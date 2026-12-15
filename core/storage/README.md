# storage/ — хранение и экспорт

- `storage.py` — `init_db()`, `save_result()`, `load_results()`, `get_result()`, `save_photo()`, `delete_result()`.
- `export.py` — `export_csv()`, `export_json()`.

## Контракт

- SQLite: `%LOCALAPPDATA%/HRNLP/hrnlp.sqlite` на Windows.
- Исходные документы и фотографии копируются в локальные подпапки `documents/` и `photos/`.
- Тексты, извлечённые данные и правки пользователя сохраняются в SQLite.
- CSV — UTF-8 BOM, разделитель `;`.

## Зависимости

- `sqlite3`, `json`, `csv`, `shutil` — стандартная библиотека;
- `platformdirs` — выбор локального каталога пользователя.

## Тесты

`tests/test_storage.py` — SQLite round-trip, копирование файлов, CSV и JSON.
