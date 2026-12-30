"""Main application window and navigation."""

from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from app.services import FinanceService
from app.ui.pages.budgets import BudgetsPage
from app.ui.pages.categories import CategoriesPage
from app.ui.pages.dashboard import DashboardPage
from app.ui.pages.reports import ReportsPage
from app.ui.pages.settings import SettingsPage
from app.ui.pages.transactions import TransactionsPage
from app.ui.theme import apply_theme


def _application_icon() -> QIcon:
    candidates: list[Path] = []
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        candidates.append(Path(meipass) / "app-icon.png")
    # Project root (source checkout): app/ui/main_window.py -> parents[2]
    candidates.append(Path(__file__).resolve().parents[2] / "app-icon.png")
    # Next to the executable (packaged builds).
    candidates.append(Path(sys.argv[0]).resolve().parent / "app-icon.png")
    for path in candidates:
        if path.is_file():
            icon = QIcon(str(path))
            if not icon.isNull():
                return icon
    return QIcon()


class MainWindow(QMainWindow):
    def __init__(
        self,
        finance: FinanceService,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.finance = finance
        self.pages: dict[str, QWidget] = {}
        self.nav_buttons: dict[str, QPushButton] = {}
        self._theme = self.finance.settings.get("theme", "light") or "light"

        app = QApplication.instance()
        if app is not None:
            apply_theme(app, self._theme)

        self.setWindowTitle("مدیریت مالی شخصی")
        self.setWindowIcon(_application_icon())
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.resize(1180, 740)
        self.setMinimumSize(980, 620)
        self._build_ui()
        self._connect_signals()
        self.navigate("dashboard")

    def _build_ui(self) -> None:
        root = QWidget()
        root.setObjectName("appRoot")
        layout = QHBoxLayout(root)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(232)
        sidebar_layout = QVBoxLayout(sidebar)
        sidebar_layout.setContentsMargins(20, 24, 20, 20)
        sidebar_layout.setSpacing(8)

        brand_row = QHBoxLayout()
        brand_row.setSpacing(11)
        logo = QLabel()
        logo.setObjectName("brandLogo")
        logo.setFixedSize(46, 46)
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon = _application_icon()
        if not icon.isNull():
            logo.setPixmap(icon.pixmap(46, 46))
            logo.setStyleSheet("background: transparent; border: none;")
        else:
            logo.setText("م")
        brand_text = QVBoxLayout()
        brand_text.setSpacing(1)
        brand_title = QLabel("مدیریت مالی")
        brand_title.setObjectName("brandTitle")
        brand_subtitle = QLabel("دفترچه هزینه‌های من")
        brand_subtitle.setObjectName("brandSubtitle")
        brand_text.addWidget(brand_title)
        brand_text.addWidget(brand_subtitle)
        brand_row.addWidget(logo)
        brand_row.addLayout(brand_text, 1)
        sidebar_layout.addLayout(brand_row)
        sidebar_layout.addSpacing(22)

        self.button_group = QButtonGroup(self)
        self.button_group.setExclusive(True)

        nav_items = (
            ("dashboard", "داشبورد"),
            ("transactions", "تراکنش‌ها"),
            ("categories", "دسته‌بندی‌ها"),
            ("budgets", "بودجه‌ها"),
            ("reports", "گزارش‌ها"),
            ("settings", "تنظیمات"),
        )
        for key, label in nav_items:
            button = QPushButton(label)
            button.setObjectName("navButton")
            button.setCheckable(True)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.clicked.connect(
                lambda _checked=False, value=key: self.navigate(value)
            )
            self.button_group.addButton(button)
            self.nav_buttons[key] = button
            sidebar_layout.addWidget(button)

        sidebar_layout.addStretch(1)
        footer = QLabel("کاملاً آفلاین\nداده‌ها روی این دستگاه ذخیره می‌شود")
        footer.setObjectName("sidebarFooter")
        footer.setAlignment(Qt.AlignmentFlag.AlignCenter)
        footer.setWordWrap(True)
        sidebar_layout.addWidget(footer)

        self.stack = QStackedWidget()
        self.pages = {
            "dashboard": DashboardPage(self.finance),
            "transactions": TransactionsPage(self.finance),
            "categories": CategoriesPage(self.finance),
            "budgets": BudgetsPage(self.finance),
            "reports": ReportsPage(self.finance),
            "settings": SettingsPage(self.finance),
        }
        for page in self.pages.values():
            self.stack.addWidget(page)

        layout.addWidget(sidebar)
        layout.addWidget(self.stack, 1)
        self.setCentralWidget(root)

    def _connect_signals(self) -> None:
        dashboard = self.pages["dashboard"]
        transactions = self.pages["transactions"]
        categories = self.pages["categories"]
        budgets = self.pages["budgets"]
        settings = self.pages["settings"]

        dashboard.dataChanged.connect(self._refresh_all_pages)
        transactions.dataChanged.connect(self._refresh_all_pages)
        categories.dataChanged.connect(self._refresh_all_pages)
        budgets.dataChanged.connect(self._refresh_all_pages)
        dashboard.transactionsRequested.connect(
            lambda: self.navigate("transactions")
        )
        dashboard.budgetsRequested.connect(lambda: self.navigate("budgets"))
        settings.themeChanged.connect(self._change_theme)

    def navigate(self, key: str) -> None:
        page = self.pages.get(key)
        if page is None:
            return
        self.stack.setCurrentWidget(page)
        button = self.nav_buttons.get(key)
        if button is not None:
            button.setChecked(True)
        refresh = getattr(page, "refresh", None)
        if callable(refresh):
            refresh()

    def _refresh_all_pages(self) -> None:
        for page in self.pages.values():
            refresh = getattr(page, "refresh", None)
            if callable(refresh):
                refresh()

    def _change_theme(self, theme: str) -> None:
        apply_theme(QApplication.instance(), theme)
        self._refresh_all_pages()
