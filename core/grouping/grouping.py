"""Grouping and relevance ordering for candidate documents."""

from __future__ import annotations

import re
from collections import defaultdict

from core.models import DocumentResult


def normalize_position(value: str) -> str:
    normalized = (value or "").casefold().replace("ё", "е")
    normalized = re.sub(r"[^\wа-яё+#.]+", " ", normalized, flags=re.I)
    return re.sub(r"\s+", " ", normalized).strip()


def _position(result: DocumentResult) -> str:
    for entity in result.entities:
        if entity.type == "POSITION" and entity.value.strip():
            return entity.value
    return "Должность не определена"


def _skills(result: DocumentResult) -> set[str]:
    return {
        entity.value.casefold().replace("ё", "е").strip()
        for entity in result.entities
        if entity.type == "SKILL" and entity.value.strip()
    }


def group_by_position(results: list[DocumentResult]) -> dict[str, list[DocumentResult]]:
    """Group by normalized desired position (or manually assigned group).

    Within each group, documents are sorted by overlap with the group's skill
    profile, then by average entity confidence. ``group_name`` is a user override
    used to support manual merging and splitting in the desktop UI.
    """
    buckets: dict[str, list[DocumentResult]] = defaultdict(list)
    display_names: dict[str, str] = {}
    for result in results:
        label = result.group_name.strip() or _position(result)
        key = normalize_position(label) or "должность не определена"
        buckets[key].append(result)
        display_names.setdefault(key, label)

    grouped: dict[str, list[DocumentResult]] = {}
    for key, documents in buckets.items():
        skill_counts: dict[str, int] = defaultdict(int)
        for document in documents:
            for skill in _skills(document):
                skill_counts[skill] += 1

        def rank(document: DocumentResult) -> tuple[int, float, str]:
            matched = sum(1 for skill in _skills(document) if skill_counts[skill] > 1)
            confidence_values = [entity.confidence for entity in document.entities]
            average_confidence = sum(confidence_values) / len(confidence_values) if confidence_values else 0.0
            return matched, average_confidence, document.file_name.casefold()

        grouped[display_names[key]] = sorted(documents, key=rank, reverse=True)
    return dict(sorted(grouped.items(), key=lambda item: item[0].casefold()))
