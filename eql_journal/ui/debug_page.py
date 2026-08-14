"""Diagnostics, captured unknowns, and a bounded live raw-line inspector."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (
    QComboBox, QFileDialog, QGridLayout, QGroupBox, QHBoxLayout, QLabel,
    QLineEdit, QListWidget, QPushButton, QSplitter, QTableWidget,
    QTableWidgetItem, QVBoxLayout, QWidget,
)

from eql_journal.database.repositories import JournalRepository
from eql_journal.journal_engine import JournalEngine
from eql_journal.services.diagnostics import FILTERS, matches_filter

from .common import configure_table


class DebugPage(QWidget):
    def __init__(self, repository: JournalRepository, engine: JournalEngine) -> None:
        super().__init__()
        self.repository = repository
        self.engine = engine
        self.runtime_context: dict[str, Any] = {}
        root = QVBoxLayout(self)
        title = QLabel("Raw / Debug — Parser Diagnostics")
        title.setObjectName("pageTitle")
        note = QLabel("Meaningful unknowns are persisted; ordinary recent lines remain only in a 500-line memory buffer.")
        note.setObjectName("muted")
        root.addWidget(title)
        root.addWidget(note)

        header = QGroupBox("Runtime Diagnostics")
        grid = QGridLayout(header)
        fields = (
            ("selected_log", "Selected log"), ("character", "Selected character"),
            ("server", "Inferred server"), ("zone", "Current zone"),
            ("pet", "Current pet"), ("pet_confidence", "Pet confidence"),
            ("watcher", "Watcher status"), ("offset", "Byte offset / file size"),
            ("last_timestamp", "Last log timestamp"), ("total_lines", "Lines this session"),
            ("combat", "Combat events"), ("healing", "Healing events"),
            ("loot", "Loot events"), ("pet_events", "Pet events"),
            ("zone_events", "Zone events"), ("unknown", "Unknown meaningful"),
        )
        self.header_values: dict[str, QLabel] = {}
        for index, (key, label) in enumerate(fields):
            label_widget = QLabel(label + ":")
            label_widget.setObjectName("muted")
            value_widget = QLabel("—")
            value_widget.setTextInteractionFlags(value_widget.textInteractionFlags())
            self.header_values[key] = value_widget
            row, pair = divmod(index, 2)
            grid.addWidget(label_widget, row, pair * 2)
            grid.addWidget(value_widget, row, pair * 2 + 1)
        root.addWidget(header)

        controls = QHBoxLayout()
        self.unknown_filter = QComboBox()
        self.unknown_filter.addItems(FILTERS)
        refresh = QPushButton("Refresh")
        copy = QPushButton("Copy Selected Raw Line")
        copy_last = QPushButton("Copy Last 20 Lines")
        export = QPushButton("Export Diagnostics")
        controls.addWidget(self.unknown_filter)
        controls.addWidget(refresh)
        controls.addWidget(copy)
        controls.addWidget(copy_last)
        controls.addWidget(export)
        controls.addStretch()
        root.addLayout(controls)

        splitter = QSplitter()
        unknown_group = QGroupBox("Unrecognized Meaningful Lines")
        unknown_layout = QVBoxLayout(unknown_group)
        self.table = QTableWidget()
        configure_table(self.table, ["Timestamp", "Raw Line"])
        self.table.horizontalHeader().setStretchLastSection(True)
        unknown_layout.addWidget(self.table)

        recent_group = QGroupBox("Recent Raw Log Lines (latest 500)")
        recent_layout = QVBoxLayout(recent_group)
        self.recent_search = QLineEdit()
        self.recent_search.setPlaceholderText("Search recent raw lines")
        self.recent_lines = QListWidget()
        recent_layout.addWidget(self.recent_search)
        recent_layout.addWidget(self.recent_lines)
        splitter.addWidget(unknown_group)
        splitter.addWidget(recent_group)
        splitter.setSizes([800, 600])
        root.addWidget(splitter, 1)

        refresh.clicked.connect(self.refresh)
        copy.clicked.connect(self.copy_line)
        copy_last.clicked.connect(self.copy_last_lines)
        export.clicked.connect(self.export_diagnostics)
        self.unknown_filter.currentIndexChanged.connect(self.refresh)
        self.recent_search.textChanged.connect(self.refresh_recent)

    def set_runtime_context(self, context: dict[str, Any]) -> None:
        self.runtime_context = context

    def refresh(self) -> None:
        counters = self.engine.counters
        values = {
            "selected_log": self.runtime_context.get("selected_log") or "None",
            "character": self.runtime_context.get("character") or "Unknown",
            "server": self.runtime_context.get("server") or "Unknown",
            "zone": self.engine.encounters.current_zone,
            "pet": self.engine.encounters.active_pet.name if self.engine.encounters.active_pet else "None",
            "pet_confidence": self.engine.encounters.active_pet.confidence.value if self.engine.encounters.active_pet else "unknown",
            "watcher": self.runtime_context.get("watcher") or "Stopped",
            "offset": f'{self.runtime_context.get("offset", 0):,} / {self.runtime_context.get("file_size") or 0:,}',
            "last_timestamp": self.engine.last_timestamp.isoformat(sep=" ") if self.engine.last_timestamp else "None",
            "total_lines": f'{counters["total_lines"]:,}',
            "combat": f'{counters["recognized_combat_events"]:,}',
            "healing": f'{counters["recognized_healing_events"]:,}',
            "loot": f'{counters["recognized_loot_events"]:,}',
            "pet_events": f'{counters["recognized_pet_events"]:,}',
            "zone_events": f'{counters["recognized_zone_events"]:,}',
            "unknown": f'{counters["unknown_meaningful_events"]:,}',
        }
        for key, value in values.items():
            self.header_values[key].setText(str(value))

        selected_filter = self.unknown_filter.currentText()
        rows = [row for row in self.repository.unknown_lines() if matches_filter(row["raw_line"], selected_filter)]
        self.table.setSortingEnabled(False)
        self.table.setRowCount(len(rows))
        for index, row in enumerate(rows):
            self.table.setItem(index, 0, QTableWidgetItem(row["observed_at"].replace("T", " ")[:19]))
            self.table.setItem(index, 1, QTableWidgetItem(row["raw_line"]))
        self.table.setSortingEnabled(True)
        self.refresh_recent()

    def refresh_recent(self) -> None:
        search = self.recent_search.text().casefold()
        lines = [value for value in self.engine.recent_raw_lines if not search or search in value.casefold()]
        self.recent_lines.clear()
        self.recent_lines.addItems(lines)
        if lines:
            self.recent_lines.scrollToBottom()

    def copy_line(self) -> None:
        if self.table.selectedItems():
            row = self.table.selectedItems()[0].row()
            if item := self.table.item(row, 1):
                QGuiApplication.clipboard().setText(item.text())

    def copy_last_lines(self) -> None:
        QGuiApplication.clipboard().setText("\n".join(list(self.engine.recent_raw_lines)[-20:]))

    def export_diagnostics(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self, "Export Diagnostics", "eql-parser-diagnostics.txt", "Text files (*.txt)"
        )
        if not path:
            return
        header = [
            "EQL Combat Journal Diagnostics",
            *(f"{key}: {label.text()}" for key, label in self.header_values.items()),
            "",
            "=== UNKNOWN MEANINGFUL LINES ===",
            *(row["raw_line"] for row in reversed(self.repository.unknown_lines(1_000_000))),
            "",
            "=== RECENT RAW LOG LINES ===",
            *self.engine.recent_raw_lines,
        ]
        Path(path).write_text("\n".join(header) + "\n", encoding="utf-8")
