"""Main PySide6 window for the HR NLP desktop MVP."""

from __future__ import annotations

import logging
from pathlib import Path

from PySide6.QtCore import QSettings, Qt
from PySide6.QtGui import QAction, QIcon, QKeySequence, QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFileDialog,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QProgressBar,
    QSizePolicy,
    QTabWidget,
    QTableWidget,
    QTableWidgetItem,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
    QInputDialog,
)

from core.grouping.grouping import group_by_position
from core.models import DocumentResult
from core.storage.export import export_csv, export_json
from core.storage.storage import delete_result, init_db, load_results, save_photo, save_result
from ui.widgets.file_list import FileListWidget
from ui.widgets.result_view import ResultView
from workers.processing_worker import ProcessingWorker

LOGGER = logging.getLogger(__name__)
SUPPORTED_FILTER = "Документы (*.pdf *.docx *.txt)"
PHOTO_FILTER = "Фотографии (*.jpg *.jpeg *.png)"


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        init_db()
        self.setWindowTitle("HR NLP — анализ кадровых документов")
        self.resize(1240, 820)
        self.setMinimumSize(980, 680)
        self.results: list[DocumentResult] = load_results()
        self.current_document_id: str | None = None
        self.worker: ProcessingWorker | None = None

        self.settings = QSettings("HRNLP", "HRNLP")
        self.tabs = QTabWidget()
        self.setCentralWidget(self.tabs)
        self._build_import_tab()
        self._build_documents_tab()
        self._build_details_tab()
        self._build_groups_tab()
        self._build_export_tab()
        self._build_menu()
        self._apply_styles()
        self._refresh_documents()
        self._refresh_groups()

    def _build_menu(self) -> None:
        file_menu = self.menuBar().addMenu("Файл")

        add_action = QAction("Добавить документы…", self)
        add_action.setShortcut(QKeySequence("Ctrl+O"))
        add_action.triggered.connect(self._choose_files)
        file_menu.addAction(add_action)

        export_action = QAction("Экспортировать результаты…", self)
        export_action.setShortcut(QKeySequence("Ctrl+E"))
        export_action.triggered.connect(self._export_both)
        file_menu.addAction(export_action)

        process_action = QAction("Запустить обработку", self)
        process_action.setShortcut(QKeySequence("F5"))
        process_action.triggered.connect(self._start_processing)
        file_menu.addAction(process_action)

        file_menu.addSeparator()
        exit_action = QAction("Выход", self)
        exit_action.triggered.connect(self.close)
        file_menu.addAction(exit_action)

    def _build_import_tab(self) -> None:
        page = QWidget()
        layout = QVBoxLayout(page)
        heading = QLabel("Импорт документов")
        heading.setObjectName("pageTitle")
        description = QLabel(
            "Добавьте одно или несколько резюме и кадровых документов. "
            "Обработка выполняется локально на этом компьютере. Поддерживаются PDF, DOCX и TXT."
        )
        description.setWordWrap(True)
        layout.addWidget(heading)
        layout.addWidget(description)

        self.empty_files_label = QLabel(
            "Файлы ещё не добавлены. Нажмите «Добавить документы» или «Добавить папку»."
        )
        self.empty_files_label.setObjectName("mutedLabel")
        self.empty_files_label.setWordWrap(True)
        self.empty_files_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.empty_files_label)

        controls = QHBoxLayout()
        self.add_files_button = QPushButton("Добавить документы")
        self.add_files_button.clicked.connect(self._choose_files)
        self.add_folder_button = QPushButton("Добавить папку")
        self.add_folder_button.clicked.connect(self._choose_folder)
        self.remove_files_button = QPushButton("Удалить выбранные")
        self.remove_files_button.clicked.connect(self.file_list_remove_selected)
        controls.addWidget(self.add_files_button)
        controls.addWidget(self.add_folder_button)
        controls.addWidget(self.remove_files_button)
        controls.addStretch(1)
        layout.addLayout(controls)

        self.file_list = FileListWidget()
        self.file_list.table.itemSelectionChanged.connect(
            self._update_remove_button
        )
        layout.addWidget(self.file_list, 1)

        footer = QHBoxLayout()
        self.import_status = QLabel("Документы не выбраны")
        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.progress.setMaximumWidth(260)
        self.cancel_button = QPushButton("Отменить")
        self.cancel_button.setEnabled(False)
        self.cancel_button.clicked.connect(self._cancel_processing)
        self.process_button = QPushButton("Запустить обработку")
        self.process_button.setObjectName("primaryButton")
        self.process_button.clicked.connect(self._start_processing)
        self.remove_files_button.setEnabled(False)
        footer.addWidget(self.import_status, 1)
        footer.addWidget(self.progress)
        footer.addWidget(self.cancel_button)
        footer.addWidget(self.process_button)
        layout.addLayout(footer)
        self.tabs.addTab(page, "Импорт")

    def _build_documents_tab(self) -> None:
        page = QWidget()
        layout = QVBoxLayout(page)
        heading = QLabel("Документы")
        heading.setObjectName("pageTitle")
        layout.addWidget(heading)
        self.empty_documents_label = QLabel(
            "Документов пока нет. Перейдите на вкладку «Импорт» и добавьте файлы."
        )
        self.empty_documents_label.setObjectName("mutedLabel")
        self.empty_documents_label.setWordWrap(True)
        self.empty_documents_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.empty_documents_label)
        self.documents_table = QTableWidget(0, 7)
        self.documents_table.setHorizontalHeaderLabels([
            "Фото", "Документ", "Тип", "Уверенность", "Должность", "Ключевые слова", "Статус",
        ])
        self.documents_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.documents_table.horizontalHeader().setSectionResizeMode(5, QHeaderView.ResizeMode.Stretch)
        for column in (0, 2, 3, 4, 6):
            self.documents_table.horizontalHeader().setSectionResizeMode(column, QHeaderView.ResizeMode.ResizeToContents)
        self.documents_table.verticalHeader().setVisible(False)
        self.documents_table.setAlternatingRowColors(True)
        self.documents_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.documents_table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.documents_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.documents_table.cellDoubleClicked.connect(self._open_document_from_table)
        self.documents_table.itemSelectionChanged.connect(
            self._update_document_buttons
        )
        layout.addWidget(self.documents_table, 1)
        controls = QHBoxLayout()
        self.open_document_button = QPushButton("Открыть детали")
        self.open_document_button.clicked.connect(self._open_selected_document)
        self.delete_document_button = QPushButton("Удалить документ")
        self.delete_document_button.clicked.connect(self._delete_selected_document)
        self.open_document_button.setEnabled(False)
        self.delete_document_button.setEnabled(False)
        controls.addWidget(self.open_document_button)
        controls.addWidget(self.delete_document_button)
        controls.addStretch(1)
        layout.addLayout(controls)
        self.tabs.addTab(page, "Документы")

    def _build_details_tab(self) -> None:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(10)

        heading = QLabel("Детали документа")
        heading.setObjectName("pageTitle")
        description = QLabel(
            "Проверьте классификацию, извлечённые сущности и ключевые слова. "
            "Правки сохраняются локально на этом компьютере."
        )
        description.setWordWrap(True)
        layout.addWidget(heading)
        layout.addWidget(description)

        controls = QHBoxLayout()
        controls.setSpacing(8)

        self.details_photo_button = QPushButton("Прикрепить фотографию")
        self.details_photo_button.clicked.connect(self._attach_photo)
        self.details_save_button = QPushButton("Сохранить правки")
        self.details_save_button.clicked.connect(self._save_current_result)

        self.details_status = QLabel("Документ не выбран")
        self.details_status.setObjectName("mutedLabel")

        self.details_photo_button.setEnabled(False)
        self.details_save_button.setEnabled(False)

        controls.addWidget(self.details_photo_button)
        controls.addWidget(self.details_save_button)
        controls.addWidget(self.details_status, 1)
        layout.addLayout(controls)

        self.result_view = ResultView()
        self.result_view.result_changed.connect(self._on_result_changed)
        self.result_view.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Expanding,
        )
        layout.addWidget(self.result_view, 1)

        self.tabs.addTab(page, "Детали документа")

    def _build_groups_tab(self) -> None:
        page = QWidget()
        layout = QVBoxLayout(page)
        heading = QLabel("Группы кандидатов")
        heading.setObjectName("pageTitle")
        description = QLabel(
            "По умолчанию резюме объединяются по нормализованной желаемой должности. "
            "Порядок внутри группы учитывает совпадение навыков и уверенность извлечения."
        )
        description.setWordWrap(True)
        layout.addWidget(heading)
        layout.addWidget(description)
        self.groups_tree = QTreeWidget()
        self.groups_tree.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.groups_tree.setHeaderLabels(["Группа / документ", "Навыки", "Релевантность"])
        header = self.groups_tree.header()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.groups_tree.itemDoubleClicked.connect(self._open_group_item)
        self.groups_tree.setAlternatingRowColors(True)
        layout.addWidget(self.groups_tree, 1)
        controls = QHBoxLayout()
        self.merge_groups_button = QPushButton("Объединить выбранные группы")
        self.merge_groups_button.clicked.connect(self._merge_selected_groups)
        self.split_group_button = QPushButton("Отделить выбранный документ")
        self.split_group_button.clicked.connect(self._split_selected_document)
        controls.addWidget(self.merge_groups_button)
        controls.addWidget(self.split_group_button)
        controls.addStretch(1)
        layout.addLayout(controls)
        self.tabs.addTab(page, "Группы")

    def _build_export_tab(self) -> None:
        page = QWidget()
        layout = QVBoxLayout(page)
        heading = QLabel("Экспорт результатов")
        heading.setObjectName("pageTitle")
        description = QLabel(
            "Выгрузите обработанные документы, классификацию, извлечённые сущности, "
            "ключевые слова и группы в CSV или JSON. CSV сохраняется в UTF-8 с BOM "
            "и разделителем «;» для корректного открытия в Excel."
        )
        description.setWordWrap(True)
        layout.addWidget(heading)
        layout.addWidget(description)
        summary = QGroupBox("Состав экспорта")
        summary_layout = QVBoxLayout(summary)
        summary_layout.addWidget(QLabel(
            "• имя исходного файла и тип документа;\n"
            "• уверенность классификации;\n"
            "• сущности HR-профиля с исходными фрагментами;\n"
            "• ключевые слова и группа кандидата."
        ))
        layout.addWidget(summary)
        self.export_count_label = QLabel()
        layout.addWidget(self.export_count_label)
        export_controls = QHBoxLayout()
        self.export_csv_button = QPushButton("Экспорт CSV")
        self.export_csv_button.clicked.connect(self._export_csv)
        self.export_json_button = QPushButton("Экспорт JSON")
        self.export_json_button.clicked.connect(self._export_json)
        self.export_both_button = QPushButton("Экспортировать оба формата")
        self.export_both_button.setObjectName("primaryButton")
        self.export_both_button.clicked.connect(self._export_both)
        export_controls.addWidget(self.export_csv_button)
        export_controls.addWidget(self.export_json_button)
        export_controls.addWidget(self.export_both_button)
        self.export_csv_button.setEnabled(False)
        self.export_json_button.setEnabled(False)
        self.export_both_button.setEnabled(False)
        export_controls.addStretch(1)
        layout.addLayout(export_controls)
        layout.addStretch(1)
        self.tabs.addTab(page, "Экспорт")

    def _apply_styles(self) -> None:
        self.setStyleSheet("""
            QMainWindow, QWidget { background: #f7f8fa; color: #17212f; font-family: 'Segoe UI'; font-size: 11pt; }
            QTabWidget::pane { border: 1px solid #dfe4ec; background: white; border-radius: 8px; }
            QTabBar::tab { background: #edf0f5; padding: 10px 20px; margin-right: 3px; border-top-left-radius: 6px; border-top-right-radius: 6px; }
            QTabBar::tab:selected { background: white; color: #174ea6; font-weight: 600; }
            QPushButton { background: white; border: 1px solid #cbd3df; border-radius: 6px; padding: 8px 13px; }
            QPushButton:hover { background: #f0f4fa; }
            QPushButton:disabled { color: #98a2b3; background: #f2f4f7; }
            QPushButton#primaryButton { color: white; background: #245db5; border-color: #245db5; font-weight: 600; }
            QPushButton#primaryButton:hover { background: #1d4e9a; }
            QLabel#pageTitle { font-size: 18pt; font-weight: 650; color: #17212f; padding: 4px 0; }
            QLabel#sectionTitle { font-size: 11pt; font-weight: 600; }
            QTableWidget, QTreeWidget, QTextEdit { background: white; border: 1px solid #dfe4ec; border-radius: 6px; gridline-color: #edf0f4; }
            QHeaderView::section { background: #f0f3f8; padding: 8px; border: none; border-bottom: 1px solid #dfe4ec; font-weight: 600; }
            QGroupBox { font-weight: 600; border: 1px solid #dfe4ec; border-radius: 7px; margin-top: 14px; padding: 14px 10px 10px 10px; background: white; }
            QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 4px; }
            QProgressBar { border: 1px solid #cbd3df; border-radius: 5px; background: white; text-align: center; height: 18px; }
            QProgressBar::chunk { background: #4b83ce; border-radius: 4px; }
            QTableWidget::item { padding: 6px 8px; }
            QTableWidget { alternate-background-color: #fafbfd; } 
            QLabel#mutedLabel { color: #667085; } 
            QLabel#photoPlaceholder {border: 1px dashed #cbd3df; border-radius: 8px; color: #667085; padding: 12px; } 
        """)

    def _choose_files(self) -> None:
        paths, _ = QFileDialog.getOpenFileNames(
            self, "Выберите документы", "", SUPPORTED_FILTER
        )
        if paths:
            warnings = self.file_list.add_paths(paths)
            if warnings:
                QMessageBox.warning(
                    self, "Импорт документов", "\n".join(warnings)
                )
            self._update_file_list_hint()
            self.import_status.setText(
                f"Выбрано документов: {len(self.file_list)}"
            )

    def file_list_remove_selected(self) -> None:
        self.file_list.remove_selected()
        self._update_file_list_hint()
        self.import_status.setText(
            f"Выбрано документов: {len(self.file_list)}"
            if len(self.file_list)
            else "Документы не выбраны"
        )

    def _choose_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(
            self, "Выберите папку с документами"
        )
        if not folder:
            return
        supported = {".pdf", ".docx", ".txt"}
        try:
            paths = [
                str(path)
                for path in sorted(Path(folder).rglob("*"))
                if path.is_file() and path.suffix.lower() in supported
            ]
        except OSError as exc:
            QMessageBox.warning(
                self,
                "Импорт папки",
                f"Не удалось прочитать папку: {exc}. Проверьте права доступа.",
            )
            return
        if not paths:
            QMessageBox.information(
                self,
                "Импорт папки",
                "В выбранной папке не найдены PDF, DOCX или TXT файлы. "
                "Добавьте файлы вручную.",
            )
            return
        warnings = self.file_list.add_paths(paths)
        if warnings:
            QMessageBox.warning(self, "Импорт документов", "\n".join(warnings))
        self._update_file_list_hint()
        self.import_status.setText(
            f"Выбрано документов: {len(self.file_list)}"
        )

    def _start_processing(self) -> None:
        paths = self.file_list.paths()
        if not paths:
            QMessageBox.information(self, "Импорт документов", "Сначала добавьте хотя бы один документ.")
            return
        if self.worker is not None and self.worker.isRunning():
            return
        self.worker = ProcessingWorker(paths)
        self.worker.progress.connect(self._on_progress)
        self.worker.item_done.connect(self._on_item_done)
        self.worker.finished_all.connect(self._on_processing_finished)
        self.worker.error.connect(self._on_worker_error)
        self.worker.finished.connect(self._on_worker_thread_finished)
        self.process_button.setEnabled(False)
        self.cancel_button.setEnabled(True)
        self.add_files_button.setEnabled(False)
        self.add_folder_button.setEnabled(False)
        self.remove_files_button.setEnabled(False)
        self.progress.setValue(0)
        self.progress.setMaximum(100)
        self.import_status.setText("Обработка документов…")
        self.statusBar().showMessage("Обработка документов…")
        self.worker.start()

    def _on_progress(self, done: int, total: int) -> None:
        self.progress.setValue(int(done * 100 / max(total, 1)))
        self.statusBar().showMessage(
            f"Обработано файлов: {done} из {total}"
        )

    def _on_item_done(self, result: DocumentResult) -> None:
        existing_index = next((index for index, value in enumerate(self.results) if value.id == result.id), None)
        if existing_index is None:
            self.results.insert(0, result)
        else:
            self.results[existing_index] = result
        self._refresh_documents()
        self._refresh_groups()

    def _on_processing_finished(self, processed: list) -> None:
        # The worker persists each item before emitting item_done. Reloading here
        # also covers a cancellation that occurred during the batch.
        was_cancelled = self.worker.was_cancelled if self.worker is not None else False
        self.results = load_results()
        self._refresh_documents()
        self._refresh_groups()
        self._refresh_export_count()
        self.process_button.setEnabled(True)
        self.cancel_button.setEnabled(False)
        self.add_files_button.setEnabled(True)
        self.add_folder_button.setEnabled(True)
        self.remove_files_button.setEnabled(True)
        if was_cancelled:
            self.import_status.setText(f"Обработка отменена. Завершено файлов в текущем пакете: {len(processed)}")
        else:
            self.import_status.setText(f"Обработка завершена. В базе документов: {len(self.results)}")
        self.file_list.clear()
        self._update_file_list_hint()
        self.statusBar().showMessage(
            f"Обработка завершена. Документов в хранилище: {len(self.results)}",
            5000,
        )

    def _on_worker_error(self, message: str) -> None:
        self.process_button.setEnabled(True)
        self.cancel_button.setEnabled(False)
        self.add_files_button.setEnabled(True)
        self.add_folder_button.setEnabled(True)
        self.remove_files_button.setEnabled(True)
        self.import_status.setText("Возникла ошибка обработки")
        QMessageBox.critical(self, "Ошибка обработки", message)
        self.statusBar().showMessage("Ошибка обработки", 5000)

    def _on_worker_thread_finished(self) -> None:
        worker = self.worker
        self.worker = None
        if worker is not None:
            worker.deleteLater()

    def _cancel_processing(self) -> None:
        if self.worker is not None and self.worker.isRunning():
            self.worker.cancel()
            self.cancel_button.setEnabled(False)
            self.import_status.setText("Отмена запрошена. Завершается текущий документ…")

    def _refresh_documents(self) -> None:
        self.documents_table.setRowCount(0)
        for result in self.results:
            row = self.documents_table.rowCount()
            self.documents_table.insertRow(row)
            position = next((entity.value for entity in result.entities if entity.type == "POSITION"), "—")
            status = result.error or ("Готово" if result.extracted_text else "Нет текста")
            photo_item = QTableWidgetItem()
            photo_item.setText("Есть" if result.photo_path else "—")
            if result.photo_path:
                photo_pixmap = QPixmap(result.photo_path)
                if not photo_pixmap.isNull():
                    photo_item.setIcon(QIcon(photo_pixmap.scaled(
                        36, 36, Qt.AspectRatioMode.KeepAspectRatio,
                        Qt.TransformationMode.SmoothTransformation,
                    )))
                    photo_item.setText("")
            self.documents_table.setItem(row, 0, photo_item)
            values = [
                result.file_name,
                result.document_type,
                f"{result.confidence * 100:.1f}%"
                if result.classification
                else "—",
                position,
                ", ".join(result.keywords[:6]),
                status,
            ]
            for offset, value in enumerate(values, start=1):
                item = QTableWidgetItem(str(value))
                if offset == 1:
                    item.setData(Qt.ItemDataRole.UserRole, result.id)
                if offset == 5:
                    item.setToolTip(", ".join(result.keywords))
                if offset == 6:
                    item.setToolTip(status)
                self.documents_table.setItem(row, offset, item)

            self.documents_table.resizeRowsToContents()
            self.empty_documents_label.setVisible(len(self.results) == 0)
            self._update_document_buttons()
            self._refresh_export_count()

    def _refresh_export_count(self) -> None:
        has_data = len(self.results) > 0
        if hasattr(self, "export_count_label"):
            self.export_count_label.setText(
                f"Документов в локальном хранилище: {len(self.results)}"
            )
        if hasattr(self, "export_csv_button"):
            self.export_csv_button.setEnabled(has_data)
            self.export_json_button.setEnabled(has_data)
            self.export_both_button.setEnabled(has_data)

    def _selected_document(self) -> DocumentResult | None:
        selected = self.documents_table.selectionModel().selectedRows()
        if not selected:
            return None
        item = self.documents_table.item(selected[0].row(), 1)
        if item is None:
            return None
        identifier = item.data(Qt.ItemDataRole.UserRole)
        return next((result for result in self.results if result.id == identifier), None)

    def _open_document_from_table(self, row: int, _column: int) -> None:
        item = self.documents_table.item(row, 1)
        if item is not None:
            identifier = item.data(Qt.ItemDataRole.UserRole)
            result = next((value for value in self.results if value.id == identifier), None)
            if result:
                self._show_result(result)

    def _open_selected_document(self) -> None:
        result = self._selected_document()
        if result is None:
            QMessageBox.information(self, "Документы", "Выберите документ в таблице.")
            return
        self._show_result(result)

    def _show_result(self, result: DocumentResult) -> None:
        self.current_document_id = result.id
        self.result_view.set_result(result)
        self.details_status.setText(f"Документ: {result.file_name}")
        self.details_photo_button.setEnabled(True)
        self.details_save_button.setEnabled(True)
        self.tabs.setCurrentIndex(2)

    def _delete_selected_document(self) -> None:
        result = self._selected_document()
        if result is None:
            QMessageBox.information(self, "Документы", "Выберите документ для удаления.")
            return
        answer = QMessageBox.question(
            self, "Удаление документа",
            f"Удалить «{result.file_name}» и локальную копию файла?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        delete_result(result.id)
        self.results = [value for value in self.results if value.id != result.id]
        if self.current_document_id == result.id:
            self.current_document_id = None
            self.result_view.set_result(None)
            self.details_status.setText("Документ не выбран")
            self.details_photo_button.setEnabled(False)
            self.details_save_button.setEnabled(False)
        self._refresh_documents()
        self._refresh_groups()

    def _on_result_changed(self, result: DocumentResult) -> None:
        save_result(result)
        self.results = [result if value.id == result.id else value for value in self.results]
        self._refresh_documents()
        self._refresh_groups()

    def _save_current_result(self) -> None:
        result = self.result_view.current_result()
        if result is None:
            QMessageBox.information(self, "Детали документа", "Сначала выберите документ.")
            return
        self._on_result_changed(result)
        QMessageBox.information(self, "Сохранение", "Правки сохранены локально.")
        self.statusBar().showMessage("Правки сохранены", 3000)

    def _attach_photo(self) -> None:
        result = self.result_view.current_result()
        if result is None:
            QMessageBox.information(self, "Фотография кандидата", "Сначала откройте карточку документа.")
            return
        path, _ = QFileDialog.getOpenFileName(self, "Выберите фотографию кандидата", "", PHOTO_FILTER)
        if not path:
            return
        try:
            photo = Path(path)
            if photo.suffix.lower() not in {".jpg", ".jpeg", ".png"}:
                raise ValueError(
                    "Поддерживаются только фотографии JPG и PNG. Выберите другой файл."
                )
            if photo.stat().st_size > 5 * 1024 * 1024:
                raise ValueError(
                    "Размер фотографии превышает 5 МБ. Выберите файл меньше."
                )
            from PySide6.QtGui import QPixmap
            if QPixmap(path).isNull():
                raise ValueError(
                    "Фотография повреждена или не может быть открыта. "
                    "Попробуйте другой файл."
                )
            updated = save_photo(result.id, path)
            if updated is not None:
                self.results = [updated if value.id == updated.id else value for value in self.results]
                self.result_view.set_result(updated)
                self._refresh_documents()
                self._refresh_groups()
        except (OSError, ValueError) as exc:
            QMessageBox.warning(self, "Не удалось прикрепить фотографию", str(exc))

    def _refresh_groups(self) -> None:
        if not hasattr(self, "groups_tree"):
            return
        self.groups_tree.clear()
        groups = group_by_position(self.results)
        for group_name, documents in groups.items():
            skills: set[str] = set()
            for result in documents:
                skills.update(entity.value for entity in result.entities if entity.type == "SKILL")
            root = QTreeWidgetItem([group_name, f"{len(skills)} навыков", f"{len(documents)} документов"])
            root.setData(0, Qt.ItemDataRole.UserRole, {"group": group_name})
            self.groups_tree.addTopLevelItem(root)
            for result in documents:
                document_skills = [entity.value for entity in result.entities if entity.type == "SKILL"]
                child = QTreeWidgetItem([
                    result.file_name,
                    ", ".join(document_skills[:5]) or "Навыки не найдены",
                    f"{result.confidence * 100:.0f}%",
                ])
                if result.photo_path:
                    photo_pixmap = QPixmap(result.photo_path)
                    if not photo_pixmap.isNull():
                        child.setIcon(0, QIcon(photo_pixmap.scaled(
                            24, 24, Qt.AspectRatioMode.KeepAspectRatio,
                            Qt.TransformationMode.SmoothTransformation,
                        )))
                child.setData(0, Qt.ItemDataRole.UserRole, {"document_id": result.id})
                root.setToolTip(
                    1, ", ".join(sorted(skills)) or "Навыки не найдены"
                )
                ...
                child.setToolTip(
                    1, ", ".join(document_skills) or "Навыки не найдены"
                )
                root.addChild(child)
            root.setExpanded(True)
        self.groups_tree.resizeColumnToContents(1)

    def _open_group_item(self, item: QTreeWidgetItem, _column: int) -> None:
        data = item.data(0, Qt.ItemDataRole.UserRole) or {}
        identifier = data.get("document_id")
        if identifier:
            result = next((value for value in self.results if value.id == identifier), None)
            if result:
                self._show_result(result)

    def _merge_selected_groups(self) -> None:
        selected = self.groups_tree.selectedItems()
        roots = [item for item in selected if item.parent() is None]
        if len(roots) < 2:
            QMessageBox.information(self, "Группировка", "Выберите не менее двух групп верхнего уровня.")
            return
        labels = [item.text(0) for item in roots]
        group_name, accepted = QInputDialog.getText(
            self, "Объединение групп", "Название новой общей группы:", text="Объединённая группа"
        )
        if not accepted or not group_name.strip():
            return
        identifiers: set[str] = set()
        for root in roots:
            for index in range(root.childCount()):
                data = root.child(index).data(0, Qt.ItemDataRole.UserRole) or {}
                if data.get("document_id"):
                    identifiers.add(data["document_id"])
        for result in self.results:
            if result.id in identifiers:
                result.group_name = group_name.strip()
                save_result(result)
        self._refresh_groups()

    def _split_selected_document(self) -> None:
        selected = self.groups_tree.selectedItems()
        child = next((item for item in selected if item.parent() is not None), None)
        if child is None:
            QMessageBox.information(self, "Группировка", "Выберите документ внутри группы.")
            return
        data = child.data(0, Qt.ItemDataRole.UserRole) or {}
        identifier = data.get("document_id")
        result = next((value for value in self.results if value.id == identifier), None)
        if result is None:
            return
        result.group_name = f"Отдельно — {result.file_name}"
        save_result(result)
        self._refresh_groups()

    def _choose_export_folder(self) -> str:
        start_dir = self.settings.value("last_export_dir", "") or ""
        folder = QFileDialog.getExistingDirectory(
            self, "Выберите папку для экспорта", start_dir
        )
        if folder:
            self.settings.setValue("last_export_dir", folder)
        return folder

    def _export_csv(self) -> None:
        if not self.results:
            QMessageBox.information(
                self,
                "Экспорт",
                "Нет данных для экспорта. Сначала обработайте документы.",
            )
            return
        folder = self._choose_export_folder()
        if not folder:
            return
        try:
            target = export_csv(self.results, Path(folder) / "hrnlp_results.csv")
            QMessageBox.information(self, "Экспорт завершён", f"CSV сохранён:\n{target}")
            self.statusBar().showMessage(f"Экспорт: {target}", 5000)
        except OSError as exc:
            QMessageBox.critical(self, "Ошибка экспорта", f"Не удалось сохранить CSV: {exc}")

    def _export_json(self) -> None:
        if not self.results:
            QMessageBox.information(
                self,
                "Экспорт",
                "Нет данных для экспорта. Сначала обработайте документы.",
            )
            return
        folder = self._choose_export_folder()
        if not folder:
            return
        try:
            target = export_json(self.results, Path(folder) / "hrnlp_results.json")
            QMessageBox.information(self, "Экспорт завершён", f"JSON сохранён:\n{target}")
            self.statusBar().showMessage(f"Экспорт: {target}", 5000)
        except OSError as exc:
            QMessageBox.critical(self, "Ошибка экспорта", f"Не удалось сохранить JSON: {exc}")

    def _export_both(self) -> None:
        if not self.results:
            QMessageBox.information(
                self,
                "Экспорт",
                "Нет данных для экспорта. Сначала обработайте документы.",
            )
            return
        folder = self._choose_export_folder()
        if not folder:
            return
        try:
            csv_path = export_csv(self.results, Path(folder) / "hrnlp_results.csv")
            json_path = export_json(self.results, Path(folder) / "hrnlp_results.json")
            QMessageBox.information(self, "Экспорт завершён", f"Файлы сохранены:\n{csv_path}\n{json_path}")
            self.statusBar().showMessage(f"Экспорт: {csv_path} и {json_path}", 5000)
        except OSError as exc:
            QMessageBox.critical(self, "Ошибка экспорта", f"Не удалось сохранить файлы: {exc}")

    def closeEvent(self, event) -> None:  # noqa: N802 - Qt API name
        if self.worker is not None and self.worker.isRunning():
            self.worker.cancel()
            self.worker.wait()
        super().closeEvent(event)

    def _update_file_list_hint(self) -> None:
        self.empty_files_label.setVisible(len(self.file_list) == 0)
        self._update_remove_button()

    def _update_remove_button(self) -> None:
        has_selection = bool(
            self.file_list.table.selectionModel().selectedRows()
        )
        self.remove_files_button.setEnabled(has_selection)

    def _update_document_buttons(self) -> None:
        has_selection = bool(
            self.documents_table.selectionModel().selectedRows()
        )
        self.open_document_button.setEnabled(has_selection)
        self.delete_document_button.setEnabled(has_selection)
