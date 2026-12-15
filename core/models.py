"""Shared data contracts for the HR NLP application.

The models intentionally contain only serializable Python values so they can be
passed between the processing worker, UI and SQLite storage layer.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4


@dataclass(slots=True)
class Entity:
    """An extracted HR entity and the source text that supports it."""

    type: str
    value: str
    source_text: str = ""
    confidence: float = 0.0
    start: int = -1
    end: int = -1
    is_edited: bool = False

    @property
    def entity_type(self) -> str:
        """Descriptive alias used by the UI."""
        return self.type

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["confidence"] = round(float(self.confidence), 4)
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Entity":
        return cls(
            type=str(data.get("type", data.get("entity_type", "OTHER"))),
            value=str(data.get("value", "")),
            source_text=str(data.get("source_text", "")),
            confidence=float(data.get("confidence", 0.0)),
            start=int(data.get("start", -1)),
            end=int(data.get("end", -1)),
            is_edited=bool(data.get("is_edited", False)),
        )


@dataclass(slots=True)
class DocumentResult:
    """Complete analysis result for one uploaded document."""

    file_name: str
    file_path: str
    extracted_text: str = ""
    classification: list[tuple[str, float]] = field(default_factory=list)
    entities: list[Entity] = field(default_factory=list)
    keywords: list[str] = field(default_factory=list)
    group_name: str = ""
    photo_path: str | None = None
    processed_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat(timespec="seconds")
    )
    error: str | None = None
    id: str = field(default_factory=lambda: str(uuid4()))

    @property
    def document_type(self) -> str:
        return self.classification[0][0] if self.classification else "Не определён"

    @property
    def confidence(self) -> float:
        return self.classification[0][1] if self.classification else 0.0

    def entities_by_type(self) -> dict[str, list[Entity]]:
        grouped: dict[str, list[Entity]] = {}
        for entity in self.entities:
            grouped.setdefault(entity.type, []).append(entity)
        return grouped

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "file_name": self.file_name,
            "file_path": self.file_path,
            "extracted_text": self.extracted_text,
            "classification": [
                [str(label), round(float(score), 6)] for label, score in self.classification
            ],
            "entities": [entity.to_dict() for entity in self.entities],
            "keywords": list(self.keywords),
            "group_name": self.group_name,
            "photo_path": self.photo_path,
            "processed_at": self.processed_at,
            "error": self.error,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "DocumentResult":
        classification = [
            (str(item[0]), float(item[1]))
            for item in data.get("classification", [])
            if isinstance(item, (list, tuple)) and len(item) >= 2
        ]
        return cls(
            id=str(data.get("id") or uuid4()),
            file_name=str(data.get("file_name", "Документ")),
            file_path=str(data.get("file_path", "")),
            extracted_text=str(data.get("extracted_text", "")),
            classification=classification,
            entities=[
                Entity.from_dict(item)
                for item in data.get("entities", [])
                if isinstance(item, dict)
            ],
            keywords=[str(item) for item in data.get("keywords", [])],
            group_name=str(data.get("group_name", "")),
            photo_path=data.get("photo_path"),
            processed_at=str(data.get("processed_at", "")),
            error=data.get("error"),
        )
