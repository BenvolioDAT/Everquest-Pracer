"""Lifetime creature and kill statistics."""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QHBoxLayout, QLabel, QLineEdit, QPushButton, QTableWidget, QVBoxLayout, QWidget

from eql_journal.database.repositories import JournalRepository

from .common import configure_table, replace_rows


class BestiaryPage(QWidget):
    export_requested = Signal()

    def __init__(self, repository: JournalRepository) -> None:
        super().__init__()
        self.repository = repository
        root = QVBoxLayout(self)
        title = QLabel("Bestiary")
        title.setObjectName("pageTitle")
        root.addWidget(title)
        controls = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search creature or zone")
        refresh = QPushButton("Refresh")
        export = QPushButton("Export CSV")
        controls.addWidget(self.search, 1)
        controls.addWidget(refresh)
        controls.addWidget(export)
        root.addLayout(controls)
        self.table = QTableWidget()
        configure_table(self.table, ["Creature", "Zone", "Kills", "Player", "Pet", "Other/Group", "First Kill", "Last Kill", "Average", "Fastest", "Slowest"])
        root.addWidget(self.table)
        refresh.clicked.connect(self.refresh)
        export.clicked.connect(self.export_requested)
        self.search.returnPressed.connect(self.refresh)

    def refresh(self) -> None:
        rows = self.repository.creature_statistics(self.search.text())
        replace_rows(self.table, (
            (row["creature"], row["zone"], row["kills"], row["player_kills"], row["pet_kills"],
             row["other_group_kills"], row["first_kill"].replace("T", " ")[:19],
             row["last_kill"].replace("T", " ")[:19],
             f'{(row["average_duration"] or 0):.1f}s', f'{(row["fastest_kill"] or 0):.1f}s',
             f'{(row["slowest_kill"] or 0):.1f}s')
            for row in rows
        ))

