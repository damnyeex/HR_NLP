"""Application entry point."""

from __future__ import annotations

import logging
import sys
from logging.handlers import RotatingFileHandler

from core.storage.storage import get_data_dir, init_db


def configure_logging() -> None:
    log_path = get_data_dir() / "hrnlp.log"
    handler = RotatingFileHandler(log_path, maxBytes=1_000_000, backupCount=2, encoding="utf-8")
    formatter = logging.Formatter("%(asctime)s | %(levelname)s | %(name)s | %(message)s")
    handler.setFormatter(formatter)
    logging.basicConfig(level=logging.INFO, handlers=[handler])


def main() -> int:
    try:
        from PySide6.QtWidgets import QApplication, QMessageBox
    except ImportError:
        print("Не найден PySide6. Установите зависимости командой: pip install -e .", file=sys.stderr)
        return 1

    configure_logging()
    init_db()
    app = QApplication(sys.argv)
    app.setApplicationName("HR NLP")
    app.setOrganizationName("HRNLP")

    try:
        from ui.main_window import MainWindow
        window = MainWindow()
        window.show()
        return app.exec()
    except Exception as exc:
        logging.getLogger(__name__).exception("Не удалось запустить приложение")
        QMessageBox.critical(None, "Ошибка запуска", f"Не удалось запустить приложение.\n{exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
