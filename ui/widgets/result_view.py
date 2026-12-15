"""Document analysis result viewer with editable extracted entities."""

from __future__ import annotations

import html
import re

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QHeaderView,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from core.models import DocumentResult

ENTITY_LABELS = {
    "PER": "ФИО",
    "LOC": "Город",
    "ORG": "Организация",
    "DATE": "Дата",
    "CONTACT": "Контакт",
    "POSITION": "Желаемая должность",
    "SKILL": "Навык",
    "EDUCATION": "Образование",
    "EXPERIENCE": "Период работы",
}


class ResultView(QWidget):
    result_changed = Signal(object)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._result: DocumentResult | None = None
        self._updating = False

        self.title = QLabel("Выберите документ для просмотра результатов")
        self.title.setObjectName("sectionTitle")
        self.photo = QLabel("Фотография не прикреплена")
        self.photo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.photo.setMinimumSize(120, 140)
        self.photo.setMaximumSize(160, 180)
        self.photo.setStyleSheet("background: #f2f4f7; border: 1px solid #d9dee7; border-radius: 8px; color: #667085;")

        self.classification = QTableWidget(0, 2)
        self.classification.setHorizontalHeaderLabels(["Тип документа", "Уверенность"])
        self.classification.horizontalHeader().setStretchLastSection(True)
        self.classification.verticalHeader().setVisible(False)
        self.classification.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.classification.setMaximumHeight(125)

        self.entities = QTableWidget(0, 4)
        self.entities.setHorizontalHeaderLabels(["Тип сущности", "Значение (можно изменить)", "Фрагмент источника", "Уверенность"])
        self.entities.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.entities.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.entities.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.entities.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        self.entities.verticalHeader().setVisible(False)
        self.entities.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.entities.setSelectionMode(QTableWidget.SelectionMode.ExtendedSelection)
        self.entities.cellChanged.connect(self._on_cell_changed)

        self.remove_entity_button = QPushButton("Удалить выбранную сущность")
        self.remove_entity_button.clicked.connect(self._remove_selected_entities)
        self.keywords = QLabel("—")
        self.keywords.setWordWrap(True)
        self.source_text = QTextEdit()
        self.source_text.setReadOnly(True)
        self.source_text.setMinimumHeight(190)

        top = QGridLayout()
        top.addWidget(self.title, 0, 0)
        top.addWidget(self.photo, 0, 1, 3, 1)
        top.addWidget(QLabel("Классификация документа"), 1, 0)
        top.addWidget(self.classification, 2, 0)

        entity_group = QGroupBox("Извлечённые сущности")
        entity_layout = QVBoxLayout(entity_group)
        entity_layout.addWidget(self.entities)
        entity_layout.addWidget(self.remove_entity_button, alignment=Qt.AlignmentFlag.AlignRight)

        keywords_group = QGroupBox("Ключевые слова")
        keywords_layout = QVBoxLayout(keywords_group)
        keywords_layout.addWidget(self.keywords)

        source_group = QGroupBox("Исходный текст с подсветкой найденных сущностей")
        source_layout = QVBoxLayout(source_group)
        source_layout.addWidget(self.source_text)

        layout = QVBoxLayout(self)
        layout.addLayout(top)
        layout.addWidget(entity_group, 2)
        layout.addWidget(keywords_group)
        layout.addWidget(source_group, 2)

    def set_result(self, result: DocumentResult | None) -> None:
        self._result = result
        self._updating = True
        if result is None:
            self.title.setText("Выберите документ для просмотра результатов")
            self.classification.setRowCount(0)
            self.entities.setRowCount(0)
            self.keywords.setText("—")
            self.source_text.clear()
            self._set_photo(None)
            self._updating = False
            return

        self.title.setText(result.file_name)
        self.classification.setRowCount(0)
        for category, confidence in result.classification:
            row = self.classification.rowCount()
            self.classification.insertRow(row)
            self.classification.setItem(row, 0, QTableWidgetItem(category))
            self.classification.setItem(row, 1, QTableWidgetItem(f"{confidence * 100:.1f}%"))

        self.entities.setRowCount(0)
        for entity in result.entities:
            row = self.entities.rowCount()
            self.entities.insertRow(row)
            type_item = QTableWidgetItem(ENTITY_LABELS.get(entity.type, entity.type))
            type_item.setData(Qt.ItemDataRole.UserRole, entity.type)
            type_item.setFlags(type_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            value_item = QTableWidgetItem(entity.value)
            source_item = QTableWidgetItem(entity.source_text)
            source_item.setFlags(source_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            confidence_item = QTableWidgetItem(f"{entity.confidence * 100:.0f}%")
            confidence_item.setFlags(confidence_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.entities.setItem(row, 0, type_item)
            self.entities.setItem(row, 1, value_item)
            self.entities.setItem(row, 2, source_item)
            self.entities.setItem(row, 3, confidence_item)

        self.keywords.setText(" · ".join(result.keywords) if result.keywords else "Ключевые слова не найдены")
        if result.error:
            self.source_text.setPlainText(result.error)
        else:
            self.source_text.setHtml(self._highlighted_html(result))
        self._set_photo(result.photo_path)
        self._updating = False

    def _set_photo(self, path: str | None) -> None:
        self.photo.setPixmap(QPixmap())
        if not path:
            self.photo.setText("Фотография не прикреплена")
            return
        pixmap = QPixmap(path)
        if pixmap.isNull():
            self.photo.setText("Не удалось открыть фотографию")
            return
        self.photo.setText("")
        self.photo.setPixmap(pixmap.scaled(
            self.photo.size(), Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        ))

    @staticmethod
    def _highlighted_html(result: DocumentResult) -> str:
        text = result.extracted_text
        terms = sorted({entity.value for entity in result.entities if entity.value}, key=len, reverse=True)
        if not terms:
            return f"<pre style='white-space: pre-wrap; font-family: Segoe UI, sans-serif'>{html.escape(text)}</pre>"
        pattern = re.compile("|".join(re.escape(term) for term in terms), re.IGNORECASE)
        pieces: list[str] = []
        cursor = 0
        for match in pattern.finditer(text):
            pieces.append(html.escape(text[cursor:match.start()]))
            pieces.append(
                "<span style='background-color:#fff0bf; color:#533f03; font-weight:600'>"
                + html.escape(match.group()) + "</span>"
            )
            cursor = match.end()
        pieces.append(html.escape(text[cursor:]))
        return "<pre style='white-space: pre-wrap; font-family: Segoe UI, sans-serif'>" + "".join(pieces) + "</pre>"

    def _on_cell_changed(self, row: int, column: int) -> None:
        if self._updating or self._result is None or column != 1 or row >= len(self._result.entities):
            return
        item = self.entities.item(row, column)
        if item is None:
            return
        value = item.text().strip()
        if not value:
            self._updating = True
            item.setText(self._result.entities[row].value)
            self._updating = False
            return
        entity = self._result.entities[row]
        entity.value = value
        entity.is_edited = True
        self.result_changed.emit(self._result)
        self.source_text.setHtml(self._highlighted_html(self._result))

    def _remove_selected_entities(self) -> None:
        if self._result is None:
            return
        rows = sorted({index.row() for index in self.entities.selectionModel().selectedRows()}, reverse=True)
        if not rows:
            return
        for row in rows:
            if 0 <= row < len(self._result.entities):
                self._result.entities.pop(row)
        self.set_result(self._result)
        self.result_changed.emit(self._result)

    def current_result(self) -> DocumentResult | None:
        return self._result
