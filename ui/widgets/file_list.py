"""Widget for the batch of files waiting to be processed."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHeaderView, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget


class FileListWidget(QWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._paths: list[str] = []
        self.table = QTableWidget(0, 3, self)
        self.table.setHorizontalHeaderLabels(["Файл", "Формат", "Размер"])
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QTableWidget.SelectionMode.ExtendedSelection)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.table)

    def add_paths(self, paths: list[str]) -> None:
        for value in paths:
            path = Path(value)
            if str(path) in self._paths:
                continue
            self._paths.append(str(path))
            row = self.table.rowCount()
            self.table.insertRow(row)
            name_item = QTableWidgetItem(path.name)
            name_item.setData(Qt.ItemDataRole.UserRole, str(path))
            try:
                size = path.stat().st_size
                size_text = f"{size / 1024:.1f} КБ" if size < 1024 * 1024 else f"{size / (1024 * 1024):.1f} МБ"
            except OSError:
                size_text = "Недоступен"
            self.table.setItem(row, 0, name_item)
            self.table.setItem(row, 1, path.suffix.upper().lstrip("."))
            self.table.setItem(row, 2, size_text)

    def remove_selected(self) -> None:
        selected_rows = sorted({index.row() for index in self.table.selectionModel().selectedRows()}, reverse=True)
        for row in selected_rows:
            self.table.removeRow(row)
            if 0 <= row < len(self._paths):
                self._paths.pop(row)

    def clear(self) -> None:
        self._paths.clear()
        self.table.setRowCount(0)

    def paths(self) -> list[str]:
        return list(self._paths)

    def __len__(self) -> int:
        return len(self._paths)
