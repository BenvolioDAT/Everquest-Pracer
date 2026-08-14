"""Shared widgets and table helpers."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from typing import Any

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QLabel, QTableWidget, QTableWidgetItem, QVBoxLayout


class NumericTableItem(QTableWidgetItem):
    def __init__(self, display: str, value: float | int) -> None:
        super().__init__(display)
        self.setData(Qt.ItemDataRole.UserRole, value)

    def __lt__(self, other: QTableWidgetItem) -> bool:
        own = self.data(Qt.ItemDataRole.UserRole)
        theirs = other.data(Qt.ItemDataRole.UserRole)
        if own is not None and theirs is not None:
            return own < theirs
        return super().__lt__(other)


class MetricCard(QFrame):
    def __init__(self, title: str, value: str = "—") -> None:
        super().__init__()
        self.setObjectName("metricCard")
        layout = QVBoxLayout(self)
        title_label = QLabel(title)
        title_label.setObjectName("metricTitle")
        self.value_label = QLabel(value)
        self.value_label.setObjectName("metricValue")
        layout.addWidget(title_label)
        layout.addWidget(self.value_label)

    def set_value(self, value: str) -> None:
        self.value_label.setText(value)


def configure_table(table: QTableWidget, headers: Sequence[str]) -> None:
    table.setColumnCount(len(headers))
    table.setHorizontalHeaderLabels(headers)
    table.setAlternatingRowColors(True)
    table.setSortingEnabled(True)
    table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
    table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
    table.verticalHeader().setVisible(False)


def replace_rows(table: QTableWidget, rows: Iterable[Sequence[Any]]) -> None:
    sorting = table.isSortingEnabled()
    table.setSortingEnabled(False)
    table.setRowCount(0)
    for values in rows:
        row = table.rowCount()
        table.insertRow(row)
        for column, value in enumerate(values):
            metadata = value[2] if isinstance(value, tuple) and len(value) == 3 else None
            if isinstance(value, tuple) and len(value) >= 2 and isinstance(value[1], (int, float)):
                item = NumericTableItem(str(value[0]), value[1])
            else:
                item = QTableWidgetItem("" if value is None else str(value))
            if metadata is not None:
                item.setData(Qt.ItemDataRole.UserRole + 1, metadata)
            table.setItem(row, column, item)
    table.resizeColumnsToContents()
    table.setSortingEnabled(sorting)
