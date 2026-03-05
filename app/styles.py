DARK_THEME = """
QMainWindow {
    background-color: #1a1a2e;
}
QWidget {
    background-color: #1a1a2e;
    color: #e0e0e0;
    font-family: "Segoe UI", Arial, sans-serif;
    font-size: 13px;
}
QLabel {
    color: #e0e0e0;
    background: transparent;
}
QPushButton {
    background-color: #16213e;
    color: #e0e0e0;
    border: 1px solid #0f3460;
    border-radius: 6px;
    padding: 8px 16px;
    font-weight: bold;
    min-height: 28px;
}
QPushButton:hover {
    background-color: #0f3460;
    border-color: #533483;
}
QPushButton:pressed {
    background-color: #533483;
}
QPushButton:disabled {
    background-color: #2a2a3e;
    color: #606060;
    border-color: #333;
}
QPushButton#accent {
    background-color: #e94560;
    border: none;
    color: white;
}
QPushButton#accent:hover {
    background-color: #ff6b6b;
}
QLineEdit, QSpinBox, QDoubleSpinBox, QTimeEdit {
    background-color: #16213e;
    color: #e0e0e0;
    border: 1px solid #0f3460;
    border-radius: 4px;
    padding: 6px 10px;
    min-height: 24px;
}
QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QTimeEdit:focus {
    border-color: #533483;
}
QListWidget {
    background-color: #16213e;
    color: #e0e0e0;
    border: 1px solid #0f3460;
    border-radius: 6px;
    padding: 4px;
    outline: none;
}
QListWidget::item {
    padding: 8px 12px;
    border-radius: 4px;
    margin: 2px;
}
QListWidget::item:selected {
    background-color: #533483;
    color: white;
}
QListWidget::item:hover {
    background-color: #0f3460;
}
QScrollBar:vertical {
    background: #1a1a2e;
    width: 10px;
    border-radius: 5px;
}
QScrollBar::handle:vertical {
    background: #0f3460;
    border-radius: 5px;
    min-height: 30px;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}
QGroupBox {
    border: 1px solid #0f3460;
    border-radius: 8px;
    margin-top: 12px;
    padding-top: 20px;
    font-weight: bold;
    color: #e94560;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 12px;
    padding: 0 6px;
}
QSlider::groove:horizontal {
    height: 6px;
    background: #16213e;
    border-radius: 3px;
}
QSlider::handle:horizontal {
    background: #e94560;
    width: 16px;
    height: 16px;
    margin: -5px 0;
    border-radius: 8px;
}
QSlider::sub-page:horizontal {
    background: #533483;
    border-radius: 3px;
}
QProgressBar {
    background-color: #16213e;
    border: 1px solid #0f3460;
    border-radius: 6px;
    text-align: center;
    color: white;
    min-height: 20px;
}
QProgressBar::chunk {
    background-color: #533483;
    border-radius: 5px;
}
QComboBox {
    background-color: #16213e;
    color: #e0e0e0;
    border: 1px solid #0f3460;
    border-radius: 4px;
    padding: 6px 10px;
    min-height: 24px;
}
QComboBox:hover {
    border-color: #533483;
}
QComboBox::drop-down {
    border: none;
    width: 24px;
}
QComboBox QAbstractItemView {
    background-color: #16213e;
    color: #e0e0e0;
    border: 1px solid #0f3460;
    selection-background-color: #533483;
}
QTabWidget::pane {
    border: 1px solid #0f3460;
    border-radius: 6px;
    background: #1a1a2e;
}
QTabBar::tab {
    background: #16213e;
    color: #e0e0e0;
    padding: 8px 20px;
    border-top-left-radius: 6px;
    border-top-right-radius: 6px;
    margin-right: 2px;
}
QTabBar::tab:selected {
    background: #533483;
    color: white;
}
QTabBar::tab:hover:!selected {
    background: #0f3460;
}
QTextEdit {
    background-color: #16213e;
    color: #e0e0e0;
    border: 1px solid #0f3460;
    border-radius: 6px;
    padding: 8px;
}
QSplitter::handle {
    background: #0f3460;
    width: 2px;
}
"""

TITLE_FONT_COLOR = "#C0C0C0"
TITLE_STROKE_COLOR = "#404040"
SUBTITLE_FONT_COLOR = "#C0C0C0"
SUBTITLE_STROKE_COLOR = "#404040"

DEFAULT_FONT_FAMILY = "Arial"
DEFAULT_FONT_SIZE = 48
DEFAULT_TITLE_FONT_SIZE = 64
