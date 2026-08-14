"""Desktop application bootstrap."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication

from eql_journal.database.connection import Database
from eql_journal.ui.main_window import MainWindow
from eql_journal.ui.theme import DARK_STYLESHEET


def build_argument_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="EQL Combat Journal")
    parser.add_argument("--character", help="Selected EverQuest character name")
    parser.add_argument("--log", help="Initial eqlog file")
    parser.add_argument("--database", type=Path, help="Alternative SQLite database path")
    return parser


def main(argv: list[str] | None = None) -> int:
    arguments = build_argument_parser().parse_args(argv)
    application = QApplication(sys.argv[:1])
    application.setApplicationName("EQL Combat Journal")
    application.setOrganizationName("EQL Combat Journal")
    application.setStyle("Fusion")
    application.setStyleSheet(DARK_STYLESHEET)
    settings = QSettings()
    player_name = arguments.character or str(settings.value("player_name", "Player"))
    database = Database(arguments.database)
    window = MainWindow(database, settings, player_name, arguments.log)
    geometry = settings.value("window_geometry")
    if geometry:
        window.restoreGeometry(geometry)
    window.show()
    return application.exec()


if __name__ == "__main__":
    raise SystemExit(main())
