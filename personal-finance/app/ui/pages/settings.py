"""Application settings page."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QVBoxLayout,
    QWidget,
)

from app.services import FinanceService
from app.ui.widgets import Card, PageHeader


class SettingsPage(QWidget):
    themeChanged = Signal(str)

    def __init__(
        self,
        finance: FinanceService,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.finance = finance
        self._build_ui()
        self.refresh()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(28, 22, 28, 22)
        root.setSpacing(16)

        header = PageHeader(
            "تنظیمات",
            "ترجیحات ظاهری و اطلاعات برنامه",
        )
        root.addWidget(header)

        appearance = Card()
        appearance_title = QLabel("ظاهر برنامه")
        appearance_title.setObjectName("sectionTitle")
        appearance.body.addWidget(appearance_title)
        appearance_hint = QLabel(
            "پوسته روشن با رنگ‌های سبز ملایم پیشنهاد می‌شود؛ پوسته تیره نیز در دسترس است."
        )
        appearance_hint.setObjectName("mutedLabel")
        appearance_hint.setWordWrap(True)
        appearance.body.addWidget(appearance_hint)

        theme_row = QHBoxLayout()
        theme_label = QLabel("پوسته")
        self.theme_combo = QComboBox()
        self.theme_combo.addItem("روشن", "light")
        self.theme_combo.addItem("تیره", "dark")
        self.theme_combo.setMaximumWidth(220)
        theme_row.addWidget(theme_label)
        theme_row.addWidget(self.theme_combo, 1)
        theme_row.addStretch(1)
        appearance.body.addLayout(theme_row)
        self.theme_combo.currentIndexChanged.connect(self._theme_changed)
        root.addWidget(appearance)

        identity = Card()
        identity_title = QLabel("زبان و واحد پول")
        identity_title.setObjectName("sectionTitle")
        identity.body.addWidget(identity_title)
        identity_form = QFormLayout()
        identity_form.setHorizontalSpacing(18)
        identity_form.setVerticalSpacing(10)
        identity_form.addRow("زبان", QLabel("فارسی"))
        identity_form.addRow("واحد پول", QLabel("تومان"))
        identity_form.addRow("جهت رابط", QLabel("راست‌به‌چپ"))
        identity.body.addLayout(identity_form)
        root.addWidget(identity)

        storage = Card()
        storage_title = QLabel("محل ذخیره‌سازی داده‌ها")
        storage_title.setObjectName("sectionTitle")
        storage.body.addWidget(storage_title)
        self.path_edit = QLineEdit(str(self.finance.database.path))
        self.path_edit.setReadOnly(True)
        self.path_edit.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        storage.body.addWidget(self.path_edit)
        storage_hint = QLabel(
            "همه اطلاعات فقط روی همین دستگاه ذخیره می‌شود و برنامه به اینترنت متصل نمی‌شود."
        )
        storage_hint.setObjectName("mutedLabel")
        storage_hint.setWordWrap(True)
        storage.body.addWidget(storage_hint)
        root.addWidget(storage)

        about = Card()
        about_title = QLabel("درباره برنامه")
        about_title.setObjectName("sectionTitle")
        about.body.addWidget(about_title)
        from app import application_version
        about_text = QLabel(
            f"مدیریت مالی شخصی — نسخه {application_version()}\n"
            "دفترچه ساده درآمد و هزینه، با ذخیره‌سازی محلی SQLite. "
            "مبالغ به تومان و به‌صورت عدد صحیح نگهداری می‌شوند."
        )
        about_text.setObjectName("mutedLabel")
        about_text.setWordWrap(True)
        about.body.addWidget(about_text)
        root.addWidget(about)

        root.addStretch(1)

    def refresh(self) -> None:
        theme = self.finance.settings.get("theme", "light") or "light"
        index = self.theme_combo.findData(theme)
        if index < 0:
            index = 0
        self.theme_combo.blockSignals(True)
        self.theme_combo.setCurrentIndex(index)
        self.theme_combo.blockSignals(False)

    def _theme_changed(self) -> None:
        theme = self.theme_combo.currentData()
        self.finance.settings.set("theme", theme)
        self.themeChanged.emit(theme)
