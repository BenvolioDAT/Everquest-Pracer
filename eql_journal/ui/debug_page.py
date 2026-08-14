"""Captured meaningful lines the parser did not recognize."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QFileDialog, QHBoxLayout, QLabel, QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget

from eql_journal.database.repositories import JournalRepository

from .common import configure_table


class DebugPage(QWidget):
    def __init__(self, repository: JournalRepository) -> None:
        super().__init__()
        self.repository = repository
        layout = QVBoxLayout(self)
        title = QLabel("Raw / Debug — Unrecognized Combat Lines")
        title.setObjectName("pageTitle")
        note = QLabel("Potentially meaningful lines are preserved here instead of silently discarded.")
        note.setObjectName("muted")
        controls = QHBoxLayout()
        refresh = QPushButton("Refresh")
        copy = QPushButton("Copy Line")
        export = QPushButton("Export Unknown Lines")
        controls.addWidget(refresh)
        controls.addWidget(copy)
        controls.addWidget(export)
        controls.addStretch()
        self.table = QTableWidget()
        configure_table(self.table, ["Timestamp", "Raw Line"])
        self.table.horizontalHeader().setStretchLastSection(True)
        layout.addWidget(title)
        layout.addWidget(note)
        layout.addLayout(controls)
        layout.addWidget(self.table)
        refresh.clicked.connect(self.refresh)
        copy.clicked.connect(self.copy_line)
        export.clicked.connect(self.export_lines)

    def refresh(self) -> None:
        rows = self.repository.unknown_lines()
        self.table.setSortingEnabled(False)
        self.table.setRowCount(len(rows))
        for index, row in enumerate(rows):
            self.table.setItem(index, 0, QTableWidgetItem(row["observed_at"].replace("T", " ")[:19]))
            self.table.setItem(index, 1, QTableWidgetItem(row["raw_line"]))
        self.table.setSortingEnabled(True)

    def copy_line(self) -> None:
        if not self.table.selectedItems():
            return
        row = self.table.selectedItems()[0].row()
        if item := self.table.item(row, 1):
            QGuiApplication.clipboard().setText(item.text())

    def export_lines(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "Export Unknown Lines", "unknown-eql-lines.txt", "Text files (*.txt)")
        if not path:
            return
        lines = [row["raw_line"] for row in reversed(self.repository.unknown_lines(1_000_000))]
        Path(path).write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")

