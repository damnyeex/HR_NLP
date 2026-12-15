# tests/ — автоматические тесты

- `test_parser.py` — PDF, DOCX, TXT, кодировки и ошибки.
- `test_classifier.py` — конфигурируемая классификация top-3.
- `test_ner.py` — сущности HR-профиля.
- `test_keywords.py` — TF-IDF и fallback.
- `test_grouping.py` — нормализация и ручные группы.
- `test_storage.py` — SQLite и экспорт.
- `test_processing.py` — полный конвейер обработки пакета.

Запуск:

```bash
pytest
```
