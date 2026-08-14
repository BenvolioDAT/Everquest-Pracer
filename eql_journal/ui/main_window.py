"""Main navigation, live polling, imports, and exports."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QSettings, QTimer
from PySide6.QtWidgets import (
    QApplication, QFileDialog, QHBoxLayout, QLabel, QListWidget, QMainWindow,
    QMessageBox, QProgressDialog, QStackedWidget, QStatusBar, QWidget,
)

from eql_journal.database.connection import Database
from eql_journal.database.repositories import JournalRepository
from eql_journal.journal_engine import JournalEngine
from eql_journal.parser.events import LootEvent
from eql_journal.services.export_service import ExportService
from eql_journal.services.import_service import DuplicateImportError, ImportService
from eql_journal.services.log_watcher import IncrementalLogReader, infer_log_identity

from .bestiary_page import BestiaryPage
from .debug_page import DebugPage
from .drops_page import DropsPage
from .fights_page import FightsPage
from .healing_page import HealingPage
from .live_page import LivePage
from .overlay import MiniOverlay
from .sessions_page import SessionsPage
from .settings_page import SettingsPage


class MainWindow(QMainWindow):
    def __init__(
        self,
        database: Database,
        settings: QSettings,
        player_name: str,
        initial_log: str | None = None,
    ) -> None:
        super().__init__()
        self.database = database
        self.settings = settings
        self.repository = JournalRepository(database.connection, player_name)
        timeout = float(settings.value("encounter_timeout", 10.0))
        self.engine = JournalEngine(player_name, self.repository, timeout)
        self.reader = IncrementalLogReader()
        self.importer = ImportService(self.engine)
        self.exporter = ExportService(self.repository)
        self.overlay = MiniOverlay(settings)
        self.setWindowTitle(f"EQL Combat Journal — {player_name}")
        self.resize(1500, 900)

        container = QWidget()
        layout = QHBoxLayout(container)
        layout.setContentsMargins(0, 0, 0, 0)
        self.navigation = QListWidget()
        self.navigation.setObjectName("navigation")
        self.navigation.setFixedWidth(180)
        self.navigation.addItems(["Live", "Fights", "Healing", "Drops", "Bestiary", "Sessions", "Raw / Debug", "Settings"])
        self.stack = QStackedWidget()
        self.live_page = LivePage()
        self.fights_page = FightsPage(self.repository)
        self.healing_page = HealingPage(self.repository)
        self.drops_page = DropsPage(self.repository)
        self.bestiary_page = BestiaryPage(self.repository)
        self.sessions_page = SessionsPage(self.repository)
        self.debug_page = DebugPage(self.repository, self.engine)
        selected_log = initial_log or self.repository.selected_log() or str(settings.value("selected_log", "")) or None
        self.settings_page = SettingsPage(settings, player_name, selected_log)
        for page in (
            self.live_page, self.fights_page, self.healing_page, self.drops_page,
            self.bestiary_page, self.sessions_page, self.debug_page, self.settings_page,
        ):
            self.stack.addWidget(page)
        layout.addWidget(self.navigation)
        layout.addWidget(self.stack, 1)
        self.setCentralWidget(container)
        self.setStatusBar(QStatusBar())
        self.status_label = QLabel("Stopped")
        self.statusBar().addPermanentWidget(self.status_label)
        self.navigation.currentRowChanged.connect(self.change_page)
        self.navigation.setCurrentRow(0)

        self.settings_page.log_selected.connect(self.select_log)
        self.settings_page.start_requested.connect(self.start_monitoring)
        self.settings_page.stop_requested.connect(self.stop_monitoring)
        self.settings_page.import_requested.connect(self.import_log)
        self.settings_page.timeout_changed.connect(self.engine.encounters.set_timeout)
        self.settings_page.overlay_changed.connect(self.set_overlay)
        self.fights_page.export_requested.connect(lambda: self.export_csv("fights"))
        self.drops_page.export_requested.connect(lambda: self.export_csv("drops"))
        self.drops_page.loot_export_requested.connect(lambda: self.export_csv("loot"))
        self.bestiary_page.export_requested.connect(lambda: self.export_csv("kills"))
        self.sessions_page.reset_requested.connect(self.reset_session)

        self.poll_timer = QTimer(self)
        self.poll_timer.setInterval(200)
        self.poll_timer.timeout.connect(self.poll_log)
        self.ui_timer = QTimer(self)
        self.ui_timer.setInterval(500)
        self.ui_timer.timeout.connect(self.refresh_live)
        self.ui_timer.start()

        if selected_log and Path(selected_log).is_file():
            try:
                self.reader.select(selected_log, start_at_end=True)
            except OSError:
                pass
        overlay_visible = str(settings.value("overlay_visible", "false")).casefold() == "true"
        click_through = str(settings.value("overlay_click_through", "false")).casefold() == "true"
        self.set_overlay(overlay_visible, click_through)

    def change_page(self, index: int) -> None:
        self.stack.setCurrentIndex(index)
        page = self.stack.currentWidget()
        refresh = getattr(page, "refresh", None)
        if callable(refresh) and page is not self.live_page:
            if page is self.debug_page:
                self.update_debug_context()
            refresh()

    def select_log(self, path: str, start_at_end: bool) -> None:
        try:
            self.reader.select(path, start_at_end=start_at_end)
        except (OSError, ValueError) as error:
            QMessageBox.critical(self, "Cannot Open Log", str(error))
            return
        self.repository.set_selected_log(path)
        _character, server = infer_log_identity(path)
        self.repository.set_server_name(server)
        self.settings.setValue("selected_log", path)
        self.statusBar().showMessage(f"Selected {path}", 5000)

    def start_monitoring(self) -> None:
        path = self.settings_page.log_path.text().strip()
        if not path:
            QMessageBox.warning(self, "No Log Selected", "Choose an eqlog file first.")
            return
        try:
            # Re-select here so the current start mode is always honored.
            self.reader.select(path, start_at_end=self.settings_page.start_mode.currentIndex() == 0)
            self.reader.start()
        except (OSError, RuntimeError) as error:
            QMessageBox.critical(self, "Cannot Start Monitoring", str(error))
            return
        self.poll_timer.start()
        self.status_label.setText("Monitoring")
        self.statusBar().showMessage(f"Monitoring {path}", 5000)

    def stop_monitoring(self) -> None:
        self.poll_timer.stop()
        self.reader.stop()
        self.engine.stop()
        self.status_label.setText("Stopped")
        self.refresh_current_data_page()

    def poll_log(self) -> None:
        lines = self.reader.poll()
        for line in lines:
            event = self.engine.process_line(line)
            if isinstance(event, LootEvent):
                self.show_loot_notification(event)
        if lines:
            self.status_label.setText(f"Monitoring • {len(lines):,} new lines")

    def refresh_live(self) -> None:
        encounter = self.engine.encounters.live
        self.live_page.refresh(
            encounter,
            self.engine.counters,
            self.engine.encounters.current_targets,
            self.engine.encounters.kills_this_fight,
        )
        self.overlay.refresh(encounter)
        if self.stack.currentWidget() is self.debug_page:
            self.update_debug_context()
            self.debug_page.refresh()

    def show_loot_notification(self, event: LootEvent) -> None:
        if not self.settings_page.loot_notifications.isChecked():
            return
        observation = (
            self.repository.loot_event_observation(self.engine.last_loot_record_id)
            if self.engine.last_loot_record_id is not None else None
        )
        self.live_page.show_loot(event, observation)

    def update_debug_context(self) -> None:
        path = str(self.reader.path) if self.reader.path else self.settings_page.log_path.text()
        _character, inferred_server = infer_log_identity(path) if path else (None, None)
        self.debug_page.set_runtime_context({
            "selected_log": path,
            "character": self.repository.player_name,
            "server": inferred_server or self.repository.server_name(),
            "watcher": "Monitoring" if self.reader.running else "Stopped",
            "offset": self.reader.position,
            "file_size": self.reader.file_size,
        })

    def refresh_current_data_page(self) -> None:
        page = self.stack.currentWidget()
        refresh = getattr(page, "refresh", None)
        if callable(refresh) and page is not self.live_page:
            refresh()

    def import_log(self, path: str) -> None:
        progress = QProgressDialog("Importing log…", "Cancel", 0, 100, self)
        progress.setWindowTitle("Import Historical Log")
        progress.setMinimumDuration(0)

        def update(done: int, total: int) -> None:
            progress.setValue(round(done / max(1, total) * 100))
            QApplication.processEvents()
            if progress.wasCanceled():
                raise InterruptedError("Import canceled")

        try:
            line_count = self.importer.import_log(path, update)
        except DuplicateImportError as error:
            QMessageBox.information(self, "Already Imported", str(error))
            return
        except InterruptedError:
            self.statusBar().showMessage("Import canceled; already processed rows were retained.", 8000)
            return
        except (OSError, ValueError) as error:
            QMessageBox.critical(self, "Import Failed", str(error))
            return
        finally:
            progress.close()
        self.refresh_current_data_page()
        QMessageBox.information(self, "Import Complete", f"Processed {line_count:,} log lines.")

    def export_csv(self, kind: str) -> None:
        defaults = {"fights": "fight-history.csv", "drops": "observed-drop-rates.csv", "kills": "creature-kills.csv", "loot": "loot-history.csv"}
        path, _ = QFileDialog.getSaveFileName(self, "Export CSV", defaults[kind], "CSV files (*.csv)")
        if not path:
            return
        try:
            getattr(self.exporter, {"fights": "fight_history", "drops": "observed_drops", "kills": "creature_kills", "loot": "loot_history"}[kind])(path)
        except OSError as error:
            QMessageBox.critical(self, "Export Failed", str(error))
            return
        self.statusBar().showMessage(f"Exported {path}", 6000)

    def reset_session(self) -> None:
        answer = QMessageBox.question(
            self, "Reset Current Session",
            "Start a new session now? All-time fights, kills, and loot will be kept.",
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        self.engine.stop()
        self.repository.reset_session()
        self.engine.counters.clear()
        self.sessions_page.refresh()

    def set_overlay(self, visible: bool, click_through: bool) -> None:
        self.settings.setValue("overlay_visible", visible)
        self.settings.setValue("overlay_click_through", click_through)
        self.overlay.set_click_through(click_through)
        self.overlay.setVisible(visible)

    def closeEvent(self, event: object) -> None:
        self.poll_timer.stop()
        self.reader.stop()
        self.engine.stop()
        self.repository.close_session()
        self.settings.setValue("window_geometry", self.saveGeometry())
        self.settings.sync()
        self.overlay.hide()
        self.database.close()
        event.accept()  # type: ignore[attr-defined]
