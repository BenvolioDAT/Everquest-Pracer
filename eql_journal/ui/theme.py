"""Application-wide dark theme."""

DARK_STYLESHEET = """
QWidget { background: #121820; color: #e7edf5; font-family: "Segoe UI"; font-size: 10pt; }
QMainWindow, QDialog { background: #0e141b; }
QFrame#metricCard { background: #1a2330; border: 1px solid #293646; border-radius: 8px; }
QLabel#metricValue { color: #7fd6ff; font-size: 22pt; font-weight: 700; }
QLabel#metricTitle { color: #9eafc2; font-size: 9pt; }
QLabel#pageTitle { font-size: 19pt; font-weight: 650; }
QLabel#muted { color: #8ea0b4; }
QLabel#lootNotice { background: #173529; color: #a8f0c5; border: 1px solid #286348; border-radius: 5px; padding: 7px; }
QPushButton { background: #253447; border: 1px solid #34475e; border-radius: 5px; padding: 7px 12px; }
QPushButton:hover { background: #30445b; }
QPushButton:checked, QPushButton#primary { background: #146b93; border-color: #2a9bca; }
QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QListWidget {
    background: #18212c; border: 1px solid #344354; border-radius: 4px; padding: 6px;
}
QTableWidget { background: #131b24; alternate-background-color: #17222d; gridline-color: #263545; border: 1px solid #293849; }
QHeaderView::section { background: #202d3b; color: #cdd9e5; padding: 7px; border: 0; border-right: 1px solid #304154; }
QTableWidget::item:selected, QListWidget::item:selected { background: #175f80; }
QListWidget#navigation { background: #111821; border: 0; padding: 8px; font-size: 11pt; }
QListWidget#navigation::item { padding: 11px; border-radius: 5px; }
QProgressBar { border: 1px solid #344354; border-radius: 4px; text-align: center; }
QProgressBar::chunk { background: #1781ad; }
QToolTip { background: #263545; color: white; border: 1px solid #536a82; padding: 5px; }
"""
