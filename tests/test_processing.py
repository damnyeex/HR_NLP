from pathlib import Path

from workers.processing_worker import process_files_sync


def test_batch_processing_returns_document_results(tmp_path: Path) -> None:
    resume = tmp_path / "resume.txt"
    resume.write_text(
        "Резюме\nИванов Иван Иванович\nЖелаемая должность: Python-разработчик\n"
        "Опыт работы: 2020 — 2024\nНавыки: Python, SQL, Docker, Git, Linux, REST API, PostgreSQL, pytest, Jira, Excel",
        encoding="utf-8",
    )
    progress = []
    emitted = []
    results = process_files_sync(
        [resume],
        progress_callback=lambda done, total: progress.append((done, total)),
        item_callback=emitted.append,
    )
    assert len(results) == 1
    assert results[0].classification[0][0] == "Резюме"
    assert len(results[0].keywords) >= 10
    assert emitted == results
    assert progress == [(1, 1)]
