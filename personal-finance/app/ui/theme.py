"""Light and dark themes with soft green accents."""

from __future__ import annotations

from string import Template

from PySide6.QtGui import QColor, QFont, QPalette
from PySide6.QtWidgets import QApplication

LIGHT_COLORS = {
    "bg": "#f3f7f3",
    "sidebar": "#fbfdfb",
    "card": "#ffffff",
    "card_alt": "#f7faf7",
    "text": "#1f2a24",
    "muted": "#6d7f74",
    "border": "#e1e9e2",
    "accent": "#2f7d5f",
    "accent_hover": "#276a51",
    "accent_pressed": "#205743",
    "accent_soft": "#e6f2ea",
    "accent_text": "#ffffff",
    "danger": "#b24a42",
    "danger_soft": "#f8e7e5",
    "warning": "#b7791f",
    "income": "#2f7d5f",
    "expense": "#b24a42",
    "table_header": "#f7faf7",
    "input_bg": "#ffffff",
}

DARK_COLORS = {
    "bg": "#121b16",
    "sidebar": "#16211b",
    "card": "#1a2620",
    "card_alt": "#1e2b24",
    "text": "#e7efe9",
    "muted": "#9ab0a2",
    "border": "#2a3a31",
    "accent": "#5fbd92",
    "accent_hover": "#74cba3",
    "accent_pressed": "#4da77f",
    "accent_soft": "#203b2e",
    "accent_text": "#102018",
    "danger": "#e07a70",
    "danger_soft": "#3a2421",
    "warning": "#d9a441",
    "income": "#6fcaa1",
    "expense": "#e58b82",
    "table_header": "#1e2b24",
    "input_bg": "#16211b",
}

_active_colors = LIGHT_COLORS

_STYLESHEET = Template(
    """
    * {
        font-family: "Vazirmatn", "Noto Sans Arabic", "DejaVu Sans";
    }
    QWidget {
        color: $text;
        font-size: 10.5pt;
    }
    QMainWindow, QDialog {
        background-color: $bg;
    }
    QWidget#appRoot {
        background-color: $bg;
    }

    QFrame#sidebar {
        background-color: $sidebar;
        border-left: 1px solid $border;
    }
    QLabel#brandLogo {
        background-color: $accent;
        color: $accent_text;
        border-radius: 14px;
        font-size: 15pt;
        font-weight: 700;
    }
    QLabel#brandTitle {
        font-size: 15pt;
        font-weight: 700;
        color: $text;
    }
    QLabel#brandSubtitle {
        color: $muted;
        font-size: 9pt;
    }
    QLabel#sidebarFooter {
        color: $muted;
        font-size: 8.5pt;
    }

    QPushButton#navButton {
        background-color: transparent;
        color: $muted;
        text-align: right;
        border: none;
        border-radius: 10px;
        padding: 11px 16px;
        font-size: 11pt;
        font-weight: 500;
    }
    QPushButton#navButton:hover {
        background-color: $accent_soft;
        color: $text;
    }
    QPushButton#navButton:checked {
        background-color: $accent_soft;
        color: $accent;
        font-weight: 700;
    }

    QLabel#pageTitle {
        font-size: 21pt;
        font-weight: 700;
        color: $text;
    }
    QLabel#pageSubtitle {
        color: $muted;
        font-size: 10pt;
    }
    QFrame#sectionLogo {
        background-color: $accent_soft;
        border: 1px solid $border;
        border-radius: 16px;
    }
    QLabel#sectionLogoGlyph {
        color: $accent;
        font-size: 20pt;
        font-weight: 700;
    }
    QFrame#dayHeader {
        background-color: $card_alt;
        border: 1px solid $danger_soft;
        border-right: 4px solid $danger;
        border-radius: 10px;
    }
    QLabel#dayHeaderIcon {
        background-color: $danger_soft;
        border-radius: 14px;
    }
    QLabel#dayHeaderDate {
        color: $text;
        font-size: 10.5pt;
        font-weight: 700;
    }
    QLabel#dayHeaderCount {
        color: $muted;
        font-size: 9pt;
    }
    QLabel#dayExpenseChip {
        background-color: $danger_soft;
        color: $danger;
        border: 1px solid $danger;
        border-radius: 11px;
        padding: 6px 14px;
        font-size: 10pt;
        font-weight: 700;
    }
    QLabel#dayIncomeChip {
        background-color: $card;
        color: $income;
        border: 1px solid $border;
        border-radius: 10px;
        padding: 5px 12px;
        font-size: 9.5pt;
        font-weight: 700;
    }
    QFrame#txnSummaryCard {
        background-color: $card;
        border: 1px solid $border;
        border-radius: 12px;
    }
    QLabel#txnSummaryTitle {
        color: $muted;
        font-size: 9pt;
        font-weight: 500;
    }
    QLabel#txnSummaryValue {
        color: $text;
        font-size: 14pt;
        font-weight: 700;
    }
    QLabel#sectionTitle {
        font-size: 13pt;
        font-weight: 700;
        color: $text;
    }
    QLabel#mutedLabel {
        color: $muted;
    }
    QLabel#monthLabel {
        font-size: 12pt;
        font-weight: 700;
        color: $text;
        padding: 4px 10px;
    }
    QLabel#statTitle {
        color: $muted;
        font-size: 9.5pt;
        font-weight: 500;
    }
    QLabel#statValue {
        font-size: 17pt;
        font-weight: 700;
        color: $text;
    }
    QLabel#statHint {
        color: $muted;
        font-size: 9pt;
    }
    QLabel#emptyLabel {
        color: $muted;
        padding: 26px;
    }

    QFrame#card {
        background-color: $card;
        border: 1px solid $border;
        border-radius: 14px;
    }
    QFrame#budgetRow {
        background-color: $card_alt;
        border: 1px solid $border;
        border-radius: 10px;
    }

    QPushButton#primaryButton {
        background-color: $accent;
        color: $accent_text;
        border: none;
        border-radius: 9px;
        padding: 9px 20px;
        font-weight: 700;
    }
    QPushButton#primaryButton:hover {
        background-color: $accent_hover;
    }
    QPushButton#primaryButton:pressed {
        background-color: $accent_pressed;
    }
    QPushButton#primaryButton:disabled {
        background-color: $border;
        color: $muted;
    }
    QPushButton#ghostButton {
        background-color: transparent;
        color: $accent;
        border: 1px solid $border;
        border-radius: 9px;
        padding: 8px 15px;
        font-weight: 600;
    }
    QPushButton#ghostButton:hover {
        background-color: $accent_soft;
        border-color: $accent;
    }
    QPushButton#dangerButton {
        background-color: transparent;
        color: $danger;
        border: 1px solid $danger_soft;
        border-radius: 9px;
        padding: 7px 13px;
        font-weight: 600;
    }
    QPushButton#dangerButton:hover {
        background-color: $danger_soft;
    }
    QPushButton#linkButton {
        background-color: transparent;
        border: none;
        color: $accent;
        padding: 3px 6px;
        font-weight: 600;
    }
    QPushButton#linkButton:hover {
        color: $accent_hover;
        text-decoration: underline;
    }
    QPushButton#linkDangerButton {
        background-color: transparent;
        border: none;
        color: $danger;
        padding: 3px 6px;
        font-weight: 600;
    }
    QPushButton#linkDangerButton:hover {
        text-decoration: underline;
    }

    QLineEdit, QComboBox, QPlainTextEdit, QTextEdit {
        background-color: $input_bg;
        border: 1px solid $border;
        border-radius: 9px;
        padding: 8px 11px;
        selection-background-color: $accent;
        selection-color: $accent_text;
    }
    QLineEdit:focus, QComboBox:focus, QPlainTextEdit:focus, QTextEdit:focus {
        border-color: $accent;
    }
    QLineEdit:disabled, QComboBox:disabled {
        color: $muted;
        background-color: $card_alt;
    }
    QComboBox::drop-down {
        border: none;
        width: 28px;
    }
    QComboBox QAbstractItemView {
        background-color: $card;
        color: $text;
        border: 1px solid $border;
        selection-background-color: $accent_soft;
        selection-color: $text;
        outline: none;
        padding: 4px;
    }
    QPlainTextEdit, QTextEdit {
        padding: 8px;
    }

    QTableWidget {
        background-color: $card;
        alternate-background-color: $card_alt;
        border: 1px solid $border;
        border-radius: 12px;
        gridline-color: transparent;
        selection-background-color: $accent_soft;
        selection-color: $text;
        outline: none;
    }
    QTableWidget::item {
        padding: 7px;
        border-bottom: 1px solid $border;
    }
    QTableWidget::item:selected {
        background-color: $accent_soft;
        color: $text;
    }
    QHeaderView::section {
        background-color: $table_header;
        color: $muted;
        border: none;
        padding: 10px 8px;
        font-weight: 700;
    }
    QTableCornerButton::section {
        background-color: $table_header;
        border: none;
    }

    QProgressBar {
        background-color: $accent_soft;
        border: none;
        border-radius: 5px;
        min-height: 9px;
        max-height: 9px;
        text-align: center;
        color: transparent;
    }
    QProgressBar::chunk {
        background-color: $accent;
        border-radius: 5px;
    }
    QProgressBar#progressWarning::chunk {
        background-color: $warning;
    }
    QProgressBar#progressDanger::chunk {
        background-color: $danger;
    }
    QProgressBar#progressIncome::chunk {
        background-color: $income;
    }
    QProgressBar#progressExpense::chunk {
        background-color: $expense;
    }

    QLabel#badgeIncome {
        background-color: $accent_soft;
        color: $income;
        border-radius: 8px;
        padding: 3px 9px;
        font-size: 9pt;
        font-weight: 700;
    }
    QLabel#badgeExpense {
        background-color: $danger_soft;
        color: $danger;
        border-radius: 8px;
        padding: 3px 9px;
        font-size: 9pt;
        font-weight: 700;
    }

    QScrollArea {
        border: none;
        background-color: transparent;
    }
    QScrollArea > QWidget > QWidget {
        background-color: transparent;
    }
    QScrollBar:vertical {
        background-color: transparent;
        width: 10px;
        margin: 2px;
    }
    QScrollBar::handle:vertical {
        background-color: $border;
        border-radius: 5px;
        min-height: 30px;
    }
    QScrollBar::handle:vertical:hover {
        background-color: $muted;
    }
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
        height: 0;
    }

    QMessageBox {
        background-color: $card;
    }
    QToolTip {
        background-color: $card;
        color: $text;
        border: 1px solid $border;
        padding: 6px;
    }
    """
)


def current_colors() -> dict[str, str]:
    return _active_colors


def apply_theme(app: QApplication, theme: str) -> None:
    """Apply a named theme (``light`` or ``dark``) to the application."""
    global _active_colors
    _active_colors = DARK_COLORS if str(theme).lower() == "dark" else LIGHT_COLORS

    font = QFont()
    font.setFamilies(["Vazirmatn", "Noto Sans Arabic", "DejaVu Sans"])
    font.setPointSizeF(10.5)
    app.setFont(font)

    palette = app.palette()
    palette.setColor(QPalette.ColorRole.Window, QColor(_active_colors["bg"]))
    palette.setColor(QPalette.ColorRole.Base, QColor(_active_colors["input_bg"]))
    palette.setColor(QPalette.ColorRole.AlternateBase, QColor(_active_colors["card_alt"]))
    palette.setColor(QPalette.ColorRole.Text, QColor(_active_colors["text"]))
    palette.setColor(QPalette.ColorRole.WindowText, QColor(_active_colors["text"]))
    palette.setColor(QPalette.ColorRole.Button, QColor(_active_colors["card"]))
    palette.setColor(QPalette.ColorRole.ButtonText, QColor(_active_colors["text"]))
    palette.setColor(QPalette.ColorRole.Highlight, QColor(_active_colors["accent"]))
    palette.setColor(
        QPalette.ColorRole.HighlightedText, QColor(_active_colors["accent_text"])
    )
    app.setPalette(palette)
    app.setStyleSheet(_STYLESHEET.substitute(_active_colors))
