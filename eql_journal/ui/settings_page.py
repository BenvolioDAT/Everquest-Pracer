"""Log selection and monitoring controls."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QSettings, Signal
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDoubleSpinBox, QFileDialog, QFormLayout, QHBoxLayout,
    QLabel, QLineEdit, QListWidget, QMessageBox, QPushButton, QVBoxLayout, QWidget,
)

from eql_journal.services.log_watcher import find_common_log_files, infer_log_identity


class SettingsPage(QWidget):
    log_selected = Signal(str, bool)
    start_requested = Signal()
    stop_requested = Signal()
    import_requested = Signal(str)
    overlay_changed = Signal(bool, bool)
    timeout_changed = Signal(float)

    def __init__(self, settings: QSettings, player_name: str, selected_log: str | None) -> None:
        super().__init__()
        self.settings = settings
        root = QVBoxLayout(self)
        title = QLabel("Settings")
        title.setObjectName("pageTitle")
        root.addWidget(title)
        form = QFormLayout()
        self.player = QLineEdit(player_name)
        self.player.setToolTip("Changing this takes effect the next time the application starts.")
        self.log_path = QLineEdit(selected_log or "")
        self.log_path.setReadOnly(True)
        browse = QPushButton("Browse…")
        log_row = QHBoxLayout()
        log_row.addWidget(self.log_path, 1)
        log_row.addWidget(browse)
        self.start_mode = QComboBox()
        self.start_mode.addItems(["Monitor only new lines", "Parse selected log from beginning"])
        self.timeout = QDoubleSpinBox()
        self.timeout.setRange(1, 120)
        self.timeout.setValue(float(settings.value("encounter_timeout", 10.0)))
        self.timeout.setSuffix(" seconds")
        self.overlay = QCheckBox("Show always-on-top mini overlay")
        self.overlay.setChecked(str(settings.value("overlay_visible", "false")).casefold() == "true")
        self.click_through = QCheckBox("Overlay click-through")
        self.click_through.setChecked(str(settings.value("overlay_click_through", "false")).casefold() == "true")
        self.loot_notifications = QCheckBox("Show non-intrusive live loot notifications")
        self.loot_notifications.setChecked(str(settings.value("loot_notifications", "true")).casefold() == "true")
        self.inferred_identity = QLabel("Character: unknown • Server: unknown")
        self.inferred_identity.setObjectName("muted")
        form.addRow("Selected character", self.player)
        form.addRow("Character log", log_row)
        form.addRow("Inferred from filename", self.inferred_identity)
        form.addRow("When monitoring starts", self.start_mode)
        form.addRow("Encounter inactivity timeout", self.timeout)
        form.addRow("Overlay", self.overlay)
        form.addRow("", self.click_through)
        form.addRow("Loot", self.loot_notifications)
        root.addLayout(form)

        actions = QHBoxLayout()
        start = QPushButton("Start Monitoring")
        start.setObjectName("primary")
        stop = QPushButton("Stop")
        import_button = QPushButton("Import Old Log…")
        save = QPushButton("Save Settings")
        actions.addWidget(start)
        actions.addWidget(stop)
        actions.addWidget(import_button)
        actions.addWidget(save)
        actions.addStretch()
        root.addLayout(actions)

        auto_title = QLabel("Logs found in common EverQuest locations")
        self.found_logs = QListWidget()
        use_found = QPushButton("Use Selected Found Log")
        scan = QPushButton("Scan Again")
        auto_actions = QHBoxLayout()
        auto_actions.addWidget(use_found)
        auto_actions.addWidget(scan)
        auto_actions.addStretch()
        root.addWidget(auto_title)
        root.addWidget(self.found_logs, 1)
        root.addLayout(auto_actions)

        browse.clicked.connect(self.browse_log)
        start.clicked.connect(self.start_requested)
        stop.clicked.connect(self.stop_requested)
        import_button.clicked.connect(self.import_log)
        save.clicked.connect(self.save)
        use_found.clicked.connect(self.use_found_log)
        scan.clicked.connect(self.scan_logs)
        self.timeout.valueChanged.connect(self.timeout_changed)
        self.overlay.toggled.connect(self.emit_overlay)
        self.click_through.toggled.connect(self.emit_overlay)
        self.scan_logs()
        if selected_log:
            self.update_inferred_identity(selected_log, offer_character=False)

    def scan_logs(self) -> None:
        self.found_logs.clear()
        self.found_logs.addItems(str(path) for path in find_common_log_files())

    def browse_log(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Select EverQuest Legends Log", self.log_path.text(), "EverQuest logs (eqlog_*.txt);;Text files (*.txt)")
        if path:
            self.choose_log(path)

    def use_found_log(self) -> None:
        if item := self.found_logs.currentItem():
            self.choose_log(item.text())

    def choose_log(self, path: str) -> None:
        self.log_path.setText(path)
        self.update_inferred_identity(path, offer_character=True)
        self.log_selected.emit(path, self.start_mode.currentIndex() == 0)

    def update_inferred_identity(self, path: str, *, offer_character: bool) -> None:
        character, server = infer_log_identity(path)
        self.inferred_identity.setText(
            f"Character: {character or 'unknown'} • Server: {server or 'unknown'}"
        )
        if offer_character and character and character.casefold() != self.player.text().strip().casefold():
            answer = QMessageBox.question(
                self,
                "Use Character From Log?",
                f"This filename appears to be for {character} on {server or 'an unknown server'}.\n\n"
                "Use that character after the next restart?",
            )
            if answer == QMessageBox.StandardButton.Yes:
                self.player.setText(character)

    def import_log(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Import Historical Log", "", "EverQuest logs (eqlog_*.txt);;Text files (*.txt)")
        if path:
            self.import_requested.emit(path)

    def save(self) -> None:
        self.settings.setValue("player_name", self.player.text().strip() or "Player")
        self.settings.setValue("selected_log", self.log_path.text())
        self.settings.setValue("encounter_timeout", self.timeout.value())
        self.settings.setValue("overlay_visible", self.overlay.isChecked())
        self.settings.setValue("overlay_click_through", self.click_through.isChecked())
        self.settings.setValue("loot_notifications", self.loot_notifications.isChecked())
        self.settings.sync()
        QMessageBox.information(self, "Settings Saved", "Settings saved. Restart to apply a changed character name.")

    def emit_overlay(self) -> None:
        self.overlay_changed.emit(self.overlay.isChecked(), self.click_through.isChecked())
