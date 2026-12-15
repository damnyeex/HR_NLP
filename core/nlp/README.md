# nlp/ — анализ текста

- `classifier.py` — `classify(text) -> list[tuple[str, float]]` (top-3).
- `ner.py` — `extract_entities(text) -> list[Entity]`.
- `keywords.py` — `extract_keywords(texts, top_n=10) -> list[list[str]]`.

## Контракт

- `classify`: возвращает до трёх категорий из `resources/document_categories.json` с оценкой 0..1. Оценки эвристические, не являются откалиброванными вероятностями.
- `extract_entities`: извлекает PER, LOC, ORG, DATE, CONTACT, POSITION, SKILL, EDUCATION и EXPERIENCE с фрагментом источника, координатами и уверенностью.
- `extract_keywords`: TF-IDF по пакету документов; при недоступности scikit-learn используется частотный fallback.

## Ресурсы и зависимости

- `scikit-learn` — TF-IDF;
- `resources/document_categories.json` — категории и правила классификации;
- `resources/skills_ru.txt`, `cities_ru.txt`, `stopwords_ru.txt` — словари.

NER в MVP реализован локальными правилами и словарями, без облачных API и скачивания NLP-моделей.

## Тесты

`tests/test_classifier.py`, `tests/test_ner.py`, `tests/test_keywords.py`.
