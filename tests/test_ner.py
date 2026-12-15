from core.nlp.ner import extract_entities


def test_extracts_core_hr_entities() -> None:
    text = """
    Иванов Иван Иванович
    Желаемая должность: Python-разработчик
    Город: Москва
    Email: ivan@example.com
    Телефон: +7 999 123-45-67
    Опыт работы: ООО «ТехноСофт», 2020 — 2024
    Образование: высшее образование
    Навыки: Python, PostgreSQL, Docker
    """
    entities = extract_entities(text)
    by_type = {}
    for entity in entities:
        by_type.setdefault(entity.type, []).append(entity.value)

    assert any("Иванов Иван Иванович" in value for value in by_type.get("PER", []))
    assert any("Python-разработчик" in value for value in by_type.get("POSITION", []))
    assert "Москва" in by_type.get("LOC", [])
    assert "ivan@example.com" in by_type.get("CONTACT", [])
    assert any("ТехноСофт" in value for value in by_type.get("ORG", []))
    assert "Python" in by_type.get("SKILL", [])
    assert by_type.get("EXPERIENCE")
    assert by_type.get("EDUCATION")
    assert all(0 <= entity.confidence <= 1 for entity in entities)
    assert all(entity.source_text for entity in entities)


def test_empty_text_returns_empty_entities() -> None:
    assert extract_entities("") == []


def test_phone_number_is_not_misclassified_as_date() -> None:
    entities = extract_entities("Телефон: +7 900 000-00-00")
    assert any(entity.type == "CONTACT" for entity in entities)
    assert not any(entity.type in {"DATE", "EXPERIENCE"} for entity in entities)
