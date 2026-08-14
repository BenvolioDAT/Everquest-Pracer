"""Creature/item observed drop-rate explorer."""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QComboBox, QHBoxLayout, QLabel, QLineEdit, QPushButton, QTableWidget, QVBoxLayout, QWidget

from eql_journal.database.repositories import JournalRepository

from .common import configure_table, replace_rows

DROP_WARNING = (
    "This percentage is calculated from your recorded kills and loot. Group loot rules, "
    "skipped corpses, and incomplete logs can affect the result."
)


class DropsPage(QWidget):
    export_requested = Signal()
    loot_export_requested = Signal()

    def __init__(self, repository: JournalRepository) -> None:
        super().__init__()
        self.repository = repository
        root = QVBoxLayout(self)
        title = QLabel("Drops — Personal Observations")
        title.setObjectName("pageTitle")
        note = QLabel("Observed rates are not official server drop rates. " + DROP_WARNING)
        note.setWordWrap(True)
        note.setObjectName("muted")
        root.addWidget(title)
        root.addWidget(note)
        controls = QHBoxLayout()
        self.view_mode = QComboBox()
        self.view_mode.addItems(["By Creature", "By Item"])
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search creature, item, or zone")
        refresh = QPushButton("Refresh")
        export = QPushButton("Export CSV")
        loot_export = QPushButton("Export Loot History")
        controls.addWidget(self.view_mode)
        controls.addWidget(self.search, 1)
        controls.addWidget(refresh)
        controls.addWidget(export)
        controls.addWidget(loot_export)
        root.addLayout(controls)
        self.table = QTableWidget()
        configure_table(self.table, ["Creature", "Zone", "Item", "Kills", "Seen on Kills", "Quantity", "Observed Rate", "95% Wilson Range", "Sample Confidence", "First Seen", "Last Seen"])
        self.table.setToolTip(DROP_WARNING)
        root.addWidget(self.table)
        refresh.clicked.connect(self.refresh)
        export.clicked.connect(self.export_requested)
        loot_export.clicked.connect(self.loot_export_requested)
        self.search.returnPressed.connect(self.refresh)
        self.view_mode.currentIndexChanged.connect(self.refresh)

    def refresh(self) -> None:
        rows = self.repository.drop_statistics(self.search.text())
        key = (lambda row: (row["item_name"].casefold(), row["creature"].casefold())) if self.view_mode.currentIndex() else (
            lambda row: (row["creature"].casefold(), row["item_name"].casefold())
        )
        rows.sort(key=key)
        replace_rows(self.table, (
            (row["creature"], row["zone"], row["item_name"], (f'{row["kills"]:,}', row["kills"]),
             (f'{row["kills_with_item"]:,}', row["kills_with_item"]),
             (f'{row["total_quantity"]:,}', row["total_quantity"]),
             (f'{row["observed_rate"]:.2%}', row["observed_rate"]),
             f'{row["wilson_low"]:.2%} – {row["wilson_high"]:.2%}', row["confidence"],
             row["first_seen"].replace("T", " ")[:19], row["last_seen"].replace("T", " ")[:19])
            for row in rows
        ))
