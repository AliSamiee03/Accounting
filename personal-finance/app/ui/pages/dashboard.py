"""Dashboard with monthly totals, budget status, and recent activity."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from app.services import FinanceService
from app.ui.dialogs import TransactionDialog
from app.ui.formatting import (
    format_toman,
    month_date_range,
    to_persian_digits,
)
from app.ui.theme import current_colors
from app.ui.widgets import (
    BudgetProgressRow,
    Card,
    MonthSelector,
    PageHeader,
    StatCard,
    TransactionsTable,
    empty_label,
)


class DashboardPage(QWidget):
    dataChanged = Signal()
    transactionsRequested = Signal()
    budgetsRequested = Signal()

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
            "داشبورد",
            "نمای کلی درآمد، هزینه و بودجه‌های شما",
        )
        self.month_selector = MonthSelector()
        self.month_selector.monthChanged.connect(lambda _key: self.refresh())
        header.add_action(self.month_selector)

        add_button = QPushButton("+ تراکنش جدید")
        add_button.setObjectName("primaryButton")
        add_button.setCursor(Qt.CursorShape.PointingHandCursor)
        add_button.clicked.connect(self._add_transaction)
        header.add_action(add_button)
        root.addWidget(header)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        content = QWidget()
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(0, 0, 4, 0)
        content_layout.setSpacing(16)

        stats = QGridLayout()
        stats.setHorizontalSpacing(14)
        stats.setVerticalSpacing(14)
        self.income_card = StatCard("درآمد این ماه")
        self.expense_card = StatCard("هزینه این ماه")
        self.balance_card = StatCard("تراز این ماه")
        self.budget_card = StatCard("بودجه این ماه")
        stats.addWidget(self.income_card, 0, 0)
        stats.addWidget(self.expense_card, 0, 1)
        stats.addWidget(self.balance_card, 1, 0)
        stats.addWidget(self.budget_card, 1, 1)
        stats.setColumnStretch(0, 1)
        stats.setColumnStretch(1, 1)
        content_layout.addLayout(stats)

        budget_section = Card()
        budget_header = QHBoxLayout()
        budget_title = QLabel("وضعیت بودجه")
        budget_title.setObjectName("sectionTitle")
        budget_link = QPushButton("مدیریت بودجه‌ها")
        budget_link.setObjectName("linkButton")
        budget_link.setCursor(Qt.CursorShape.PointingHandCursor)
        budget_link.clicked.connect(self.budgetsRequested.emit)
        budget_header.addWidget(budget_title)
        budget_header.addStretch(1)
        budget_header.addWidget(budget_link)
        budget_section.body.addLayout(budget_header)

        self.budget_rows_widget = QWidget()
        self.budget_rows_layout = QVBoxLayout(self.budget_rows_widget)
        self.budget_rows_layout.setContentsMargins(0, 0, 0, 0)
        self.budget_rows_layout.setSpacing(8)
        budget_section.body.addWidget(self.budget_rows_widget)
        content_layout.addWidget(budget_section)

        recent_section = Card()
        recent_header = QHBoxLayout()
        recent_title = QLabel("تراکنش‌های اخیر")
        recent_title.setObjectName("sectionTitle")
        recent_link = QPushButton("همه تراکنش‌ها")
        recent_link.setObjectName("linkButton")
        recent_link.setCursor(Qt.CursorShape.PointingHandCursor)
        recent_link.clicked.connect(self.transactionsRequested.emit)
        recent_header.addWidget(recent_title)
        recent_header.addStretch(1)
        recent_header.addWidget(recent_link)
        recent_section.body.addLayout(recent_header)

        self.recent_table = TransactionsTable(compact=True)
        self.recent_table.setFixedHeight(6 * 46 + 58)
        self.recent_table.setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        recent_section.body.addWidget(self.recent_table)
        content_layout.addWidget(recent_section)

        scroll.setWidget(content)
        root.addWidget(scroll, 1)

    def _clear_budget_rows(self) -> None:
        while self.budget_rows_layout.count():
            item = self.budget_rows_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

    def refresh(self) -> None:
        colors = current_colors()
        month_key = self.month_selector.month_key()
        start_date, end_date = month_date_range(month_key)

        totals = self.finance.transactions.totals(
            start_date=start_date,
            end_date=end_date,
        )
        statuses = self.finance.budgets.list_with_spending(
            month=month_key,
            start_date=start_date,
            end_date=end_date,
        )

        self.income_card.set_value(
            format_toman(totals.income),
            hint=f"{to_persian_digits(len(self.finance.transactions.list_filtered(start_date=start_date, end_date=end_date, transaction_type='income')))} تراکنش درآمد",
            color=colors["income"],
        )
        self.expense_card.set_value(
            format_toman(totals.expense),
            hint=f"{to_persian_digits(len(self.finance.transactions.list_filtered(start_date=start_date, end_date=end_date, transaction_type='expense')))} تراکنش هزینه",
            color=colors["expense"],
        )
        balance_color = colors["income"] if totals.balance >= 0 else colors["expense"]
        self.balance_card.set_value(
            format_toman(totals.balance),
            hint="درآمد منهای هزینه‌های این ماه",
            color=balance_color,
        )

        if statuses:
            total_budget = sum(status.amount for status in statuses)
            total_spent = sum(status.spent for status in statuses)
            usage = (total_spent / total_budget * 100) if total_budget else 0
            if total_spent > total_budget:
                hint = (
                    f"{format_toman(total_spent - total_budget)} بیش از بودجه"
                )
                budget_color = colors["danger"]
            else:
                hint = f"{format_toman(total_budget - total_spent)} باقی‌مانده"
                budget_color = colors["income"]
            self.budget_card.set_value(
                f"{to_persian_digits(round(usage))}٪ مصرف‌شده",
                hint=hint,
                color=budget_color,
            )
        else:
            self.budget_card.set_value(
                "—",
                hint="برای این ماه بودجه‌ای ثبت نشده است.",
                color=colors["muted"],
            )

        self._clear_budget_rows()
        if not statuses:
            self.budget_rows_layout.addWidget(
                empty_label("هنوز برای این ماه بودجه‌ای تعریف نشده است.")
            )
        else:
            for status in statuses[:4]:
                row = BudgetProgressRow()
                row.set_status(status)
                self.budget_rows_layout.addWidget(row)
            if len(statuses) > 4:
                more = QLabel(
                    f"و {to_persian_digits(len(statuses) - 4)} بودجه دیگر"
                )
                more.setObjectName("mutedLabel")
                self.budget_rows_layout.addWidget(more)

        categories = {
            category.id: category.name
            for category in self.finance.categories.list_all()
        }
        recent = self.finance.transactions.list_filtered(limit=6)
        self.recent_table.set_transactions(recent, categories)

    def _add_transaction(self) -> None:
        dialog = TransactionDialog(self.finance, parent=self)
        if dialog.exec() == TransactionDialog.DialogCode.Accepted:
            self.refresh()
            self.dataChanged.emit()
