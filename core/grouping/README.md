# grouping/ — группировка

**Владелец:** Dev 1 (Backend/парсинг)

## Файлы
- `grouping.py` — `group_by_position(results) -> dict[str, list[DocumentResult]]`

## Контракт
- Ключ группы — нормализованная должность (lower, strip, без пунктуации).
- Внутри группы — сортировка по числу навыков (убывание).

## Тесты
- `tests/test_grouping.py`