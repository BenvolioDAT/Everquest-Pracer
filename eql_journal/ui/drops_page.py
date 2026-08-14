"""Creature/item Personal Observed Drop Rate explorer."""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QComboBox, QHBoxLayout, QLabel, QLineEdit, QPushButton, QTableWidget, QVBoxLayout, QWidget

from eql_journal.database.repositories import JournalRepository

from .common import configure_table, replace_rows

DROP_WARNING = (
    "This percentage is calculated from your recorded kills and loot. Group loot rules, "
    "skipped corpses, loot filters, incomplete logs, and ambiguous identical corpses can affect the result."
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
        self.link_summary = QLabel("")
        self.link_summary.setObjectName("muted")
        root.addWidget(title)
        root.addWidget(note)
        root.addWidget(self.link_summary)
        controls = QHBoxLayout()
        self.view_mode = QComboBox()
        self.view_mode.addItems(["By Creature", "By Item"])
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search creature, item, or zone; double-click a creature or item to drill down")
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
        configure_table(self.table, [
            "Creature", "Zone", "Item", "Kills", "Seen on Kills", "Quantity", "Observed Rate",
            "Avg Kills / Observed Drop", "Link Quality", "95% Wilson Range", "Sample Confidence",
            "First Seen", "Last Seen",
        ])
        self.table.setToolTip(DROP_WARNING)
        root.addWidget(self.table)
        refresh.clicked.connect(self.refresh)
        export.clicked.connect(self.export_requested)
        loot_export.clicked.connect(self.loot_export_requested)
        self.search.returnPressed.connect(self.refresh)
        self.view_mode.currentIndexChanged.connect(self.refresh)
        self.table.doubleClicked.connect(self.drill_down)

    def refresh(self) -> None:
        summary = self.repository.loot_link_summary()
        self.link_summary.setText(
            f'Total Recorded Kills: {summary["total_recorded_kills"]:,}   •   '
            f'Loot-Linked Kills: {summary["loot_linked_kills"]:,}   •   '
            f'Ambiguous Loot Links: {summary["ambiguous_loot_links"]:,}   •   '
            f'Unlinked Loot Events: {summary["unlinked_loot_events"]:,}'
        )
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
             (f'{row["kills_per_observed_drop"]:.1f}', row["kills_per_observed_drop"]),
             row["link_quality"], f'{row["wilson_low"]:.2%} – {row["wilson_high"]:.2%}',
             row["confidence"], row["first_seen"].replace("T", " ")[:19],
             row["last_seen"].replace("T", " ")[:19])
            for row in rows
        ))

    def drill_down(self, index: object) -> None:
        row = index.row()  # type: ignore[attr-defined]
        column = index.column()  # type: ignore[attr-defined]
        if column == 0 and (item := self.table.item(row, 0)):
            self.view_mode.setCurrentText("By Creature")
            self.search.setText(item.text())
            self.refresh()
        elif column == 2 and (item := self.table.item(row, 2)):
            self.view_mode.setCurrentText("By Item")
            self.search.setText(item.text())
            self.refresh()
