"""Monthly budget management page."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QBrush, QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QProgressBar,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.models import BudgetStatus
from app.services import FinanceService, NotFoundError, ServiceError
from app.ui.dialogs import BudgetDialog, confirm, show_error
from app.ui.formatting import (
    format_month_key,
    format_toman,
    month_date_range,
    to_persian_digits,
)
from app.ui.theme import current_colors
from app.ui.widgets import MonthSelector, PageHeader, StatCard


class BudgetsPage(QWidget):
    dataChanged = Signal()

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
            "بودجه‌ها",
            "سقف هزینه ماهانه برای هر دسته‌بندی — مبالغ به تومان",
        )
        self.month_selector = MonthSelector()
        self.month_selector.monthChanged.connect(lambda _key: self.refresh())
        header.add_action(self.month_selector)
        add_button = QPushButton("+ بودجه جدید")
        add_button.setObjectName("primaryButton")
        add_button.setCursor(Qt.CursorShape.PointingHandCursor)
        add_button.clicked.connect(self._add_budget)
        header.add_action(add_button)
        root.addWidget(header)

        summary = QHBoxLayout()
        summary.setSpacing(14)
        self.budget_card = StatCard("کل بودجه ماه")
        self.spent_card = StatCard("مصرف‌شده")
        self.remaining_card = StatCard("باقی‌مانده بودجه")
        summary.addWidget(self.budget_card)
        summary.addWidget(self.spent_card)
        summary.addWidget(self.remaining_card)
        root.addLayout(summary)

        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(
            [
                "دسته‌بندی",
                "بودجه",
                "مصرف",
                "باقی‌مانده",
                "پیشرفت",
                "عملیات",
            ]
        )
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(50)
        self.table.setShowGrid(False)
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )
        self.table.setSelectionMode(
            QAbstractItemView.SelectionMode.SingleSelection
        )
        self.table.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers
        )
        header_view = self.table.horizontalHeader()
        header_view.setHighlightSections(False)
        header_view.setStretchLastSection(False)
        header_view.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for column in (1, 2, 3, 4, 5):
            header_view.setSectionResizeMode(
                column, QHeaderView.ResizeMode.ResizeToContents
            )
        root.addWidget(self.table, 1)

        self.empty_label = QLabel()
        self.empty_label.setObjectName("emptyLabel")
        self.empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty_label.setWordWrap(True)
        root.addWidget(self.empty_label)

    @staticmethod
    def _item(
        text: str,
        color: str | None = None,
    ) -> QTableWidgetItem:
        item = QTableWidgetItem(text)
        item.setFlags(
            Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable
        )
        item.setTextAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )
        if color is not None:
            item.setForeground(QBrush(QColor(color)))
        return item

    def _progress_holder(self, status: BudgetStatus) -> QWidget:
        holder = QWidget()
        layout = QHBoxLayout(holder)
        layout.setContentsMargins(8, 4, 8, 4)
        layout.setSpacing(8)

        bar = QProgressBar()
        bar.setRange(0, 100)
        bar.setTextVisible(False)
        bar.setValue(min(100, max(0, round(status.usage_percent))))
        bar.setMinimumWidth(90)
        if status.is_over_budget:
            bar.setObjectName("progressDanger")
        elif status.usage_percent >= 80:
            bar.setObjectName("progressWarning")

        percent = QLabel(f"{to_persian_digits(round(status.usage_percent))}٪")
        percent.setObjectName("mutedLabel")
        layout.addWidget(bar, 1)
        layout.addWidget(percent)
        return holder

    def _statuses(self) -> list[BudgetStatus]:
        start_date, end_date = month_date_range(
            self.month_selector.month_key()
        )
        return self.finance.budgets.list_with_spending(
            month=self.month_selector.month_key(),
            start_date=start_date,
            end_date=end_date,
        )

    def refresh(self) -> None:
        colors = current_colors()
        statuses = self._statuses()
        self.table.setRowCount(0)
        self.table.setRowCount(len(statuses))

        if statuses:
            total_budget = sum(status.amount for status in statuses)
            total_spent = sum(status.spent for status in statuses)
            remaining = total_budget - total_spent
            remaining_color = (
                colors["danger"] if remaining < 0 else colors["income"]
            )
            self.budget_card.set_value(
                format_toman(total_budget),
                hint=f"{to_persian_digits(len(statuses))} بودجه فعال",
                color=colors["text"],
            )
            self.spent_card.set_value(
                format_toman(total_spent),
                hint=f"{to_persian_digits(round(total_spent / total_budget * 100))}٪ از کل بودجه",
                color=colors["expense"],
            )
            self.remaining_card.set_value(
                format_toman(remaining),
                hint=(
                    "بیش از بودجه"
                    if remaining < 0
                    else "قابل استفاده تا پایان ماه"
                ),
                color=remaining_color,
            )
            self.empty_label.hide()
        else:
            self.budget_card.set_value("—", hint="بودجه‌ای ثبت نشده است", color=colors["muted"])
            self.spent_card.set_value("—", hint="", color=colors["muted"])
            self.remaining_card.set_value("—", hint="", color=colors["muted"])
            self.empty_label.setText(
                "برای این ماه بودجه‌ای ثبت نشده است. با دکمه «بودجه جدید» شروع کنید."
            )
            self.empty_label.show()

        for row, status in enumerate(statuses):
            self.table.setItem(row, 0, self._item(status.category_name))
            self.table.setItem(
                row,
                1,
                self._item(format_toman(status.amount, with_unit=False)),
            )
            self.table.setItem(
                row,
                2,
                self._item(format_toman(status.spent, with_unit=False)),
            )
            self.table.setItem(
                row,
                3,
                self._item(
                    format_toman(status.remaining, with_unit=False),
                    colors["danger"] if status.is_over_budget else None,
                ),
            )
            self.table.setCellWidget(row, 4, self._progress_holder(status))

            actions = QWidget()
            actions_layout = QHBoxLayout(actions)
            actions_layout.setContentsMargins(2, 2, 2, 2)
            actions_layout.setSpacing(2)
            edit_button = QPushButton("ویرایش")
            edit_button.setObjectName("linkButton")
            edit_button.setCursor(Qt.CursorShape.PointingHandCursor)
            delete_button = QPushButton("حذف")
            delete_button.setObjectName("linkDangerButton")
            delete_button.setCursor(Qt.CursorShape.PointingHandCursor)
            edit_button.clicked.connect(
                lambda _checked=False, value=status.budget_id: (
                    self._edit_budget(value)
                )
            )
            delete_button.clicked.connect(
                lambda _checked=False, value=status.budget_id: (
                    self._delete_budget(value)
                )
            )
            actions_layout.addWidget(edit_button)
            actions_layout.addWidget(delete_button)
            actions_layout.addStretch(1)
            self.table.setCellWidget(row, 5, actions)

        month_label = format_month_key(self.month_selector.month_key())
        self.empty_label.setText(
            f"برای {month_label} بودجه‌ای ثبت نشده است. "
            "با دکمه «بودجه جدید» شروع کنید."
        )

    def _add_budget(self) -> None:
        dialog = BudgetDialog(
            self.finance,
            month_key=self.month_selector.month_key(),
            parent=self,
        )
        if dialog.exec() == BudgetDialog.DialogCode.Accepted:
            self.refresh()
            self.dataChanged.emit()

    def _edit_budget(self, budget_id: int) -> None:
        try:
            budget = self.finance.budgets.get(budget_id)
        except (NotFoundError, ServiceError):
            show_error(self, "بودجه موردنظر پیدا نشد. فهرست به‌روزرسانی می‌شود.")
            self.refresh()
            return
        dialog = BudgetDialog(
            self.finance,
            budget=budget,
            parent=self,
        )
        if dialog.exec() == BudgetDialog.DialogCode.Accepted:
            self.refresh()
            self.dataChanged.emit()

    def _delete_budget(self, budget_id: int) -> None:
        try:
            budget = self.finance.budgets.get(budget_id)
            status = next(
                status
                for status in self._statuses()
                if status.budget_id == budget_id
            )
        except (NotFoundError, ServiceError, StopIteration):
            show_error(self, "بودجه موردنظر پیدا نشد. فهرست به‌روزرسانی می‌شود.")
            self.refresh()
            return

        if not confirm(
            self,
            f"بودجه «{status.category_name}» برای "
            f"{format_month_key(budget.month)} حذف شود؟",
            title="حذف بودجه",
            confirm_text="بله، حذف شود",
        ):
            return

        try:
            self.finance.budgets.delete(budget_id)
        except (NotFoundError, ServiceError):
            show_error(self, "حذف بودجه انجام نشد. لطفاً دوباره تلاش کنید.")
            self.refresh()
            return

        self.refresh()
        self.dataChanged.emit()
