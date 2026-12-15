# workers/ — фоновая обработка

**Владелец:** Dev 3 (UI/интеграция)

## Файлы
- `processing_worker.py` — `ProcessingWorker(QThread)` + `process_files_sync()`

## Контракт сигналов
- `progress(int, int)` — (done, total)
- `item_done(object)` — DocumentResult
- `finished_all(list)` — list[DocumentResult]
- `error(str)`

## Откат
Если QThread подводит — UI переключается на `process_files_sync()` одной строкой.