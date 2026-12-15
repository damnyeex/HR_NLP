from core.grouping.grouping import group_by_position, normalize_position
from core.models import DocumentResult, Entity


def _document(name: str, position: str, skills: list[str], confidence: float) -> DocumentResult:
    return DocumentResult(
        file_name=name,
        file_path=name,
        entities=[Entity("POSITION", position, position, confidence)]
        + [Entity("SKILL", skill, skill, confidence) for skill in skills],
    )


def test_normalizes_position() -> None:
    assert normalize_position("  Python-разработчик! ") == "python разработчик"


def test_groups_by_normalized_position_and_orders_by_skill_overlap() -> None:
    first = _document("candidate-a.txt", "Python-разработчик", ["Python", "SQL"], 0.8)
    second = _document("candidate-b.txt", "python разработчик", ["Python", "SQL", "Docker"], 0.9)
    other = _document("candidate-c.txt", "Аналитик", ["Excel"], 0.9)

    groups = group_by_position([first, other, second])
    assert len(groups) == 2
    assert len(groups["Python-разработчик"]) == 2
    assert groups["Python-разработчик"][0].file_name == "candidate-b.txt"


def test_manual_group_name_overrides_position() -> None:
    first = _document("one.txt", "Разработчик", ["Python"], 0.7)
    second = _document("two.txt", "Аналитик", ["SQL"], 0.7)
    first.group_name = "Общая группа"
    second.group_name = "Общая группа"
    groups = group_by_position([first, second])
    assert list(groups) == ["Общая группа"]
    assert len(groups["Общая группа"]) == 2
