"""Dialog windows for creating and editing records."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from app.models import Budget, Category, Transaction
from app.services import (
    ConflictError,
    FinanceService,
    NotFoundError,
    ServiceError,
    ValidationError,
)
from app.ui.formatting import (
    iso_to_jalali_date,
    today_iso,
)
from app.ui.widgets import AmountLineEdit, JalaliDateEdit, MonthSelector


def show_error(
    parent: QWidget | None,
    message: str,
    *,
    title: str = "خطا",
) -> None:
    box = QMessageBox(parent)
    box.setIcon(QMessageBox.Icon.Warning)
    box.setWindowTitle(title)
    box.setText(message)
    box.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
    box.addButton("باشه", QMessageBox.ButtonRole.AcceptRole)
    box.exec()


def confirm(
    parent: QWidget | None,
    message: str,
    *,
    title: str = "تأیید عملیات",
    confirm_text: str = "تأیید",
) -> bool:
    box = QMessageBox(parent)
    box.setIcon(QMessageBox.Icon.Question)
    box.setWindowTitle(title)
    box.setText(message)
    box.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
    accept = box.addButton(confirm_text, QMessageBox.ButtonRole.AcceptRole)
    box.addButton("انصراف", QMessageBox.ButtonRole.RejectRole)
    box.exec()
    return box.clickedButton() is accept


class BaseFormDialog(QDialog):
    def __init__(
        self,
        title: str,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setModal(True)
        self.setMinimumWidth(470)
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)

        self.root = QVBoxLayout(self)
        self.root.setContentsMargins(24, 22, 24, 20)
        self.root.setSpacing(18)

        heading = QLabel(title)
        heading.setObjectName("sectionTitle")
        self.root.addWidget(heading)

        self.form = QFormLayout()
        self.form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        self.form.setFormAlignment(Qt.AlignmentFlag.AlignTop)
        self.form.setHorizontalSpacing(18)
        self.form.setVerticalSpacing(12)
        self.form.setFieldGrowthPolicy(
            QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow
        )
        self.root.addLayout(self.form)

        buttons = QHBoxLayout()
        buttons.setSpacing(8)
        buttons.addStretch(1)
        cancel_button = QPushButton("انصراف")
        cancel_button.setObjectName("ghostButton")
        cancel_button.clicked.connect(self.reject)
        self.save_button = QPushButton("ذخیره")
        self.save_button.setObjectName("primaryButton")
        self.save_button.setDefault(True)
        self.save_button.clicked.connect(self._save)
        buttons.addWidget(cancel_button)
        buttons.addWidget(self.save_button)
        self.root.addLayout(buttons)

    def _save(self) -> None:  # pragma: no cover - overridden
        raise NotImplementedError


class TransactionDialog(BaseFormDialog):
    def __init__(
        self,
        finance: FinanceService,
        *,
        transaction: Transaction | None = None,
        parent: QWidget | None = None,
    ) -> None:
        title = "ویرایش تراکنش" if transaction is not None else "تراکنش جدید"
        super().__init__(title, parent)
        self.finance = finance
        self.transaction = transaction

        self.title_edit = QLineEdit()
        self.title_edit.setPlaceholderText("مثلاً خرید هفتگی")
        self.amount_edit = AmountLineEdit()
        self.type_combo = QComboBox()
        self.type_combo.addItem("هزینه", "expense")
        self.type_combo.addItem("درآمد", "income")
        self.category_combo = QComboBox()
        self.add_category_button = QPushButton("+ دسته جدید")
        self.add_category_button.setObjectName("ghostButton")
        self.add_category_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.add_category_button.setToolTip(
            "یک دسته‌بندی جدید بسازید و همان‌جا انتخاب کنید."
        )
        category_row = QHBoxLayout()
        category_row.setContentsMargins(0, 0, 0, 0)
        category_row.setSpacing(6)
        category_row.addWidget(self.category_combo, 1)
        category_row.addWidget(self.add_category_button)
        self.date_edit = JalaliDateEdit()
        self.description_edit = QPlainTextEdit()
        self.description_edit.setPlaceholderText("توضیح اختیاری")
        self.description_edit.setFixedHeight(76)

        self.form.addRow("عنوان", self.title_edit)
        self.form.addRow("مبلغ (تومان)", self.amount_edit)
        self.form.addRow("نوع", self.type_combo)
        self.form.addRow("دسته‌بندی", category_row)
        self.form.addRow("تاریخ", self.date_edit)
        self.form.addRow("توضیحات", self.description_edit)

        self.type_combo.currentIndexChanged.connect(
            lambda _index: self._reload_categories()
        )
        self.add_category_button.clicked.connect(self._quick_add_category)

        if transaction is None:
            self.date_edit.set_date(iso_to_jalali_date(today_iso()))
            self._reload_categories()
        else:
            self.title_edit.setText(transaction.title)
            self.amount_edit.set_amount(transaction.amount)
            type_index = self.type_combo.findData(transaction.type)
            if type_index >= 0:
                self.type_combo.setCurrentIndex(type_index)
            self._reload_categories(transaction.category_id)
            self.date_edit.set_date(iso_to_jalali_date(transaction.date))
            self.description_edit.setPlainText(transaction.description or "")

        self.title_edit.setFocus()

    def _reload_categories(self, preferred_id: int | None = None) -> None:
        if preferred_id is None:
            preferred_id = self.category_combo.currentData()
        transaction_type = self.type_combo.currentData()
        self.category_combo.clear()
        for category in self.finance.categories.list_all(transaction_type):
            self.category_combo.addItem(category.name, category.id)
        if preferred_id is not None:
            index = self.category_combo.findData(preferred_id)
            if index >= 0:
                self.category_combo.setCurrentIndex(index)

    def _quick_add_category(self) -> None:
        dialog = CategoryDialog(
            self.finance,
            default_type=self.type_combo.currentData(),
            parent=self,
        )
        if dialog.exec() != CategoryDialog.DialogCode.Accepted:
            return
        category = dialog.saved_category
        if category is None:
            self._reload_categories()
            return

        type_index = self.type_combo.findData(category.type)
        if type_index >= 0 and type_index != self.type_combo.currentIndex():
            self.type_combo.setCurrentIndex(type_index)
        self._reload_categories(category.id)

    def _save(self) -> None:
        title = self.title_edit.text().strip()
        if not title:
            show_error(self, "عنوان تراکنش را وارد کنید.")
            self.title_edit.setFocus()
            return

        try:
            amount = self.amount_edit.amount()
        except ValueError:
            show_error(self, "مبلغ را به تومان و به‌صورت عدد صحیح وارد کنید.")
            self.amount_edit.setFocus()
            return

        category_id = self.category_combo.currentData()
        if category_id is None:
            show_error(self, "دسته‌بندی موردنظر وجود ندارد. ابتدا یک دسته‌بندی بسازید.")
            return

        transaction_type = self.type_combo.currentData()
        date = self.date_edit.date().toString("yyyy-MM-dd")
        description = self.description_edit.toPlainText().strip() or None

        try:
            if self.transaction is None:
                self.finance.transactions.create(
                    title=title,
                    amount=amount,
                    transaction_type=transaction_type,
                    category_id=category_id,
                    date=date,
                    description=description,
                )
            else:
                self.finance.transactions.update(
                    self.transaction.id,
                    title=title,
                    amount=amount,
                    transaction_type=transaction_type,
                    category_id=category_id,
                    date=date,
                    description=description,
                )
        except ConflictError:
            show_error(self, "ذخیره تراکنش انجام نشد. داده‌های مشابه را بررسی کنید.")
            return
        except ValidationError:
            show_error(
                self,
                "اطلاعات تراکنش معتبر نیست. نوع تراکنش باید با دسته‌بندی هم‌خوان باشد.",
            )
            return
        except (NotFoundError, ServiceError):
            show_error(self, "ذخیره تراکنش انجام نشد. لطفاً دوباره تلاش کنید.")
            return

        self.accept()


class CategoryDialog(BaseFormDialog):
    def __init__(
        self,
        finance: FinanceService,
        *,
        category: Category | None = None,
        default_type: str | None = None,
        parent: QWidget | None = None,
    ) -> None:
        title = "ویرایش دسته‌بندی" if category is not None else "دسته‌بندی جدید"
        super().__init__(title, parent)
        self.finance = finance
        self.category = category
        self.saved_category: Category | None = None

        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText("نام دسته‌بندی")
        self.type_combo = QComboBox()
        self.type_combo.addItem("هزینه", "expense")
        self.type_combo.addItem("درآمد", "income")

        if category is not None:
            self.name_edit.setText(category.name)
            index = self.type_combo.findData(category.type)
            if index >= 0:
                self.type_combo.setCurrentIndex(index)
            self.type_combo.setEnabled(False)
            self.type_combo.setToolTip(
                "نوع دسته‌بندی پس از ساخت تغییر نمی‌کند."
            )
        elif default_type is not None:
            index = self.type_combo.findData(default_type)
            if index >= 0:
                self.type_combo.setCurrentIndex(index)

        self.form.addRow("نام", self.name_edit)
        self.form.addRow("نوع", self.type_combo)

        self.name_edit.setFocus()

    def _save(self) -> None:
        name = self.name_edit.text().strip()
        if not name:
            show_error(self, "نام دسته‌بندی را وارد کنید.")
            self.name_edit.setFocus()
            return
        category_type = self.type_combo.currentData()

        try:
            if self.category is None:
                self.saved_category = self.finance.categories.create(
                    name, category_type
                )
            else:
                self.saved_category = self.finance.categories.update(
                    self.category.id, name=name
                )
        except ConflictError:
            show_error(
                self,
                "دسته‌بندی دیگری با این نام و نوع از قبل وجود دارد.",
            )
            return
        except (NotFoundError, ServiceError):
            show_error(self, "ذخیره دسته‌بندی انجام نشد. لطفاً دوباره تلاش کنید.")
            return

        self.accept()


class BudgetDialog(BaseFormDialog):
    def __init__(
        self,
        finance: FinanceService,
        *,
        month_key: str | None = None,
        budget: Budget | None = None,
        parent: QWidget | None = None,
    ) -> None:
        title = "ویرایش بودجه" if budget is not None else "بودجه جدید"
        super().__init__(title, parent)
        self.finance = finance
        self.budget = budget

        self.category_combo = QComboBox()
        self.add_category_button = QPushButton("+ دسته جدید")
        self.add_category_button.setObjectName("ghostButton")
        self.add_category_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.add_category_button.setToolTip(
            "یک دسته‌بندی هزینه جدید بسازید و همان‌جا انتخاب کنید."
        )
        category_row = QHBoxLayout()
        category_row.setContentsMargins(0, 0, 0, 0)
        category_row.setSpacing(6)
        category_row.addWidget(self.category_combo, 1)
        category_row.addWidget(self.add_category_button)

        self.amount_edit = AmountLineEdit()
        self.month_selector = MonthSelector(
            month_key or (budget.month if budget is not None else None)
        )

        self.form.addRow("دسته‌بندی", category_row)
        self.form.addRow("مبلغ (تومان)", self.amount_edit)
        self.form.addRow("ماه", self.month_selector)

        if budget is not None:
            self._reload_categories(budget.category_id)
            self.amount_edit.set_amount(budget.amount)
            self.month_selector.set_month_key(budget.month)
        else:
            self._reload_categories()

        self.add_category_button.clicked.connect(self._quick_add_category)
        self.amount_edit.setFocus()

    def _reload_categories(self, preferred_id: int | None = None) -> None:
        if preferred_id is None:
            preferred_id = self.category_combo.currentData()
        categories = self.finance.categories.list_all()
        if self.budget is None:
            categories = [
                category for category in categories if category.type == "expense"
            ]
        self.category_combo.blockSignals(True)
        self.category_combo.clear()
        for category in categories:
            self.category_combo.addItem(category.name, category.id)
        if preferred_id is not None:
            index = self.category_combo.findData(preferred_id)
            if index >= 0:
                self.category_combo.setCurrentIndex(index)
        self.category_combo.blockSignals(False)

    def _quick_add_category(self) -> None:
        dialog = CategoryDialog(
            self.finance,
            default_type="expense",
            parent=self,
        )
        if dialog.exec() != CategoryDialog.DialogCode.Accepted:
            return
        category = dialog.saved_category
        if category is None:
            self._reload_categories()
            return
        self._reload_categories(category.id)

    def _save(self) -> None:
        category_id = self.category_combo.currentData()
        if category_id is None:
            show_error(self, "دسته‌بندی هزینه‌ای وجود ندارد. ابتدا یک دسته‌بندی بسازید.")
            return
        try:
            amount = self.amount_edit.amount()
        except ValueError:
            show_error(self, "مبلغ بودجه را به تومان و به‌صورت عدد صحیح وارد کنید.")
            self.amount_edit.setFocus()
            return
        month = self.month_selector.month_key()

        try:
            if self.budget is None:
                self.finance.budgets.create(
                    category_id=category_id,
                    amount=amount,
                    month=month,
                )
            else:
                self.finance.budgets.update(
                    self.budget.id,
                    category_id=category_id,
                    amount=amount,
                    month=month,
                )
        except ConflictError:
            show_error(
                self,
                "برای این دسته‌بندی در این ماه از قبل بودجه ثبت شده است.",
            )
            return
        except (ValidationError, NotFoundError, ServiceError):
            show_error(self, "ذخیره بودجه انجام نشد. لطفاً مقادیر را بررسی کنید.")
            return

        self.accept()
