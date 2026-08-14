"""Optional compact always-on-top encounter overlay."""

from __future__ import annotations

from PySide6.QtCore import QPoint, QSettings, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

from eql_journal.encounters.encounter_manager import EncounterSnapshot


class MiniOverlay(QWidget):
    def __init__(self, settings: QSettings) -> None:
        super().__init__()
        self.settings = settings
        self.drag_origin: QPoint | None = None
        self.setObjectName("miniOverlay")
        self.setWindowTitle("EQL Combat Journal Overlay")
        self.resize(330, 125)
        self.setMinimumSize(250, 82)
        self.label = QLabel("Waiting for combat")
        self.label.setStyleSheet("font-size: 12pt; font-weight: 600; color: white; padding: 10px;")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(3, 3, 3, 3)
        layout.addWidget(self.label)
        self.setStyleSheet("QWidget#miniOverlay { background: rgba(8, 13, 20, 215); border: 1px solid #4c718a; border-radius: 7px; }")
        geometry = settings.value("overlay_geometry")
        if geometry:
            self.restoreGeometry(geometry)
        self.set_click_through(False)

    def set_click_through(self, enabled: bool) -> None:
        was_visible = self.isVisible()
        flags = Qt.WindowType.Tool | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.FramelessWindowHint
        if enabled:
            flags |= Qt.WindowType.WindowTransparentForInput
        self.setWindowFlags(flags)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        if was_visible:
            self.show()

    def refresh(self, encounter: EncounterSnapshot | None) -> None:
        if encounter is None:
            self.label.setText("Waiting for combat")
            return
        self.label.setText(
            f"⚔ {encounter.player_dps:,.0f} DPS  |  🐾 {encounter.pet_dps:,.0f}  |  ✚ {encounter.hps:,.0f} HPS\n"
            f"Combined: {encounter.combined_dps:,.0f}    Mob: {encounter.creature}"
        )

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.drag_origin = event.globalPosition().toPoint() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self.drag_origin is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint() - self.drag_origin)

    def mouseReleaseEvent(self, _event: QMouseEvent) -> None:
        self.drag_origin = None

    def closeEvent(self, event: object) -> None:
        self.settings.setValue("overlay_geometry", self.saveGeometry())
        event.accept()  # type: ignore[attr-defined]
