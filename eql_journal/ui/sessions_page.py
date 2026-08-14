"""Current and historical play sessions."""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QTableWidget, QVBoxLayout, QWidget

from eql_journal.database.repositories import JournalRepository

from .common import configure_table, replace_rows


class SessionsPage(QWidget):
    reset_requested = Signal()

    def __init__(self, repository: JournalRepository) -> None:
        super().__init__()
        self.repository = repository
        layout = QVBoxLayout(self)
        title = QLabel("Sessions")
        title.setObjectName("pageTitle")
        note = QLabel("Reset Session begins a new session. It never deletes all-time fights, kills, or loot.")
        note.setObjectName("muted")
        controls = QHBoxLayout()
        refresh = QPushButton("Refresh")
        reset = QPushButton("Reset Current Session")
        controls.addWidget(refresh)
        controls.addWidget(reset)
        controls.addStretch()
        self.table = QTableWidget()
        configure_table(self.table, ["Started", "Ended", "Fights", "Kills", "Combined Damage", "Reset Reason"])
        layout.addWidget(title)
        layout.addWidget(note)
        layout.addLayout(controls)
        layout.addWidget(self.table)
        refresh.clicked.connect(self.refresh)
        reset.clicked.connect(self.reset_requested)

    def refresh(self) -> None:
        rows = self.repository.session_history()
        replace_rows(self.table, (
            (row["started_at"].replace("T", " ")[:19],
             row["ended_at"].replace("T", " ")[:19] if row["ended_at"] else "Current",
             row["fights"], row["kills"], f'{row["damage"]:,}', row["reset_reason"] or "")
            for row in rows
        ))

