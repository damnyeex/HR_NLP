"""Configurable rule-based document classification."""

from __future__ import annotations

import json
import math
import re
from pathlib import Path
from typing import Any

DEFAULT_CONFIG = Path(__file__).resolve().parents[2] / "resources" / "document_categories.json"


def _load_categories(config_path: str | Path | None = None) -> list[dict[str, Any]]:
    path = Path(config_path) if config_path else DEFAULT_CONFIG
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        categories = data.get("categories", [])
        valid = [item for item in categories if item.get("name")]
        if valid:
            return valid
    except (OSError, json.JSONDecodeError, AttributeError):
        pass
    return [{"name": name, "phrases": [], "patterns": []} for name in (
        "Резюме", "Сопроводительное письмо", "Анкета кандидата", "Заявление", "Приказ", "Служебная записка"
    )]


def get_categories(config_path: str | Path | None = None) -> list[str]:
    """Return category names from the editable JSON configuration."""
    return [str(item["name"]) for item in _load_categories(config_path)]


def classify(text: str, config_path: str | Path | None = None) -> list[tuple[str, float]]:
    """Return up to three most likely categories with probabilities in 0..1.

    Scores are transparent heuristic evidence counts. They are normalized using
    softmax for a consistent percentage-like UI representation; they are not
    calibrated statistical probabilities.
    """
    categories = _load_categories(config_path)
    if not categories:
        return []

    normalized = (text or "").lower().replace("ё", "е")
    scores: list[float] = []
    for category in categories:
        score = 0.0
        for phrase in category.get("phrases", []):
            phrase_norm = str(phrase).lower().replace("ё", "е")
            if phrase_norm and phrase_norm in normalized:
                score += 2.0 + min(normalized.count(phrase_norm) - 1, 2) * 0.25
        for pattern in category.get("patterns", []):
            try:
                matches = re.findall(str(pattern), normalized, flags=re.IGNORECASE)
                score += min(len(matches), 4) * 1.5
            except re.error:
                continue
        scores.append(score)

    if not any(scores):
        probabilities = [1.0 / len(scores)] * len(scores)
    else:
        # Subtract max for numerical stability. A moderate temperature avoids
        # presenting a single weak keyword as 100% certainty.
        maximum = max(scores)
        exponents = [math.exp((score - maximum) / 2.0) for score in scores]
        total = sum(exponents)
        probabilities = [value / total for value in exponents]

    ranked = sorted(zip((str(item["name"]) for item in categories), probabilities),
                    key=lambda pair: pair[1], reverse=True)
    return [(name, float(probability)) for name, probability in ranked[:3]]
