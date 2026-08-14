"""All-time healing ability history."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel, QPushButton, QTableWidget, QVBoxLayout, QWidget

from eql_journal.database.repositories import JournalRepository

from .common import configure_table, replace_rows


class HealingPage(QWidget):
    def __init__(self, repository: JournalRepository) -> None:
        super().__init__()
        self.repository = repository
        layout = QVBoxLayout(self)
        title = QLabel("Healing")
        title.setObjectName("pageTitle")
        subtitle = QLabel("Actual and attempted values are kept separate. Unknown attempted healing is left blank.")
        subtitle.setObjectName("muted")
        refresh = QPushButton("Refresh")
        self.table = QTableWidget()
        configure_table(self.table, ["Time", "Creature", "Zone", "Spell", "Actual", "Attempted", "Overheal", "Casts/Ticks", "Avg", "Max", "HPS"])
        layout.addWidget(title)
        layout.addWidget(subtitle)
        layout.addWidget(refresh, alignment=Qt.AlignmentFlag.AlignLeft)
        layout.addWidget(self.table)
        refresh.clicked.connect(self.refresh)

    def refresh(self) -> None:
        rows = self.repository.healing_overview()
        replace_rows(self.table, (
            (row["started_at"].replace("T", " ")[:19], row["creature_raw"], row["zone"], row["spell"],
             (f'{row["actual"]:,}', row["actual"]),
             (f'{row["attempted"]:,}', row["attempted"]) if row["attempted"] is not None else "—",
             (f'{row["overheal"]:,}', row["overheal"]) if row["overheal"] is not None else "—",
             row["casts_ticks"], (f'{row["actual"] / max(1, row["casts_ticks"]):,.1f}', row["actual"] / max(1, row["casts_ticks"])),
             row["maximum"], (f'{row["hps"]:,.1f}', row["hps"]))
            for row in rows
        ))
