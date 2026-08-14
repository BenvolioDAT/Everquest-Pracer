"""Searchable encounter history and detail dialog."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox, QDialog, QHBoxLayout, QLabel, QLineEdit, QPushButton, QTabWidget,
    QTableWidget, QVBoxLayout, QWidget,
)

from eql_journal.database.repositories import JournalRepository

from .common import configure_table, replace_rows


class EncounterDetailDialog(QDialog):
    def __init__(self, repository: JournalRepository, encounter_id: int, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Fight Details")
        self.resize(900, 520)
        layout = QVBoxLayout(self)
        tabs = QTabWidget()
        abilities = QTableWidget()
        healing = QTableWidget()
        configure_table(abilities, ["Owner", "Ability", "Type", "Damage", "Hits", "Crits", "Max", "Min"])
        configure_table(healing, ["Spell", "Actual", "Attempted", "Overheal", "Casts/Ticks", "Max"])
        detail = repository.encounter_detail(encounter_id)
        replace_rows(abilities, (
            (row["owner_type"], row["ability"], row["category"], row["damage"], row["hits"],
             row["critical_hits"], row["maximum"], row["minimum"])
            for row in detail["abilities"]
        ))
        replace_rows(healing, (
            (row["spell"], row["actual"], row["attempted"], row["overheal"], row["casts_ticks"], row["maximum"])
            for row in detail["healing"]
        ))
        tabs.addTab(abilities, "Abilities")
        tabs.addTab(healing, "Healing")
        layout.addWidget(tabs)


class FightsPage(QWidget):
    export_requested = Signal()

    def __init__(self, repository: JournalRepository) -> None:
        super().__init__()
        self.repository = repository
        self.row_ids: list[int] = []
        root = QVBoxLayout(self)
        title = QLabel("Fight History")
        title.setObjectName("pageTitle")
        root.addWidget(title)
        filters = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText("Creature search")
        self.zone = QLineEdit()
        self.zone.setPlaceholderText("Zone filter")
        self.date_filter = QComboBox()
        self.date_filter.addItems(["All dates", "Today", "Last 7 days", "Last 30 days"])
        refresh = QPushButton("Refresh")
        export = QPushButton("Export CSV")
        filters.addWidget(self.search)
        filters.addWidget(self.zone)
        filters.addWidget(self.date_filter)
        filters.addWidget(refresh)
        filters.addWidget(export)
        root.addLayout(filters)
        self.table = QTableWidget()
        configure_table(self.table, ["Time", "Creature", "Zone", "Duration", "Player", "Pet", "Combined", "DPS", "Healing", "HPS", "Taken", "Result"])
        root.addWidget(self.table)
        refresh.clicked.connect(self.refresh)
        export.clicked.connect(self.export_requested)
        self.search.returnPressed.connect(self.refresh)
        self.zone.returnPressed.connect(self.refresh)
        self.date_filter.currentIndexChanged.connect(self.refresh)
        self.table.doubleClicked.connect(self.open_detail)

    def refresh(self) -> None:
        days = {0: None, 1: 1, 2: 7, 3: 30}[self.date_filter.currentIndex()]
        rows = self.repository.fight_history(self.search.text(), self.zone.text(), days=days)
        self.row_ids = [int(row["id"]) for row in rows]
        replace_rows(self.table, (
            ((row["started_at"].replace("T", " ")[:19], 0, row["id"]), row["creature_raw"], row["zone"],
             (f'{row["duration_seconds"]:.1f}s', row["duration_seconds"]),
             (f'{row["player_damage"]:,}', row["player_damage"]), (f'{row["pet_damage"]:,}', row["pet_damage"]),
             (f'{row["player_damage"] + row["pet_damage"]:,}', row["player_damage"] + row["pet_damage"]),
             (f'{row["dps"]:,.1f}', row["dps"]), (f'{row["healing_done"]:,}', row["healing_done"]),
             (f'{row["hps"]:,.1f}', row["hps"]), (f'{row["incoming_damage"]:,}', row["incoming_damage"]), row["result"])
            for row in rows
        ))

    def open_detail(self, index: object) -> None:
        row = index.row()  # type: ignore[attr-defined]
        item = self.table.item(row, 0)
        if item and (encounter_id := item.data(Qt.ItemDataRole.UserRole + 1)):
            EncounterDetailDialog(self.repository, int(encounter_id), self).exec()
