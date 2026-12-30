"""Reports: monthly analysis, custom date range, and category breakdowns."""

from __future__ import annotations

from collections import defaultdict

from PySide6.QtCore import QDate, Qt
from PySide6.QtGui import QBrush, QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QScrollArea,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.services import FinanceService
from app.ui.formatting import (
    date_from_jalali,
    format_month_key,
    format_toman,
    iso_to_jalali_date,
    jalali_parts,
    month_date_range,
    month_key_from_date,
    parse_month_key,
    shift_month_key,
    to_persian_digits,
)
from app.ui.theme import current_colors
from app.ui.widgets import Card, JalaliDateEdit, MonthSelector, PageHeader, StatCard, empty_label


def _pct(part: int, total: int) -> float:
    if total <= 0:
        return 0.0
    return part / total * 100


class ReportsPage(QWidget):
    def __init__(self, finance: FinanceService, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.finance = finance
        self._build_ui()
        self.refresh()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(28, 22, 28, 22)
        root.setSpacing(16)

        header = PageHeader(
            "گزارش‌ها",
            "تحلیل ماهانه، بازه دلخواه و سهم دسته‌بندی‌ها — مبالغ به تومان",
        )
        root.addWidget(header)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        content = QWidget()
        self.content_layout = QVBoxLayout(content)
        self.content_layout.setContentsMargins(0, 0, 4, 0)
        self.content_layout.setSpacing(16)

        # --- Monthly analysis ---
        monthly_card = Card()
        monthly_header = QHBoxLayout()
        monthly_title = QLabel("تحلیل ماهانه (تقویم شمسی)")
        monthly_title.setObjectName("sectionTitle")
        monthly_header.addWidget(monthly_title)
        monthly_header.addStretch(1)
        monthly_header.addWidget(QLabel("تعداد ماه:"))
        self.month_count_combo = QComboBox()
        for n in (6, 12, 24):
            self.month_count_combo.addItem(to_persian_digits(n) + " ماه", n)
        self.month_count_combo.setCurrentIndex(1)
        self.month_count_combo.currentIndexChanged.connect(self.refresh_monthly)
        monthly_header.addWidget(self.month_count_combo)
        monthly_card.body.addLayout(monthly_header)

        self.monthly_table = QTableWidget(0, 5)
        self.monthly_table.setHorizontalHeaderLabels(
            ["ماه", "درآمد", "هزینه", "تراز", "تعداد تراکنش"]
        )
        self._style_table(self.monthly_table)
        hdr = self.monthly_table.horizontalHeader()
        hdr.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for c in (1, 2, 3, 4):
            hdr.setSectionResizeMode(c, QHeaderView.ResizeMode.ResizeToContents)
        self.monthly_table.setMinimumHeight(220)
        self.monthly_table.itemClicked.connect(self._on_month_row_clicked)
        monthly_card.body.addWidget(self.monthly_table)
        monthly_tip = QLabel("با کلیک روی هر ماه، تحلیل دسته‌بندی‌های همان ماه در بخش پایین نمایش داده می‌شود.")
        monthly_tip.setObjectName("mutedLabel")
        monthly_tip.setWordWrap(True)
        monthly_card.body.addWidget(monthly_tip)
        self.monthly_empty = empty_label("تراکنشی برای نمایش تحلیل ماهانه وجود ندارد.")
        monthly_card.body.addWidget(self.monthly_empty)
        self.content_layout.addWidget(monthly_card)

        # --- Custom date range ---
        range_card = Card()
        range_title = QLabel("فیلتر بازه زمانی دلخواه")
        range_title.setObjectName("sectionTitle")
        range_card.body.addWidget(range_title)
        range_hint = QLabel("بازه دلخواه را انتخاب کنید تا جمع درآمد و هزینه همان دوره نمایش داده شود.")
        range_hint.setObjectName("mutedLabel")
        range_hint.setWordWrap(True)
        range_card.body.addWidget(range_hint)

        range_row = QHBoxLayout()
        range_row.setSpacing(10)
        range_row.addWidget(QLabel("از:"))
        self.range_start = JalaliDateEdit()
        range_row.addWidget(self.range_start)
        range_row.addWidget(QLabel("تا:"))
        self.range_end = JalaliDateEdit()
        range_row.addWidget(self.range_end)
        self.range_apply = QPushButton("محاسبه بازه")
        self.range_apply.setObjectName("primaryButton")
        self.range_apply.setCursor(Qt.CursorShape.PointingHandCursor)
        self.range_apply.clicked.connect(self.refresh_range)
        range_row.addWidget(self.range_apply)
        range_row.addStretch(1)
        range_card.body.addLayout(range_row)

        # default range: current Jalali month (block signals during setup)
        self.range_start.dateChanged.connect(lambda _d: self._on_range_edited())
        self.range_end.dateChanged.connect(lambda _d: self._on_range_edited())
        self._set_range_to_current_month()

        stats = QGridLayout()
        stats.setHorizontalSpacing(14)
        stats.setVerticalSpacing(14)
        self.range_income = StatCard("درآمد بازه")
        self.range_expense = StatCard("هزینه بازه")
        self.range_balance = StatCard("تراز بازه")
        self.range_count = StatCard("تعداد تراکنش")
        stats.addWidget(self.range_income, 0, 0)
        stats.addWidget(self.range_expense, 0, 1)
        stats.addWidget(self.range_balance, 0, 2)
        stats.addWidget(self.range_count, 0, 3)
        for i in range(4):
            stats.setColumnStretch(i, 1)
        range_card.body.addLayout(stats)

        self.range_note = QLabel("")
        self.range_note.setObjectName("mutedLabel")
        self.range_note.setWordWrap(True)
        range_card.body.addWidget(self.range_note)
        self.content_layout.addWidget(range_card)

        # --- Category breakdown ---
        breakdown_card = Card()
        breakdown_header = QHBoxLayout()
        breakdown_title = QLabel("تحلیل درصدی دسته‌بندی‌ها")
        breakdown_title.setObjectName("sectionTitle")
        breakdown_header.addWidget(breakdown_title)
        breakdown_header.addStretch(1)
        breakdown_header.addWidget(QLabel("بازه:"))
        self.breakdown_mode = QComboBox()
        self.breakdown_mode.addItem("ماه شمسی انتخابی", "month")
        self.breakdown_mode.addItem("بازه دلخواه بالا", "range")
        self.breakdown_mode.addItem("همه زمان‌ها", "all")
        self.breakdown_mode.currentIndexChanged.connect(self.refresh_breakdown)
        breakdown_header.addWidget(self.breakdown_mode)
        self.breakdown_month = MonthSelector()
        self.breakdown_month.monthChanged.connect(lambda _k: self.refresh_breakdown())
        breakdown_header.addWidget(self.breakdown_month)
        breakdown_card.body.addLayout(breakdown_header)

        tables = QHBoxLayout()
        tables.setSpacing(14)

        expense_col = QVBoxLayout()
        expense_label = QLabel("سهم دسته‌بندی‌های هزینه")
        expense_label.setStyleSheet("font-weight: 700;")
        expense_col.addWidget(expense_label)
        self.expense_breakdown_table = QTableWidget(0, 4)
        self.expense_breakdown_table.setHorizontalHeaderLabels(["دسته‌بندی", "مبلغ", "درصد", "سهم"])
        self._style_table(self.expense_breakdown_table)
        self._setup_breakdown_table(self.expense_breakdown_table)
        expense_col.addWidget(self.expense_breakdown_table)
        self.expense_breakdown_empty = empty_label("هزینه‌ای در این بازه ثبت نشده است.")
        expense_col.addWidget(self.expense_breakdown_empty)
        tables.addLayout(expense_col, 1)

        income_col = QVBoxLayout()
        income_label = QLabel("سهم دسته‌بندی‌های درآمد")
        income_label.setStyleSheet("font-weight: 700;")
        income_col.addWidget(income_label)
        self.income_breakdown_table = QTableWidget(0, 4)
        self.income_breakdown_table.setHorizontalHeaderLabels(["دسته‌بندی", "مبلغ", "درصد", "سهم"])
        self._style_table(self.income_breakdown_table)
        self._setup_breakdown_table(self.income_breakdown_table)
        income_col.addWidget(self.income_breakdown_table)
        self.income_breakdown_empty = empty_label("درآمدی در این بازه ثبت نشده است.")
        income_col.addWidget(self.income_breakdown_empty)
        tables.addLayout(income_col, 1)

        breakdown_card.body.addLayout(tables)
        self.content_layout.addWidget(breakdown_card)

        self.content_layout.addStretch(1)
        scroll.setWidget(content)
        root.addWidget(scroll, 1)

    def _style_table(self, table: QTableWidget) -> None:
        table.verticalHeader().setVisible(False)
        table.verticalHeader().setDefaultSectionSize(40)
        table.setShowGrid(False)
        table.setAlternatingRowColors(True)
        table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        table.horizontalHeader().setHighlightSections(False)
        table.horizontalHeader().setStretchLastSection(False)

    def _setup_breakdown_table(self, table: QTableWidget) -> None:
        hdr = table.horizontalHeader()
        hdr.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        hdr.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        hdr.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        hdr.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        table.setMinimumHeight(180)

    @staticmethod
    def _item(text: str, color: str | None = None) -> QTableWidgetItem:
        item = QTableWidgetItem(text)
        item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
        item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        if color:
            item.setForeground(QBrush(QColor(color)))
        return item

    def _on_range_edited(self) -> None:
        # Always keep range cards consistent with selected dates
        if hasattr(self, "range_income"):
            self.refresh_range()

    def _set_range_to_current_month(self) -> None:
        today = QDate.currentDate()
        y, m, _ = jalali_parts(today)
        start_iso, end_iso = month_date_range(f"{y:04d}-{m:02d}")
        for editor in (self.range_start, self.range_end):
            editor.blockSignals(True)
        self.range_start.set_date(QDate.fromString(start_iso, "yyyy-MM-dd"))
        self.range_end.set_date(QDate.fromString(end_iso, "yyyy-MM-dd"))
        for editor in (self.range_start, self.range_end):
            editor.blockSignals(False)

    def refresh(self) -> None:
        self.refresh_monthly()
        self.refresh_range()
        self.refresh_breakdown()

    def refresh_monthly(self) -> None:
        colors = current_colors()
        n = int(self.month_count_combo.currentData() or 12)
        # recent N Persian months ending at current Jalali month
        today = QDate.currentDate()
        current_key = month_key_from_date(today)
        keys = {shift_month_key(current_key, -i) for i in range(n)}

        transactions = self.finance.transactions.list_filtered()
        # group by Jalali month
        by_month: dict[str, dict[str, int]] = {}
        for t in transactions:
            try:
                mk = month_key_from_date(iso_to_jalali_date(t.date))
            except Exception:
                continue
            keys.add(mk)
            rec = by_month.setdefault(mk, {"income": 0, "expense": 0, "count": 0})
            rec[t.type] = rec.get(t.type, 0) + t.amount
            rec["count"] += 1

        # show newest first
        rows = []
        for mk in sorted(keys, reverse=True):
            rec = by_month.get(mk, {"income": 0, "expense": 0, "count": 0})
            rows.append((mk, rec["income"], rec["expense"], rec["count"]))

        self.monthly_table.setRowCount(len(rows))
        any_data = False
        for row, (mk, income, expense, count) in enumerate(rows):
            balance = income - expense
            if income or expense or count:
                any_data = True
            month_item = self._item(format_month_key(mk))
            month_item.setData(Qt.ItemDataRole.UserRole, mk)
            self.monthly_table.setItem(row, 0, month_item)
            self.monthly_table.setItem(row, 1, self._item(format_toman(income, with_unit=False), colors["income"] if income else None))
            self.monthly_table.setItem(row, 2, self._item(format_toman(expense, with_unit=False), colors["expense"] if expense else None))
            bal_color = colors["income"] if balance > 0 else (colors["expense"] if balance < 0 else None)
            bal_text = format_toman(balance, with_unit=False)
            self.monthly_table.setItem(row, 3, self._item(bal_text, bal_color))
            self.monthly_table.setItem(row, 4, self._item(to_persian_digits(count)))
        self.monthly_empty.setVisible(not any_data)
        self.monthly_table.setVisible(True)
        for col in (1, 2, 3, 4):
            self.monthly_table.resizeColumnToContents(col)

    def _on_month_row_clicked(self, item: QTableWidgetItem) -> None:
        first_col = self.monthly_table.item(item.row(), 0)
        if first_col is None:
            return
        month_key = first_col.data(Qt.ItemDataRole.UserRole)
        if not month_key:
            return
        self.breakdown_mode.blockSignals(True)
        self.breakdown_mode.setCurrentIndex(self.breakdown_mode.findData("month"))
        self.breakdown_mode.blockSignals(False)
        self.breakdown_month.set_month_key(month_key, emit=False)
        self.breakdown_month.setVisible(True)
        self.refresh_breakdown()

    def refresh_range(self) -> None:
        colors = current_colors()
        start = self.range_start.date().toString("yyyy-MM-dd")
        end = self.range_end.date().toString("yyyy-MM-dd")
        if start > end:
            self.range_note.setText("تاریخ شروع نباید بعد از تاریخ پایان باشد.")
            self.range_note.setStyleSheet(f"color: {colors['danger']};")
            for card in (self.range_income, self.range_expense, self.range_balance, self.range_count):
                card.set_value("—", color=colors["muted"])
            return
        self.range_note.setStyleSheet("")
        totals = self.finance.transactions.totals(start_date=start, end_date=end)
        transactions = self.finance.transactions.list_filtered(start_date=start, end_date=end)
        self.range_income.set_value(format_toman(totals.income), hint="جمع درآمد در بازه انتخابی", color=colors["income"])
        self.range_expense.set_value(format_toman(totals.expense), hint="جمع هزینه در بازه انتخابی", color=colors["expense"])
        bal_color = colors["income"] if totals.balance >= 0 else colors["expense"]
        self.range_balance.set_value(format_toman(totals.balance), hint="درآمد منهای هزینه", color=bal_color)
        self.range_count.set_value(to_persian_digits(len(transactions)), hint="تعداد کل تراکنش‌ها در بازه", color=colors["text"])
        # also show jalali labels
        from app.ui.formatting import format_jalali_date_iso
        self.range_note.setText(
            f"از {format_jalali_date_iso(start)} تا {format_jalali_date_iso(end)}"
        )
        # keep breakdown in sync when range mode selected
        if self.breakdown_mode.currentData() == "range":
            self.refresh_breakdown()

    def _breakdown_range(self) -> tuple[str | None, str | None]:
        mode = self.breakdown_mode.currentData()
        if mode == "all":
            return None, None
        if mode == "range":
            start = self.range_start.date().toString("yyyy-MM-dd")
            end = self.range_end.date().toString("yyyy-MM-dd")
            if start > end:
                return start, start
            return start, end
        # month
        return month_date_range(self.breakdown_month.month_key())

    def refresh_breakdown(self) -> None:
        start, end = self._breakdown_range()
        self.breakdown_month.setVisible(self.breakdown_mode.currentData() == "month")

        if start is None or end is None:
            # all time: get min/max from all transactions
            all_tx = self.finance.transactions.list_filtered()
            if not all_tx:
                self._fill_breakdown_table(self.expense_breakdown_table, [], 0, "expense")
                self._fill_breakdown_table(self.income_breakdown_table, [], 0, "income")
                self.expense_breakdown_empty.setVisible(True)
                self.income_breakdown_empty.setVisible(True)
                return
            # totals_by_category needs a range; use wide range
            dates = [t.date for t in all_tx]
            start, end = min(dates), max(dates)

        expense_rows = self.finance.transactions.totals_by_category(
            start_date=start, end_date=end, transaction_type="expense"
        )
        income_rows = self.finance.transactions.totals_by_category(
            start_date=start, end_date=end, transaction_type="income"
        )
        expense_total = sum(r.total for r in expense_rows)
        income_total = sum(r.total for r in income_rows)
        self._fill_breakdown_table(self.expense_breakdown_table, expense_rows, expense_total, "expense")
        self._fill_breakdown_table(self.income_breakdown_table, income_rows, income_total, "income")
        self.expense_breakdown_empty.setVisible(not expense_rows)
        self.income_breakdown_empty.setVisible(not income_rows)

    def _fill_breakdown_table(self, table: QTableWidget, rows: list, total: int, kind: str) -> None:
        from PySide6.QtWidgets import QProgressBar
        colors = current_colors()
        color = colors["expense"] if kind == "expense" else colors["income"]
        table.setRowCount(len(rows))
        for i, row in enumerate(rows):
            pct = _pct(row.total, total)
            table.setItem(i, 0, self._item(row.category_name))
            table.setItem(i, 1, self._item(format_toman(row.total, with_unit=False), color))
            pct_text = to_persian_digits(f"{pct:.1f}").replace(".", "٫") + "٪"
            table.setItem(i, 2, self._item(pct_text))

            holder = QWidget()
            holder_layout = QHBoxLayout(holder)
            holder_layout.setContentsMargins(8, 4, 8, 4)
            bar = QProgressBar()
            bar.setRange(0, 100)
            bar.setValue(min(100, max(0, round(pct))))
            bar.setTextVisible(False)
            bar.setObjectName("progressExpense" if kind == "expense" else "progressIncome")
            bar.setMinimumWidth(60)
            holder_layout.addWidget(bar)
            table.setCellWidget(i, 3, holder)
        for col in (1, 2, 3):
            table.resizeColumnToContents(col)
        if table.columnWidth(3) < 120:
            table.setColumnWidth(3, 120)
