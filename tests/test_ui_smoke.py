from __future__ import annotations

import os
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:
    from PySide6.QtCore import QSettings
    from PySide6.QtWidgets import QApplication

    from eql_journal.database.connection import Database
    from eql_journal.ui.main_window import MainWindow

    PYSIDE_AVAILABLE = True
except ImportError:
    PYSIDE_AVAILABLE = False

from .helpers import line


@unittest.skipUnless(PYSIDE_AVAILABLE, "PySide6 is not installed in this test runtime")
class UiSmokeTests(unittest.TestCase):
    def test_main_window_pages_construct_and_refresh_offscreen(self) -> None:
        database_path = Path("tests/runtime/test-ui.sqlite3").resolve()
        settings_path = Path("tests/runtime/test-ui.ini").resolve()
        for suffix in ("", "-wal", "-shm"):
            candidate = Path(str(database_path) + suffix)
            if candidate.exists():
                candidate.unlink()
        if settings_path.exists():
            settings_path.unlink()

        application = QApplication.instance() or QApplication([])
        database = Database(database_path)
        settings = QSettings(str(settings_path), QSettings.Format.IniFormat)
        window = MainWindow(database, settings, "Aria")
        window.engine.process_line(line("You have entered Befallen.", 0))
        window.engine.process_line(line("You hit an orc for 10 points of damage.", 1))
        window.engine.process_line(line("You healed Aria for 5 hit points by Lifespike.", 2))
        window.refresh_live()
        window.update_debug_context()
        window.debug_page.refresh()
        window.drops_page.refresh()
        window.settings_page.update_inferred_identity(
            "eqlog_Aria_Freeport.txt", offer_character=False
        )
        window.show()
        application.processEvents()
        self.assertEqual(window.stack.count(), 8)
        self.assertEqual(window.engine.encounters.current_zone, "Befallen")
        window.close()
        application.processEvents()

        for suffix in ("", "-wal", "-shm"):
            candidate = Path(str(database_path) + suffix)
            if candidate.exists():
                candidate.unlink()
        if settings_path.exists():
            settings_path.unlink()


if __name__ == "__main__":
    unittest.main()
