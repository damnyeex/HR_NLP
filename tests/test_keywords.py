from core.nlp.keywords import extract_keywords


def test_extract_keywords_from_batch() -> None:
    texts = [
        "Python разработчик использует Python SQL PostgreSQL Docker разработка тестирование API автоматизация приложений",
        "Android разработчик использует Kotlin Java Android Gradle тестирование мобильных приложений",
    ]
    result = extract_keywords(texts, top_n=10)
    assert len(result) == 2
    assert len(result[0]) >= 5
    assert "python" in [term.lower() for term in result[0]]
    assert "kotlin" in [term.lower() for term in result[1]]


def test_empty_texts_are_handled() -> None:
    assert extract_keywords([], 10) == []
    assert extract_keywords(["", ""], 10) == [[], []]
