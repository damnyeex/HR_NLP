from core.nlp.classifier import classify, get_categories


def test_resume_classification_returns_top_three() -> None:
    text = """
    РЕЗЮМЕ\nЖелаемая должность: Python-разработчик\nОпыт работы: 5 лет\n
    Образование: высшее. Профессиональные навыки: Python, SQL, Docker.
    """
    result = classify(text)
    assert len(result) == 3
    assert result[0][0] == "Резюме"
    assert all(0 <= score <= 1 for _, score in result)
    assert sum(score for _, score in result) <= 1.0
    assert result[0][1] > result[1][1]


def test_categories_are_loaded_from_configuration() -> None:
    categories = get_categories()
    assert "Резюме" in categories
    assert "Приказ" in categories
    assert len(categories) >= 3


def test_classifier_uses_external_category_configuration(tmp_path) -> None:
    import json

    config = tmp_path / "categories.json"
    config.write_text(json.dumps({
        "categories": [
            {"name": "Тестовая категория", "phrases": ["уникальный маркер"], "patterns": []},
            {"name": "Вторая категория", "phrases": [], "patterns": []},
            {"name": "Третья категория", "phrases": [], "patterns": []},
        ]
    }, ensure_ascii=False), encoding="utf-8")
    result = classify("Документ содержит уникальный маркер.", config_path=config)
    assert result[0][0] == "Тестовая категория"
    assert get_categories(config) == ["Тестовая категория", "Вторая категория", "Третья категория"]
