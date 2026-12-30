"""Transaction list with search and filters."""

from __future__ import annotations

from PySide6.QtCore import QDate, QPointF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from app.services import FinanceService, NotFoundError, ServiceError
from app.ui.dialogs import TransactionDialog, confirm, show_error
from app.ui.formatting import (
    current_jalali_month_key,
    format_toman,
    iso_to_jalali_date,
    month_date_range,
    to_persian_digits,
)
from app.ui.theme import current_colors
from app.ui.widgets import JalaliDateEdit, PageHeader, TransactionsTable


class TransactionsLogo(QFrame):
    """Small section logo: a receipt with a checkmark."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("sectionLogo")
        self.setFixedSize(58, 58)

    def paintEvent(self, event) -> None:  # noqa: N802
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        colors = current_colors()
        accent = QColor(colors["accent"])
        muted = QColor(colors["muted"])

        # Receipt body
        pen = QPen(accent, 2)
        painter.setPen(pen)
        painter.setBrush(QColor(colors["card"]))
        painter.drawRoundedRect(16, 10, 26, 36, 4, 4)

        # Receipt lines
        line_pen = QPen(muted, 1.6)
        line_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(line_pen)
        painter.drawLine(21, 19, 35, 19)
        painter.drawLine(21, 25, 33, 25)
        painter.drawLine(21, 31, 30, 31)

        # Check badge
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(accent)
        painter.drawEllipse(30, 30, 18, 18)
        check_pen = QPen(QColor(colors["accent_text"]), 2)
        check_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        check_pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(check_pen)
        painter.drawPolyline([
            QPointF(35, 39),
            QPointF(38, 42),
            QPointF(44, 36),
        ])
        painter.end()


class SummaryCard(QFrame):
    def __init__(self, title: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("txnSummaryCard")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(4)
        self.title_label = QLabel(title)
        self.title_label.setObjectName("txnSummaryTitle")
        self.value_label = QLabel("—")
        self.value_label.setObjectName("txnSummaryValue")
        self.value_label.setWordWrap(True)
        layout.addWidget(self.title_label)
        layout.addWidget(self.value_label)

    def set_value(self, value: str, color: str | None = None) -> None:
        self.value_label.setText(value)
        if color:
            self.value_label.setStyleSheet(f"color: {color};")
        else:
            self.value_label.setStyleSheet("")


class TransactionsPage(QWidget):
    dataChanged = Signal()

    def __init__(
        self,
        finance: FinanceService,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.finance = finance
        self._category_names: dict[int, str] = {}
        self._build_ui()
        self.refresh()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(28, 22, 28, 22)
        root.setSpacing(16)

        header_row = QHBoxLayout()
        header_row.setSpacing(14)
        header_row.setContentsMargins(0, 0, 0, 0)
        self.logo = TransactionsLogo()
        header_row.addWidget(self.logo, 0, Qt.AlignmentFlag.AlignTop)
        header = PageHeader(
            "تراکنش‌ها",
            "همه درآمدها و هزینه‌ها به تفکیک روز — مبالغ به تومان",
        )
        add_button = QPushButton("+ تراکنش جدید")
        add_button.setObjectName("primaryButton")
        add_button.setCursor(Qt.CursorShape.PointingHandCursor)
        add_button.clicked.connect(self._add_transaction)
        header.add_action(add_button)
        header_row.addWidget(header, 1)
        root.addLayout(header_row)

        summary = QHBoxLayout()
        summary.setSpacing(12)
        self.expense_summary = SummaryCard("جمع هزینه‌های این نما")
        self.income_summary = SummaryCard("جمع درآمدهای این نما")
        self.net_summary = SummaryCard("تراز این نما")
        summary.addWidget(self.expense_summary, 1)
        summary.addWidget(self.income_summary, 1)
        summary.addWidget(self.net_summary, 1)
        root.addLayout(summary)

        filters = QHBoxLayout()
        filters.setSpacing(10)
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("جستجو در عنوان یا توضیحات…")
        self.search_edit.setClearButtonEnabled(True)
        self.type_combo = QComboBox()
        self.type_combo.addItem("همه انواع", None)
        self.type_combo.addItem("فقط هزینه", "expense")
        self.type_combo.addItem("فقط درآمد", "income")
        self.category_combo = QComboBox()
        reset_button = QPushButton("پاک کردن")
        reset_button.setObjectName("ghostButton")
        reset_button.setCursor(Qt.CursorShape.PointingHandCursor)
        reset_button.clicked.connect(self._reset_filters)

        self.search_edit.setMinimumWidth(250)
        filters.addWidget(self.search_edit, 2)
        filters.addWidget(self.type_combo, 1)
        filters.addWidget(self.category_combo, 1)
        filters.addWidget(reset_button)
        root.addLayout(filters)

        range_row = QHBoxLayout()
        range_row.setSpacing(8)
        self.period_combo = QComboBox()
        self.period_combo.addItem("همه زمان‌ها", "all")
        self.period_combo.addItem("ماه جاری شمسی", "current_month")
        self.period_combo.addItem("ماه قبل شمسی", "previous_month")
        self.period_combo.addItem("بازه دلخواه", "custom")
        self.period_combo.currentIndexChanged.connect(self._on_period_preset_changed)
        range_row.addWidget(self.period_combo)
        range_row.addWidget(QLabel("از:"))
        self.range_start = JalaliDateEdit(compact=True)
        range_row.addWidget(self.range_start)
        range_row.addWidget(QLabel("تا:"))
        self.range_end = JalaliDateEdit(compact=True)
        range_row.addWidget(self.range_end)
        self.empty_days_check = QCheckBox("نمایش روزهای بدون تراکنش")
        self.empty_days_check.setChecked(True)
        range_row.addWidget(self.empty_days_check)
        range_row.addStretch(1)
        root.addLayout(range_row)

        # Internal flag tracking whether a date range filter is active
        self.range_active_check = QCheckBox(self)
        self.range_active_check.setChecked(False)
        self.range_active_check.hide()

        # Default range = current Jalali month, not active until requested
        start_iso, end_iso = month_date_range(current_jalali_month_key())
        for editor in (self.range_start, self.range_end):
            editor.blockSignals(True)
        self.range_start.set_date(iso_to_jalali_date(start_iso))
        self.range_end.set_date(iso_to_jalali_date(end_iso))
        for editor in (self.range_start, self.range_end):
            editor.blockSignals(False)

        self.range_active_check.toggled.connect(self._on_range_toggled)
        self.empty_days_check.toggled.connect(self._load)
        self.range_start.dateChanged.connect(self._on_range_date_changed)
        self.range_end.dateChanged.connect(self._on_range_date_changed)
        self._sync_range_widgets_enabled()

        self.count_label = QLabel()
        self.count_label.setObjectName("mutedLabel")
        root.addWidget(self.count_label)

        self.table = TransactionsTable(grouped=True)
        root.addWidget(self.table, 1)

        self.search_edit.textChanged.connect(self._load)
        self.type_combo.currentIndexChanged.connect(self._load)
        self.category_combo.currentIndexChanged.connect(self._load)
        self.table.editRequested.connect(self._edit_transaction)
        self.table.deleteRequested.connect(self._delete_transaction)

    def _reload_categories(self) -> None:
        previous = self.category_combo.currentData()
        self._category_names = {
            category.id: category.name
            for category in self.finance.categories.list_all()
        }
        self.category_combo.blockSignals(True)
        self.category_combo.clear()
        self.category_combo.addItem("همه دسته‌بندی‌ها", None)
        for category in self.finance.categories.list_all():
            self.category_combo.addItem(category.name, category.id)
        if previous is not None:
            index = self.category_combo.findData(previous)
            if index >= 0:
                self.category_combo.setCurrentIndex(index)
        self.category_combo.blockSignals(False)

    def _apply_range(self) -> None:
        self.period_combo.blockSignals(True)
        self.period_combo.setCurrentIndex(self.period_combo.findData("custom"))
        self.period_combo.blockSignals(False)
        self.range_active_check.setChecked(True)
        self._load()

    def _on_period_preset_changed(self) -> None:
        preset = self.period_combo.currentData()
        from app.ui.formatting import shift_month_key
        if preset in ("current_month", "previous_month"):
            offset = 0 if preset == "current_month" else -1
            month_key = shift_month_key(current_jalali_month_key(), offset)
            start_iso, end_iso = month_date_range(month_key)
            for editor in (self.range_start, self.range_end):
                editor.blockSignals(True)
            self.range_start.set_date(iso_to_jalali_date(start_iso))
            self.range_end.set_date(iso_to_jalali_date(end_iso))
            for editor in (self.range_start, self.range_end):
                editor.blockSignals(False)
            self.range_active_check.setChecked(True)
        elif preset == "all":
            self.range_active_check.setChecked(False)
        else:  # custom
            self.range_active_check.setChecked(True)
        self._sync_range_widgets_enabled()
        self._load()

    def _on_range_toggled(self, _checked: bool) -> None:
        self._sync_range_widgets_enabled()
        self._load()

    def _on_range_date_changed(self, _value) -> None:
        if self.range_active_check.isChecked():
            self._load()

    def _sync_range_widgets_enabled(self) -> None:
        enabled = self.range_active_check.isChecked()
        self.range_start.setEnabled(enabled)
        self.range_end.setEnabled(enabled)
        self.empty_days_check.setEnabled(enabled)
        # keep period combo in sync when user toggles the range checkbox manually
        preset = self.period_combo.currentData()
        if preset in ("current_month", "previous_month") and not enabled:
            self.period_combo.blockSignals(True)
            self.period_combo.setCurrentIndex(0)
            self.period_combo.blockSignals(False)

    def _load(self) -> None:
        start_iso = None
        end_iso = None
        extra_days: list[str] = []
        if self.range_active_check.isChecked():
            start_q = self.range_start.date()
            end_q = self.range_end.date()
            if start_q > end_q:
                start_q, end_q = end_q, start_q
            start_iso = start_q.toString("yyyy-MM-dd")
            end_iso = end_q.toString("yyyy-MM-dd")
            if self.empty_days_check.isChecked():
                cur = start_q
                # cap to avoid huge loops (e.g. 3700 days)
                count = 0
                while cur <= end_q and count < 5000:
                    extra_days.append(cur.toString("yyyy-MM-dd"))
                    cur = cur.addDays(1)
                    count += 1

        transactions = self.finance.transactions.list_filtered(
            transaction_type=self.type_combo.currentData(),
            category_id=self.category_combo.currentData(),
            search=self.search_edit.text(),
            start_date=start_iso,
            end_date=end_iso,
        )
        self.table.set_transactions(transactions, self._category_names, extra_days=extra_days)

        total_expense = sum(t.amount for t in transactions if t.type == "expense")
        total_income = sum(t.amount for t in transactions if t.type == "income")
        net = total_income - total_expense
        colors = current_colors()
        self.expense_summary.set_value(format_toman(total_expense), colors["expense"])
        self.income_summary.set_value(format_toman(total_income), colors["income"])
        net_color = colors["income"] if net >= 0 else colors["expense"]
        net_prefix = "" if net >= 0 else "− "
        self.net_summary.set_value(net_prefix + format_toman(abs(net)), net_color)

        days_set = {t.date for t in transactions}
        if self.range_active_check.isChecked() and self.empty_days_check.isChecked():
            days_set.update(extra_days)
        day_count = len(days_set)
        self.count_label.setText(
            f"{to_persian_digits(len(transactions))} تراکنش در {to_persian_digits(day_count)} روز"
        )

    def _reset_filters(self) -> None:
        self.range_active_check.blockSignals(True)
        self.range_active_check.setChecked(False)
        self.range_active_check.blockSignals(False)
        self.period_combo.blockSignals(True)
        self.period_combo.setCurrentIndex(0)
        self.period_combo.blockSignals(False)
        self._sync_range_widgets_enabled()
        self.search_edit.clear()
        self.type_combo.setCurrentIndex(0)
        self.category_combo.setCurrentIndex(0)
        self._load()

    def refresh(self) -> None:
        self._reload_categories()
        self._load()

    def _add_transaction(self) -> None:
        dialog = TransactionDialog(self.finance, parent=self)
        if dialog.exec() == TransactionDialog.DialogCode.Accepted:
            self.refresh()
            self.dataChanged.emit()

    def _edit_transaction(self, transaction_id: int) -> None:
        try:
            transaction = self.finance.transactions.get(transaction_id)
        except (NotFoundError, ServiceError):
            show_error(self, "تراکنش موردنظر پیدا نشد. فهرست به‌روزرسانی می‌شود.")
            self.refresh()
            return
        dialog = TransactionDialog(
            self.finance,
            transaction=transaction,
            parent=self,
        )
        if dialog.exec() == TransactionDialog.DialogCode.Accepted:
            self.refresh()
            self.dataChanged.emit()

    def _delete_transaction(self, transaction_id: int) -> None:
        try:
            transaction = self.finance.transactions.get(transaction_id)
        except (NotFoundError, ServiceError):
            show_error(self, "تراکنش موردنظر پیدا نشد. فهرست به‌روزرسانی می‌شود.")
            self.refresh()
            return

        if not confirm(
            self,
            f"تراکنش «{transaction.title}» حذف شود؟ این کار قابل بازگشت نیست.",
            title="حذف تراکنش",
            confirm_text="بله، حذف شود",
        ):
            return

        try:
            self.finance.transactions.delete(transaction_id)
        except (NotFoundError, ServiceError):
            show_error(self, "حذف تراکنش انجام نشد. لطفاً دوباره تلاش کنید.")
            self.refresh()
            return

        self.refresh()
        self.dataChanged.emit()
