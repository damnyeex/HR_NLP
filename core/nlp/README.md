# nlp/ — анализ текста

**Владелец:** Dev 2 (NLP)

## Файлы
- `classifier.py` — `classify(text) -> list[tuple[str, float]]` (top-3)
- `ner.py` — `extract_entities(text) -> list[Entity]`
- `keywords.py` — `extract_keywords(texts, top_n=10) -> list[list[str]]`

## Контракт
- `classify`: возвращает top-3 категории с уверенностью 0..1.
- `extract_entities`: PER, LOC, ORG, DATE, CONTACT, POSITION.
- `extract_keywords`: TF-IDF по пакету, возвращает список списков.

## Зависимости
- `natasha` (NER)
- `scikit-learn` (TF-IDF)

## Тесты
- `tests/test_classifier.py`
- `tests/test_ner.py`