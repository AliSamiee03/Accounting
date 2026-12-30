"""Category management page."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.services import (
    ConflictError,
    FinanceService,
    NotFoundError,
    ServiceError,
)
from app.ui.dialogs import CategoryDialog, confirm, show_error
from app.ui.formatting import to_persian_digits
from app.ui.widgets import PageHeader


class CategoriesPage(QWidget):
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
            "دسته‌بندی‌ها",
            "دسته‌بندی‌های هزینه و درآمد خود را مدیریت کنید",
        )
        add_button = QPushButton("+ دسته‌بندی جدید")
        add_button.setObjectName("primaryButton")
        add_button.setCursor(Qt.CursorShape.PointingHandCursor)
        add_button.clicked.connect(self._add_category)
        header.add_action(add_button)
        root.addWidget(header)

        filter_row = QHBoxLayout()
        filter_row.setSpacing(10)
        self.type_combo = QComboBox()
        self.type_combo.addItem("همه دسته‌بندی‌ها", None)
        self.type_combo.addItem("فقط هزینه‌ها", "expense")
        self.type_combo.addItem("فقط درآمدها", "income")
        self.type_combo.setMaximumWidth(220)
        self.count_label = QLabel()
        self.count_label.setObjectName("mutedLabel")
        filter_row.addWidget(self.type_combo)
        filter_row.addWidget(self.count_label)
        filter_row.addStretch(1)
        root.addLayout(filter_row)

        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(
            ["نام دسته‌بندی", "نوع", "عملیات"]
        )
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(44)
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
        header_view.setSectionResizeMode(
            0, QHeaderView.ResizeMode.Stretch
        )
        header_view.setSectionResizeMode(
            1, QHeaderView.ResizeMode.ResizeToContents
        )
        header_view.setSectionResizeMode(
            2, QHeaderView.ResizeMode.ResizeToContents
        )
        root.addWidget(self.table, 1)

        self.type_combo.currentIndexChanged.connect(self._load)

    @staticmethod
    def _item(text: str) -> QTableWidgetItem:
        item = QTableWidgetItem(text)
        item.setFlags(
            Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable
        )
        item.setTextAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )
        return item

    def _load(self) -> None:
        categories = self.finance.categories.list_all(
            self.type_combo.currentData()
        )
        self.table.setRowCount(0)
        self.table.setRowCount(len(categories))
        self.count_label.setText(
            f"{to_persian_digits(len(categories))} دسته‌بندی"
        )

        for row, category in enumerate(categories):
            self.table.setItem(row, 0, self._item(category.name))

            badge = QLabel("درآمد" if category.type == "income" else "هزینه")
            badge.setObjectName(
                "badgeIncome" if category.type == "income" else "badgeExpense"
            )
            badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
            badge_holder = QWidget()
            badge_layout = QHBoxLayout(badge_holder)
            badge_layout.setContentsMargins(4, 3, 4, 3)
            badge_layout.addWidget(badge, 0, Qt.AlignmentFlag.AlignCenter)
            self.table.setCellWidget(row, 1, badge_holder)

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
                lambda _checked=False, value=category.id: (
                    self._edit_category(value)
                )
            )
            delete_button.clicked.connect(
                lambda _checked=False, value=category.id: (
                    self._delete_category(value)
                )
            )
            actions_layout.addWidget(edit_button)
            actions_layout.addWidget(delete_button)
            actions_layout.addStretch(1)
            self.table.setCellWidget(row, 2, actions)

    def refresh(self) -> None:
        self._load()

    def _add_category(self) -> None:
        dialog = CategoryDialog(self.finance, parent=self)
        if dialog.exec() == CategoryDialog.DialogCode.Accepted:
            self.refresh()
            self.dataChanged.emit()

    def _edit_category(self, category_id: int) -> None:
        try:
            category = self.finance.categories.get(category_id)
        except (NotFoundError, ServiceError):
            show_error(self, "دسته‌بندی موردنظر پیدا نشد. فهرست به‌روزرسانی می‌شود.")
            self.refresh()
            return
        dialog = CategoryDialog(
            self.finance,
            category=category,
            parent=self,
        )
        if dialog.exec() == CategoryDialog.DialogCode.Accepted:
            self.refresh()
            self.dataChanged.emit()

    def _delete_category(self, category_id: int) -> None:
        try:
            category = self.finance.categories.get(category_id)
        except (NotFoundError, ServiceError):
            show_error(self, "دسته‌بندی موردنظر پیدا نشد. فهرست به‌روزرسانی می‌شود.")
            self.refresh()
            return

        if not confirm(
            self,
            f"دسته‌بندی «{category.name}» حذف شود؟",
            title="حذف دسته‌بندی",
            confirm_text="بله، حذف شود",
        ):
            return

        try:
            self.finance.categories.delete(category_id)
        except ConflictError:
            show_error(
                self,
                "این دسته‌بندی دارای تراکنش یا بودجه است و نمی‌توان آن را حذف کرد.",
            )
            return
        except (NotFoundError, ServiceError):
            show_error(self, "حذف دسته‌بندی انجام نشد. لطفاً دوباره تلاش کنید.")
            self.refresh()
            return

        self.refresh()
        self.dataChanged.emit()
