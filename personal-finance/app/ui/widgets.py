"""Reusable widgets for the desktop interface."""

from __future__ import annotations

from PySide6.QtCore import QDate, QRegularExpression, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QPainter, QPen, QPixmap, QRegularExpressionValidator
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QProgressBar,
    QPushButton,
    QSizePolicy,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.models import BudgetStatus, Transaction
from app.ui.formatting import (
    PERSIAN_MONTH_NAMES,
    current_jalali_month_key,
    date_from_jalali,
    days_in_jalali_month,
    format_jalali_date_iso,
    format_jalali_weekday_date_iso,
    format_month_key,
    format_number,
    format_toman,
    jalali_parts,
    parse_amount,
    shift_month_key,
    to_english_digits,
    to_persian_digits,
)
from app.ui.theme import current_colors


class AmountLineEdit(QLineEdit):
    """Line edit that accepts Toman amounts with Latin or Persian digits."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setPlaceholderText("مثلاً ۲۵۰٬۰۰۰")
        self.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        self.setAlignment(Qt.AlignmentFlag.AlignLeft)
        validator = QRegularExpressionValidator(
            QRegularExpression(r"[0-9۰-۹٠-٩٬,\s]*"), self
        )
        self.setValidator(validator)
        self.textEdited.connect(self._format_live)
        self.editingFinished.connect(self._reformat)

    def set_amount(self, amount: int) -> None:
        self.setText(format_number(amount))

    def amount(self) -> int:
        return parse_amount(self.text())

    def _format_live(self, text: str) -> None:
        """Group digits with thousand separators while the user types."""
        digits = "".join(
            character
            for character in to_english_digits(text)
            if character.isdigit()
        )
        if not digits:
            return
        digits = digits.lstrip("0") or "0"
        formatted = format_number(int(digits))
        if formatted == text:
            return

        digits_before_cursor = sum(
            character.isdigit()
            for character in to_english_digits(text[: self.cursorPosition()])
        )
        self.setText(formatted)
        self._place_cursor_after(digits_before_cursor)

    def _place_cursor_after(self, digit_count: int) -> None:
        if digit_count <= 0:
            self.setCursorPosition(0)
            return
        seen = 0
        position = 0
        while position < len(self.text()) and seen < digit_count:
            if self.text()[position].isdigit():
                seen += 1
            position += 1
        self.setCursorPosition(position)

    def _reformat(self) -> None:
        try:
            value = self.amount()
        except ValueError:
            return
        if value >= 0:
            self.setText(format_number(value))


class JalaliDateEdit(QWidget):
    """Date input with day/month/year selectors using the Jalali calendar."""

    dateChanged = Signal(QDate)

    def __init__(
        self,
        parent: QWidget | None = None,
        *,
        compact: bool = False,
    ) -> None:
        super().__init__(parent)
        self._updating = False
        current = QDate.currentDate()
        current_year = jalali_parts(current)[0]
        self._min_year = current_year - 30
        self._max_year = current_year + 5

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4 if compact else 6)

        self.day_combo = QComboBox()
        self.month_combo = QComboBox()
        self.year_combo = QComboBox()
        self.day_combo.setMinimumWidth(48 if compact else 68)
        self.month_combo.setMinimumWidth(88 if compact else 105)
        self.year_combo.setMinimumWidth(64 if compact else 82)

        for index, name in enumerate(PERSIAN_MONTH_NAMES, start=1):
            self.month_combo.addItem(name, index)
        self._rebuild_years()

        layout.addWidget(self.day_combo)
        layout.addWidget(self.month_combo)
        layout.addWidget(self.year_combo)

        self.year_combo.currentIndexChanged.connect(self._period_changed)
        self.month_combo.currentIndexChanged.connect(self._period_changed)
        self.day_combo.currentIndexChanged.connect(self._day_changed)
        self.set_date(current)

    def _rebuild_years(self) -> None:
        selected = self.year_combo.currentData()
        self.year_combo.blockSignals(True)
        self.year_combo.clear()
        for year in range(self._min_year, self._max_year + 1):
            self.year_combo.addItem(to_persian_digits(year), year)
        if selected is not None:
            index = self.year_combo.findData(selected)
            if index >= 0:
                self.year_combo.setCurrentIndex(index)
        self.year_combo.blockSignals(False)

    def _ensure_year(self, year: int) -> None:
        if self._min_year <= year <= self._max_year:
            return
        self._min_year = min(self._min_year, year)
        self._max_year = max(self._max_year, year)
        self._rebuild_years()

    def _populate_days(self, preferred_day: int | None = None) -> None:
        year = self.year_combo.currentData()
        month = self.month_combo.currentData()
        if year is None or month is None:
            return
        if preferred_day is None:
            preferred_day = self.day_combo.currentData() or 1
        total = days_in_jalali_month(int(year), int(month))
        self.day_combo.blockSignals(True)
        self.day_combo.clear()
        for day in range(1, total + 1):
            self.day_combo.addItem(to_persian_digits(day), day)
        self.day_combo.setCurrentIndex(min(max(preferred_day, 1), total) - 1)
        self.day_combo.blockSignals(False)

    def _period_changed(self) -> None:
        if self._updating:
            return
        self._populate_days()
        self.dateChanged.emit(self.date())

    def _day_changed(self) -> None:
        if not self._updating:
            self.dateChanged.emit(self.date())

    def date(self) -> QDate:
        year = int(self.year_combo.currentData())
        month = int(self.month_combo.currentData())
        day = int(self.day_combo.currentData())
        return date_from_jalali(year, month, day)

    def set_date(self, value: QDate) -> None:
        if not value.isValid():
            return
        year, month, day = jalali_parts(value)
        self._updating = True
        self._ensure_year(year)
        year_index = self.year_combo.findData(year)
        if year_index >= 0:
            self.year_combo.setCurrentIndex(year_index)
        month_index = self.month_combo.findData(month)
        if month_index >= 0:
            self.month_combo.setCurrentIndex(month_index)
        self._populate_days(day)
        self._updating = False


class MonthSelector(QWidget):
    """Previous/next navigation for a Jalali month."""

    monthChanged = Signal(str)

    def __init__(
        self,
        month_key: str | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._month_key = month_key or current_jalali_month_key()

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        self.previous_button = QPushButton("ماه قبل")
        self.previous_button.setObjectName("ghostButton")
        self.next_button = QPushButton("ماه بعد")
        self.next_button.setObjectName("ghostButton")
        self.label = QLabel()
        self.label.setObjectName("monthLabel")
        self.label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.label.setMinimumWidth(120)

        layout.addWidget(self.previous_button)
        layout.addWidget(self.label)
        layout.addWidget(self.next_button)

        self.previous_button.clicked.connect(lambda: self._shift(-1))
        self.next_button.clicked.connect(lambda: self._shift(1))
        self._update_label()

    def month_key(self) -> str:
        return self._month_key

    def set_month_key(self, month_key: str, *, emit: bool = False) -> None:
        normalized = shift_month_key(month_key, 0)
        if normalized == self._month_key:
            return
        self._month_key = normalized
        self._update_label()
        if emit:
            self.monthChanged.emit(self._month_key)

    def _shift(self, delta: int) -> None:
        self._month_key = shift_month_key(self._month_key, delta)
        self._update_label()
        self.monthChanged.emit(self._month_key)

    def _update_label(self) -> None:
        self.label.setText(format_month_key(self._month_key))


class PageHeader(QWidget):
    def __init__(
        self,
        title: str,
        subtitle: str = "",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        text_layout = QVBoxLayout()
        text_layout.setSpacing(3)
        title_label = QLabel(title)
        title_label.setObjectName("pageTitle")
        text_layout.addWidget(title_label)
        if subtitle:
            subtitle_label = QLabel(subtitle)
            subtitle_label.setObjectName("pageSubtitle")
            text_layout.addWidget(subtitle_label)

        self.actions = QHBoxLayout()
        self.actions.setSpacing(8)
        layout.addLayout(text_layout)
        layout.addStretch(1)
        layout.addLayout(self.actions)

    def add_action(self, widget: QWidget) -> None:
        self.actions.addWidget(widget)


class StatCard(QFrame):
    def __init__(
        self,
        title: str,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("card")
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setMinimumHeight(122)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(6)

        self.title_label = QLabel(title)
        self.title_label.setObjectName("statTitle")
        self.value_label = QLabel("—")
        self.value_label.setObjectName("statValue")
        self.value_label.setWordWrap(True)
        self.hint_label = QLabel("")
        self.hint_label.setObjectName("statHint")
        self.hint_label.setWordWrap(True)

        layout.addWidget(self.title_label)
        layout.addWidget(self.value_label)
        layout.addWidget(self.hint_label)
        layout.addStretch(1)

    def set_value(
        self,
        value: str,
        *,
        hint: str | None = None,
        color: str | None = None,
    ) -> None:
        self.value_label.setText(value)
        self.value_label.setToolTip(value)
        if color is None:
            self.value_label.setStyleSheet("")
        else:
            self.value_label.setStyleSheet(f"color: {color};")
        if hint is not None:
            self.hint_label.setText(hint)


class BudgetProgressRow(QFrame):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("budgetRow")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(7)

        top = QHBoxLayout()
        top.setSpacing(8)
        self.name_label = QLabel()
        self.name_label.setStyleSheet("font-weight: 700;")
        self.percent_label = QLabel()
        self.percent_label.setObjectName("mutedLabel")
        top.addWidget(self.name_label)
        top.addStretch(1)
        top.addWidget(self.percent_label)

        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setTextVisible(False)

        bottom = QHBoxLayout()
        bottom.setSpacing(8)
        self.spent_label = QLabel()
        self.spent_label.setObjectName("mutedLabel")
        self.remaining_label = QLabel()
        bottom.addWidget(self.spent_label)
        bottom.addStretch(1)
        bottom.addWidget(self.remaining_label)

        layout.addLayout(top)
        layout.addWidget(self.progress)
        layout.addLayout(bottom)

    def set_status(self, status: BudgetStatus) -> None:
        colors = current_colors()
        self.name_label.setText(status.category_name)
        self.percent_label.setText(
            f"{to_persian_digits(round(status.usage_percent))}٪"
        )
        self.progress.setValue(
            min(100, max(0, round(status.usage_percent)))
        )

        if status.is_over_budget:
            progress_name = "progressDanger"
            percent_color = colors["danger"]
        elif status.usage_percent >= 80:
            progress_name = "progressWarning"
            percent_color = colors["warning"]
        else:
            progress_name = "progress"
            percent_color = colors["muted"]

        if self.progress.objectName() != progress_name:
            self.progress.setObjectName(progress_name)
            self.progress.style().unpolish(self.progress)
            self.progress.style().polish(self.progress)
        self.percent_label.setStyleSheet(f"color: {percent_color};")
        self.spent_label.setText(
            f"مصرف {format_toman(status.spent)} از {format_toman(status.amount)}"
        )

        if status.is_over_budget:
            self.remaining_label.setText(
                f"{format_toman(abs(status.remaining))} بیش از بودجه"
            )
            self.remaining_label.setStyleSheet(f"color: {colors['danger']};")
        else:
            self.remaining_label.setText(
                f"{format_toman(status.remaining)} باقی‌مانده"
            )
            self.remaining_label.setStyleSheet(f"color: {colors['muted']};")


class TransactionsTable(QTableWidget):
    editRequested = Signal(int)
    deleteRequested = Signal(int)

    COMPACT_HEADERS = ("تاریخ", "عنوان", "دسته‌بندی", "مبلغ")
    FULL_HEADERS = (
        "تاریخ",
        "عنوان",
        "دسته‌بندی",
        "نوع",
        "مبلغ",
        "عملیات",
    )

    def __init__(
        self,
        *,
        compact: bool = False,
        grouped: bool = False,
        parent: QWidget | None = None,
    ) -> None:
        self.compact = compact
        self.grouped = grouped and not compact
        headers = self.COMPACT_HEADERS if compact else self.FULL_HEADERS
        super().__init__(0, len(headers), parent)
        self._row_transaction_ids: list[int | None] = []

        self.setHorizontalHeaderLabels(headers)
        self.verticalHeader().setVisible(False)
        self.verticalHeader().setDefaultSectionSize(46)
        self.setShowGrid(False)
        self.setAlternatingRowColors(True)
        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.setWordWrap(False)
        self.setMinimumHeight(210 if not compact else 230)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.horizontalHeader().setHighlightSections(False)
        self.horizontalHeader().setDefaultAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )
        self.horizontalHeader().setStretchLastSection(False)
        if compact:
            self._configure_compact_columns()
        else:
            self._configure_full_columns()
        self.doubleClicked.connect(self._on_double_clicked)

    def _configure_compact_columns(self) -> None:
        header = self.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)

    def _configure_full_columns(self) -> None:
        header = self.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(5, QHeaderView.ResizeMode.ResizeToContents)

    @staticmethod
    def _item(
        text: str,
        alignment: Qt.AlignmentFlag = Qt.AlignmentFlag.AlignRight,
    ) -> QTableWidgetItem:
        item = QTableWidgetItem(text)
        item.setFlags(
            Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable
        )
        item.setTextAlignment(alignment | Qt.AlignmentFlag.AlignVCenter)
        return item

    def set_transactions(
        self,
        transactions: list[Transaction],
        category_names: dict[int, str],
        *,
        extra_days: list[str] | None = None,
    ) -> None:
        self.setRowCount(0)
        self._row_transaction_ids = []
        colors = current_colors()

        if self.grouped:
            days: dict[str, list[Transaction]] = {}
            for transaction in transactions:
                days.setdefault(transaction.date, []).append(transaction)

            if extra_days:
                for day in extra_days:
                    if day not in days:
                        days[day] = []
                days = dict(sorted(days.items(), reverse=True))

            self.setRowCount(len(transactions) + len(days))
            row = 0
            for day, day_transactions in days.items():
                self._set_day_header(row, day, day_transactions, colors)
                self._row_transaction_ids.append(None)
                row += 1
                for transaction in day_transactions:
                    self._fill_transaction_row(
                        row, transaction, category_names, colors
                    )
                    self._row_transaction_ids.append(transaction.id)
                    row += 1
            return

        self.setRowCount(len(transactions))
        for row, transaction in enumerate(transactions):
            self._fill_transaction_row(row, transaction, category_names, colors)
            self._row_transaction_ids.append(transaction.id)

    def _set_day_header(
        self,
        row: int,
        day: str,
        transactions: list[Transaction],
        colors: dict[str, str],
    ) -> None:
        expenses = sum(
            transaction.amount
            for transaction in transactions
            if transaction.type == "expense"
        )
        incomes = sum(
            transaction.amount
            for transaction in transactions
            if transaction.type == "income"
        )

        header = QFrame()
        header.setObjectName("dayHeader")
        layout = QHBoxLayout(header)
        layout.setContentsMargins(14, 8, 14, 8)
        layout.setSpacing(10)

        accent = QFrame()
        accent.setFixedWidth(4)
        accent.setStyleSheet(
            f"background-color: {colors['expense']}; border-radius: 2px;"
        )
        layout.addWidget(accent)

        icon_label = QLabel()
        icon_label.setObjectName("dayHeaderIcon")
        icon_label.setFixedSize(28, 28)
        icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon_label.setPixmap(self._expense_icon_pixmap(colors["expense"]))
        layout.addWidget(icon_label)

        date_label = QLabel(format_jalali_weekday_date_iso(day))
        date_label.setObjectName("dayHeaderDate")
        layout.addWidget(date_label)

        count_label = QLabel(f"{to_persian_digits(len(transactions))} مورد")
        count_label.setObjectName("dayHeaderCount")
        layout.addWidget(count_label)
        layout.addStretch(1)

        if expenses:
            expense_chip = QLabel(f"جمع خرج روز: {format_toman(expenses)}")
            expense_chip.setObjectName("dayExpenseChip")
            layout.addWidget(expense_chip)
        else:
            no_expense = QLabel("بدون خرج در این روز")
            no_expense.setObjectName("dayHeaderCount")
            layout.addWidget(no_expense)

        if incomes:
            income_chip = QLabel(f"جمع درآمد: {format_toman(incomes)}")
            income_chip.setObjectName("dayIncomeChip")
            layout.addWidget(income_chip)
        elif not transactions:
            no_activity = QLabel("بدون درآمد یا هزینه")
            no_activity.setObjectName("dayHeaderCount")
            layout.addWidget(no_activity)

        # Keep an inert item so row selection bookkeeping remains stable.
        # Its text also keeps accessibility/test consumers that read table
        # items working while the richer cell widget is what users see.
        parts: list[str] = []
        if expenses:
            parts.append(f"مجموع خرج: {format_toman(expenses)}")
        if incomes:
            parts.append(f"مجموع درآمد: {format_toman(incomes)}")
        if not parts:
            parts.append("بدون مبلغ")
        placeholder = QTableWidgetItem(
            f"{format_jalali_weekday_date_iso(day)}    "
            + "   •   ".join(parts)
        )
        placeholder.setFlags(Qt.ItemFlag.ItemIsEnabled)
        self.setItem(row, 0, placeholder)
        self.setSpan(row, 0, 1, self.columnCount())
        self.setCellWidget(row, 0, header)
        self.setRowHeight(row, 62)

    def _fill_transaction_row(
        self,
        row: int,
        transaction: Transaction,
        category_names: dict[int, str],
        colors: dict[str, str],
    ) -> None:
        if self.grouped:
            self.setRowHeight(row, 46)
        self.setItem(
            row,
            0,
            self._item(format_jalali_date_iso(transaction.date)),
        )

        title_item = self._item(transaction.title)
        title_tooltip = transaction.title
        if transaction.description:
            title_tooltip = f"{transaction.title}\n{transaction.description}"
        title_item.setToolTip(title_tooltip)
        self.setItem(row, 1, title_item)

        category = category_names.get(transaction.category_id, "بدون دسته")
        self.setItem(row, 2, self._item(category))

        if not self.compact:
            badge = QLabel("درآمد" if transaction.type == "income" else "هزینه")
            badge.setObjectName(
                "badgeIncome"
                if transaction.type == "income"
                else "badgeExpense"
            )
            badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
            badge_holder = QWidget()
            badge_layout = QHBoxLayout(badge_holder)
            badge_layout.setContentsMargins(4, 3, 4, 3)
            badge_layout.addWidget(badge, 0, Qt.AlignmentFlag.AlignCenter)
            self.setCellWidget(row, 3, badge_holder)

        amount_column = 3 if self.compact else 4
        income = transaction.type == "income"
        amount_text = (
            ("+ " if income else "− ")
            + format_toman(transaction.amount, with_unit=False)
        )
        amount_item = self._item(amount_text)
        amount_item.setForeground(
            QBrush(QColor(colors["income"] if income else colors["expense"]))
        )
        font = amount_item.font()
        font.setBold(True)
        amount_item.setFont(font)
        self.setItem(row, amount_column, amount_item)

        if not self.compact:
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
                lambda _checked=False, value=transaction.id: (
                    self.editRequested.emit(value)
                )
            )
            delete_button.clicked.connect(
                lambda _checked=False, value=transaction.id: (
                    self.deleteRequested.emit(value)
                )
            )
            actions_layout.addWidget(edit_button)
            actions_layout.addWidget(delete_button)
            actions_layout.addStretch(1)
            self.setCellWidget(row, 5, actions)

    @staticmethod
    def _expense_icon_pixmap(color: str) -> QPixmap:
        pixmap = QPixmap(28, 28)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        c = QColor(color)
        # soft circular badge
        painter.setPen(Qt.PenStyle.NoPen)
        bg = QColor(c)
        bg.setAlpha(35)
        painter.setBrush(bg)
        painter.drawEllipse(1, 1, 26, 26)
        # coin stack / expense mark
        pen = QPen(c, 1.8)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawEllipse(7, 6, 14, 6)
        painter.drawArc(7, 9, 14, 6, 0, -180 * 16)
        painter.drawArc(7, 12, 14, 6, 0, -180 * 16)
        painter.drawLine(7, 9, 7, 15)
        painter.drawLine(21, 9, 21, 15)
        # small downward arrow (expense)
        painter.drawLine(14, 17, 14, 23)
        painter.drawLine(11, 20, 14, 23)
        painter.drawLine(17, 20, 14, 23)
        painter.end()
        return pixmap

    def _on_double_clicked(self, index) -> None:
        if self.compact:
            return
        row = index.row()
        if 0 <= row < len(self._row_transaction_ids):
            transaction_id = self._row_transaction_ids[row]
            if transaction_id is not None:
                self.editRequested.emit(transaction_id)

    @property
    def transaction_count(self) -> int:
        """Number of transaction rows, excluding day header rows."""
        return sum(
            1
            for transaction_id in self._row_transaction_ids
            if transaction_id is not None
        )


class Card(QFrame):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("card")
        self.body = QVBoxLayout(self)
        self.body.setContentsMargins(20, 18, 20, 18)
        self.body.setSpacing(12)


def empty_label(text: str) -> QLabel:
    label = QLabel(text)
    label.setObjectName("emptyLabel")
    label.setAlignment(Qt.AlignmentFlag.AlignCenter)
    label.setWordWrap(True)
    return label
