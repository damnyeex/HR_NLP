"""Background batch processing for the desktop application."""

from __future__ import annotations

import logging
import threading
from pathlib import Path
from typing import Callable, Sequence

from core.extraction.parser import extract_text
from core.models import DocumentResult
from core.nlp.classifier import classify
from core.nlp.keywords import extract_keywords
from core.nlp.ner import extract_entities

LOGGER = logging.getLogger(__name__)
ProgressCallback = Callable[[int, int], None]
ItemCallback = Callable[[DocumentResult], None]


def process_files_sync(
    file_paths: Sequence[str | Path],
    photo_path: str | Path | None = None,
    cancel_event: threading.Event | None = None,
    progress_callback: ProgressCallback | None = None,
    item_callback: ItemCallback | None = None,
) -> list[DocumentResult]:
    """Process a list of files without touching the UI thread."""
    total = len(file_paths)
    results: list[DocumentResult] = []
    valid_texts: list[str] = []
    valid_results: list[DocumentResult] = []

    for index, value in enumerate(file_paths, start=1):
        if cancel_event is not None and cancel_event.is_set():
            break
        path = Path(value)
        extracted_text, error = extract_text(path)
        result = DocumentResult(
            file_name=path.name,
            file_path=str(path),
            extracted_text=extracted_text,
            photo_path=str(photo_path) if photo_path else None,
            error=error,
        )
        if not error:
            result.classification = classify(extracted_text)
            result.entities = extract_entities(extracted_text)
            valid_texts.append(extracted_text)
            valid_results.append(result)
        results.append(result)
        if progress_callback:
            progress_callback(index, total)

    if valid_texts:
        keyword_lists = extract_keywords(valid_texts, top_n=10)
        for result, keywords in zip(valid_results, keyword_lists):
            result.keywords = keywords

    if item_callback:
        for result in results:
            # Persist every document completed before cancellation was requested.
            item_callback(result)
    return results


try:
    from PySide6.QtCore import QThread, Signal
    from core.storage.storage import save_result

    class ProcessingWorker(QThread):
        progress = Signal(int, int)
        item_done = Signal(object)
        finished_all = Signal(list)
        error = Signal(str)

        def __init__(self, file_paths: Sequence[str | Path], photo_path: str | Path | None = None) -> None:
            super().__init__()
            self.file_paths = list(file_paths)
            self.photo_path = photo_path
            self._cancel_event = threading.Event()

        def cancel(self) -> None:
            self._cancel_event.set()

        @property
        def was_cancelled(self) -> bool:
            return self._cancel_event.is_set()

        def run(self) -> None:
            try:
                def persist_and_emit(result: DocumentResult) -> None:
                    save_result(result)
                    self.item_done.emit(result)

                results = process_files_sync(
                    self.file_paths,
                    photo_path=self.photo_path,
                    cancel_event=self._cancel_event,
                    progress_callback=lambda done, total: self.progress.emit(done, total),
                    item_callback=persist_and_emit,
                )
                self.finished_all.emit(results)
            except Exception as exc:  # Keep the worker boundary safe for Qt.
                LOGGER.exception("Ошибка пакетной обработки")
                self.error.emit("Не удалось завершить обработку. Проверьте файлы и повторите попытку.")

except ImportError:  # Allows importing the core pipeline without installing the UI toolkit.
    class ProcessingWorker:  # type: ignore[no-redef]
        def __init__(self, *_args: object, **_kwargs: object) -> None:
            raise RuntimeError("Для запуска настольного интерфейса установите PySide6.")
