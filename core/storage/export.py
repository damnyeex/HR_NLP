"""CSV and JSON export for processed documents."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Iterable

from core.models import DocumentResult


def _record(result: DocumentResult) -> dict[str, object]:
    return {
        "id": result.id,
        "имя_файла": result.file_name,
        "тип_документа": result.document_type,
        "уверенность_классификации": round(result.confidence * 100, 2),
        "сущности": [entity.to_dict() for entity in result.entities],
        "ключевые_слова": result.keywords,
        "группа": result.group_name,
        "фотография": result.photo_path or "",
        "ошибка": result.error or "",
    }


def export_csv(results: Iterable[DocumentResult], file_path: str | Path) -> Path:
    """Export result rows as Excel-friendly UTF-8 BOM CSV with semicolon delimiter."""
    path = Path(file_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    records = [_record(result) for result in results]
    fieldnames = [
        "id", "имя_файла", "тип_документа", "уверенность_классификации",
        "сущности", "ключевые_слова", "группа", "фотография", "ошибка",
    ]
    with path.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames, delimiter=";", extrasaction="ignore")
        writer.writeheader()
        for record in records:
            writer.writerow({
                **record,
                "сущности": json.dumps(record["сущности"], ensure_ascii=False),
                "ключевые_слова": ", ".join(record["ключевые_слова"]),
            })
    return path


def export_json(results: Iterable[DocumentResult], file_path: str | Path) -> Path:
    path = Path(file_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = [_record(result) for result in results]
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return path
