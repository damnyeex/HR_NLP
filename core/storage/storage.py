"""SQLite persistence and local file management."""

from __future__ import annotations

import json
import logging
import shutil
import sqlite3
from pathlib import Path
from typing import Iterable

from core.models import DocumentResult

LOGGER = logging.getLogger(__name__)


def get_data_dir() -> Path:
    """Return the per-user local application directory."""
    try:
        from platformdirs import user_data_dir
        directory = Path(user_data_dir("HRNLP"))
    except ImportError:  # pragma: no cover - minimal fallback
        import os
        if os.name == "nt":
            directory = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "HRNLP"
        else:
            directory = Path.home() / ".local" / "share" / "HRNLP"
    directory.mkdir(parents=True, exist_ok=True)
    return directory


def get_database_path(db_path: str | Path | None = None) -> Path:
    if db_path is not None:
        path = Path(db_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        return path
    return get_data_dir() / "hrnlp.sqlite"


def _get_connection(db_path: str | Path | None = None) -> sqlite3.Connection:
    path = get_database_path(db_path)
    connection = sqlite3.connect(path, timeout=30)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def init_db(db_path: str | Path | None = None) -> Path:
    """Create/update the local SQLite schema and return the database path."""
    path = get_database_path(db_path)
    with _get_connection(path) as connection:
        connection.execute("PRAGMA journal_mode = WAL")
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS documents (
                id TEXT PRIMARY KEY,
                file_name TEXT NOT NULL,
                stored_path TEXT NOT NULL,
                photo_path TEXT,
                extracted_text TEXT NOT NULL DEFAULT '',
                result_json TEXT NOT NULL,
                error TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        connection.execute("CREATE INDEX IF NOT EXISTS idx_documents_updated ON documents(updated_at DESC)")
    return path


def _document_folder(db_path: str | Path | None = None) -> Path:
    folder = get_database_path(db_path).parent / "documents"
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def _photo_folder(db_path: str | Path | None = None) -> Path:
    folder = get_database_path(db_path).parent / "photos"
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def _copy_to_local(source_value: str | None, target_folder: Path, stem: str) -> str | None:
    if not source_value:
        return None
    source = Path(source_value)
    if not source.exists() or not source.is_file():
        return str(source) if source_value else None
    target_folder.mkdir(parents=True, exist_ok=True)
    target = target_folder / f"{stem}{source.suffix.lower()}"
    try:
        if source.resolve() != target.resolve():
            shutil.copy2(source, target)
        return str(target)
    except OSError as exc:
        LOGGER.warning("Не удалось скопировать локальный файл %s: %s", source.name, type(exc).__name__)
        return str(source)


def save_result(
    result: DocumentResult,
    db_path: str | Path | None = None,
    *,
    copy_files: bool = True,
) -> None:
    """Insert or update a result, copying source files into local app storage."""
    init_db(db_path)
    if copy_files:
        result.file_path = _copy_to_local(result.file_path, _document_folder(db_path), result.id) or result.file_path
        result.photo_path = _copy_to_local(result.photo_path, _photo_folder(db_path), result.id)

    payload = json.dumps(result.to_dict(), ensure_ascii=False)
    from datetime import datetime, timezone

    updated_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with _get_connection(db_path) as connection:
        existing = connection.execute("SELECT created_at FROM documents WHERE id = ?", (result.id,)).fetchone()
        created_at = existing["created_at"] if existing else result.processed_at
        connection.execute(
            """
            INSERT INTO documents (
                id, file_name, stored_path, photo_path, extracted_text,
                result_json, error, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                file_name = excluded.file_name,
                stored_path = excluded.stored_path,
                photo_path = excluded.photo_path,
                extracted_text = excluded.extracted_text,
                result_json = excluded.result_json,
                error = excluded.error,
                updated_at = excluded.updated_at
            """,
            (
                result.id, result.file_name, result.file_path, result.photo_path,
                result.extracted_text, payload, result.error, created_at, updated_at,
            ),
        )


def load_results(db_path: str | Path | None = None) -> list[DocumentResult]:
    """Load persisted results in reverse chronological order."""
    init_db(db_path)
    with _get_connection(db_path) as connection:
        rows = connection.execute("SELECT result_json FROM documents ORDER BY updated_at DESC").fetchall()
    results: list[DocumentResult] = []
    for row in rows:
        try:
            result = DocumentResult.from_dict(json.loads(row["result_json"]))
            results.append(result)
        except (json.JSONDecodeError, TypeError, ValueError, KeyError) as exc:
            LOGGER.warning("Пропущена повреждённая запись SQLite: %s", type(exc).__name__)
    return results


def get_result(document_id: str, db_path: str | Path | None = None) -> DocumentResult | None:
    init_db(db_path)
    with _get_connection(db_path) as connection:
        row = connection.execute("SELECT result_json FROM documents WHERE id = ?", (document_id,)).fetchone()
    if not row:
        return None
    try:
        return DocumentResult.from_dict(json.loads(row["result_json"]))
    except (json.JSONDecodeError, TypeError, ValueError):
        return None


def save_photo(document_id: str, photo_path: str | Path,
               db_path: str | Path | None = None) -> DocumentResult | None:
    """Attach a validated photo path to a persisted document."""
    result = get_result(document_id, db_path)
    if result is None:
        return None
    photo = Path(photo_path)
    if photo.suffix.lower() not in {".jpg", ".jpeg", ".png"}:
        raise ValueError("Поддерживаются только фотографии JPG и PNG.")
    if not photo.is_file():
        raise ValueError("Файл фотографии не найден.")
    if photo.stat().st_size > 5 * 1024 * 1024:
        raise ValueError("Размер фотографии превышает 5 МБ.")
    result.photo_path = str(photo)
    save_result(result, db_path)
    return result


def delete_result(document_id: str, db_path: str | Path | None = None,
                  *, delete_local_files: bool = True) -> bool:
    """Delete a stored document and optionally its copied source/photo files."""
    result = get_result(document_id, db_path)
    if result is None:
        return False
    with _get_connection(db_path) as connection:
        connection.execute("DELETE FROM documents WHERE id = ?", (document_id,))
    if delete_local_files:
        for value in (result.file_path, result.photo_path):
            if value:
                path = Path(value)
                try:
                    if path.is_file() and path.parent in {_document_folder(db_path), _photo_folder(db_path)}:
                        path.unlink(missing_ok=True)
                except OSError:
                    LOGGER.warning("Не удалось удалить локальный файл %s", path.name)
    return True


def save_results(results: Iterable[DocumentResult], db_path: str | Path | None = None) -> None:
    for result in results:
        save_result(result, db_path)
