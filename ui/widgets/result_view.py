"""Document analysis result viewer with editable extracted entities."""

from __future__ import annotations

import html
import re

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QSizePolicy,
    QSplitter,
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
        self._photo_path: str | None = None

        self.title = QLabel("Выберите документ для просмотра результатов")
        self.title.setObjectName("sectionTitle")
        self.title.setWordWrap(True)

        self.photo = QLabel("Фотография не прикреплена")
        self.photo.setObjectName("photoPlaceholder")
        self.photo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.photo.setWordWrap(True)
        self.photo.setMinimumWidth(220)
        self.photo.setMaximumWidth(280)
        self.photo.setMinimumHeight(200)
        self.photo.setMaximumHeight(260)
        self.photo.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)

        self.classification = QTableWidget(0, 2)
        self.classification.setHorizontalHeaderLabels(["Тип документа", "Уверенность"])
        self.classification.horizontalHeader().setSectionResizeMode(
            0, QHeaderView.ResizeMode.Stretch
        )
        self.classification.horizontalHeader().setSectionResizeMode(
            1, QHeaderView.ResizeMode.ResizeToContents
        )
        self.classification.verticalHeader().setVisible(False)
        self.classification.setAlternatingRowColors(True)
        self.classification.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers
        )
        # было: ScrollBarAlwaysOff — убираем, по умолчанию AsNeeded
        self.classification.setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAsNeeded
        )
        self.classification.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred
        )

        self.entities = QTableWidget(0, 4)
        self.entities.setHorizontalHeaderLabels([
            "Тип сущности",
            "Значение (можно изменить)",
            "Фрагмент источника",
            "Уверенность",
        ])
        self.entities.horizontalHeader().setSectionResizeMode(
            0, QHeaderView.ResizeMode.ResizeToContents
        )
        self.entities.horizontalHeader().setSectionResizeMode(
            1, QHeaderView.ResizeMode.Stretch
        )
        self.entities.horizontalHeader().setSectionResizeMode(
            2, QHeaderView.ResizeMode.Stretch
        )
        self.entities.horizontalHeader().setSectionResizeMode(
            3, QHeaderView.ResizeMode.ResizeToContents
        )
        self.entities.verticalHeader().setVisible(False)
        self.entities.setAlternatingRowColors(True)
        self.entities.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )
        self.entities.setSelectionMode(
            QAbstractItemView.SelectionMode.ExtendedSelection
        )
        self.entities.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding
        )
        self.entities.cellChanged.connect(self._on_cell_changed)

        self.remove_entity_button = QPushButton("Удалить выбранную сущность")
        self.remove_entity_button.clicked.connect(self._remove_selected_entities)

        self.keywords = QLabel("—")
        self.keywords.setWordWrap(True)

        self.source_text = QTextEdit()
        self.source_text.setReadOnly(True)
        self.source_text.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding
        )

        top_left = QVBoxLayout()
        top_left.setSpacing(6)
        top_left.addWidget(self.title)
        classification_label = QLabel("Классификация документа")
        classification_label.setObjectName("sectionTitle")
        top_left.addWidget(classification_label)
        top_left.addWidget(self.classification)

        top_right = QVBoxLayout()
        top_right.setSpacing(6)
        top_right.addWidget(self.photo, alignment=Qt.AlignmentFlag.AlignTop)

        top = QHBoxLayout()
        top.setSpacing(12)
        top.addLayout(top_left, 1)
        top.addLayout(top_right, 0)

        entity_group = QGroupBox("Извлечённые сущности")
        entity_layout = QVBoxLayout(entity_group)
        entity_layout.setContentsMargins(10, 10, 10, 10)
        entity_layout.addWidget(self.entities)
        entity_layout.addWidget(
            self.remove_entity_button, alignment=Qt.AlignmentFlag.AlignRight
        )

        keywords_group = QGroupBox("Ключевые слова")
        keywords_layout = QVBoxLayout(keywords_group)
        keywords_layout.setContentsMargins(10, 10, 10, 10)
        keywords_layout.addWidget(self.keywords)

        source_group = QGroupBox(
            "Исходный текст с подсветкой найденных сущностей"
        )
        source_layout = QVBoxLayout(source_group)
        source_layout.setContentsMargins(10, 10, 10, 10)
        source_layout.addWidget(self.source_text)

        top_container = QWidget()
        top_container_layout = QVBoxLayout(top_container)
        top_container_layout.setContentsMargins(0, 0, 0, 0)
        top_container_layout.setSpacing(10)
        top_container_layout.addLayout(top)
        top_container_layout.addWidget(entity_group, 2)
        top_container_layout.addWidget(keywords_group, 0)

        splitter = QSplitter(Qt.Orientation.Vertical)
        splitter.setChildrenCollapsible(False)
        splitter.addWidget(top_container)
        splitter.addWidget(source_group)
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 2)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(8)
        root.addWidget(splitter, 1)

    def _fit_classification_table(self) -> None:
        table = self.classification
        table.resizeRowsToContents()
        header_height = table.horizontalHeader().height()
        rows_height = sum(
            table.rowHeight(row) for row in range(table.rowCount())
        )
        frame = table.frameWidth() * 2
        min_height = header_height + frame + 4
        full_height = min_height + rows_height
        table.setMinimumHeight(min_height)
        table.setMaximumHeight(full_height)

    def set_result(self, result: DocumentResult | None) -> None:
        self._result = result
        self._updating = True
        if result is None:
            self.title.setText("Выберите документ для просмотра результатов")
            self.classification.setRowCount(0)
            self._fit_classification_table()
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
            self.classification.setItem(
                row, 1, QTableWidgetItem(f"{confidence * 100:.1f}%")
            )
        self._fit_classification_table()

        self.entities.setRowCount(0)
        for entity in result.entities:
            row = self.entities.rowCount()
            self.entities.insertRow(row)
            type_item = QTableWidgetItem(
                ENTITY_LABELS.get(entity.type, entity.type)
            )
            type_item.setData(Qt.ItemDataRole.UserRole, entity.type)
            type_item.setFlags(type_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            value_item = QTableWidgetItem(entity.value)
            source_item = QTableWidgetItem(entity.source_text)
            source_item.setFlags(
                source_item.flags() & ~Qt.ItemFlag.ItemIsEditable
            )
            source_item.setToolTip(entity.source_text)
            confidence_item = QTableWidgetItem(
                f"{entity.confidence * 100:.0f}%"
            )
            confidence_item.setFlags(
                confidence_item.flags() & ~Qt.ItemFlag.ItemIsEditable
            )
            self.entities.setItem(row, 0, type_item)
            self.entities.setItem(row, 1, value_item)
            self.entities.setItem(row, 2, source_item)
            self.entities.setItem(row, 3, confidence_item)

        self.keywords.setText(
            " · ".join(result.keywords)
            if result.keywords
            else "Ключевые слова не найдены"
        )
        if result.error:
            self.source_text.setPlainText(result.error)
        elif result.extracted_text:
            self.source_text.setHtml(self._highlighted_html(result))
        else:
            self.source_text.setPlainText("Текст не найден")

        self._set_photo(result.photo_path)
        self._updating = False

    def _set_photo(self, path: str | None) -> None:
        self._photo_path = path
        self.photo.setPixmap(QPixmap())
        if not path:
            self.photo.setText("Фотография не прикреплена")
            return
        pixmap = QPixmap(path)
        if pixmap.isNull():
            self.photo.setText("Не удалось открыть фотографию")
            return
        self.photo.setText("")
        self.photo.setPixmap(
            pixmap.scaled(
                self.photo.width(),
                self.photo.height(),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        )

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        if self._photo_path:
            QTimer.singleShot(0, lambda: self._set_photo(self._photo_path))

    @staticmethod
    def _highlighted_html(result: DocumentResult) -> str:
        text = result.extracted_text
        terms = sorted(
            {entity.value for entity in result.entities if entity.value},
            key=len,
            reverse=True,
        )
        if not terms:
            return (
                "<pre style='white-space: pre-wrap; "
                "font-family: Segoe UI, sans-serif'>"
                + html.escape(text)
                + "</pre>"
            )
        pattern = re.compile(
            "|".join(re.escape(term) for term in terms), re.IGNORECASE
        )
        pieces: list[str] = []
        cursor = 0
        for match in pattern.finditer(text):
            pieces.append(html.escape(text[cursor:match.start()]))
            pieces.append(
                "<span style='background-color:#fff0bf; "
                "color:#533f03; font-weight:600'>"
                + html.escape(match.group())
                + "</span>"
            )
            cursor = match.end()
        pieces.append(html.escape(text[cursor:]))
        return (
            "<pre style='white-space: pre-wrap; "
            "font-family: Segoe UI, sans-serif'>"
            + "".join(pieces)
            + "</pre>"
        )

    def _on_cell_changed(self, row: int, column: int) -> None:
        if (
            self._updating
            or self._result is None
            or column != 1
            or row >= len(self._result.entities)
        ):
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
        rows = sorted(
            {
                index.row()
                for index in self.entities.selectionModel().selectedRows()
            },
            reverse=True,
        )
        if not rows:
            return
        for row in rows:
            if 0 <= row < len(self._result.entities):
                self._result.entities.pop(row)
        self.set_result(self._result)
        self.result_changed.emit(self._result)

    def current_result(self) -> DocumentResult | None:
        return self._result