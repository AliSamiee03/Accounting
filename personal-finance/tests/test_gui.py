"""Headless tests for the Phase 2 PySide6 interface."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

# Force the headless Qt platform before importing PySide6 so the GUI suite is
# deterministic on machines without a display server.
os.environ["QT_QPA_PLATFORM"] = "offscreen"

from PySide6.QtCore import QDate, QLocale, Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication, QDialog  # noqa: E402

from app.database import Database  # noqa: E402
from app.services import FinanceService  # noqa: E402
from app.ui.dialogs import (  # noqa: E402
    BudgetDialog,
    CategoryDialog,
    TransactionDialog,
)
from app.ui.formatting import (  # noqa: E402
    current_jalali_month_key,
    date_from_jalali,
    format_toman,
    jalali_parts,
    month_date_range,
    parse_amount,
    shift_month_key,
    to_persian_digits,
)
from app.ui.main_window import MainWindow  # noqa: E402
from app.ui.theme import apply_theme  # noqa: E402
from app.ui.widgets import AmountLineEdit, JalaliDateEdit  # noqa: E402


@pytest.fixture(scope="session")
def qapp() -> QApplication:
    app = QApplication.instance() or QApplication([])
    app.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
    app.setStyle("Fusion")
    QLocale.setDefault(QLocale("fa_IR"))
    yield app


@pytest.fixture(autouse=True)
def reset_theme(qapp: QApplication):
    apply_theme(qapp, "light")
    yield


@pytest.fixture()
def finance(tmp_path: Path) -> FinanceService:
    database = Database(tmp_path / "finance.db")
    database.initialize()
    return FinanceService(database)


def add_transaction(
    finance: FinanceService,
    *,
    title: str,
    amount: int,
    category_name: str,
    transaction_type: str = "expense",
    date: str | None = None,
    description: str | None = None,
):
    categories = {
        category.name: category for category in finance.categories.list_all()
    }
    if date is None:
        date = QDate.currentDate().toString("yyyy-MM-dd")
    return finance.transactions.create(
        title=title,
        amount=amount,
        transaction_type=transaction_type,
        category_id=categories[category_name].id,
        date=date,
        description=description,
    )


# ---------------------------------------------------------------------------
# Formatting and date conversion
# ---------------------------------------------------------------------------


def test_amount_formatting_and_parsing() -> None:
    assert to_persian_digits(123) == "۱۲۳"
    assert format_toman(1_250_000) == "۱٬۲۵۰٬۰۰۰ تومان"
    assert parse_amount("۱٬۲۵۰٬۰۰۰") == 1_250_000
    assert parse_amount("1,250,000 تومان") == 1_250_000
    assert parse_amount(" ۲۵۰۰۰۰ ") == 250_000
    with pytest.raises(ValueError):
        parse_amount("")


def test_jalali_conversion_round_trip() -> None:
    value = date_from_jalali(1403, 1, 1)
    assert value == QDate(2024, 3, 20)
    assert jalali_parts(value) == (1403, 1, 1)


def test_jalali_month_range_and_navigation() -> None:
    assert month_date_range("1403-01") == ("2024-03-20", "2024-04-19")
    assert month_date_range("1403-12") == ("2025-02-19", "2025-03-20")
    assert shift_month_key("1403-12", 1) == "1404-01"
    assert shift_month_key("1403-01", -1) == "1402-12"


def test_current_month_key_format() -> None:
    key = current_jalali_month_key()
    year, month = key.split("-")
    assert len(year) == 4
    assert 1 <= int(month) <= 12


# ---------------------------------------------------------------------------
# Input widgets
# ---------------------------------------------------------------------------


def test_amount_line_edit_accepts_persian_digits(qapp: QApplication) -> None:
    widget = AmountLineEdit()
    widget.setText("۲٬۵۰۰٬۰۰۰")
    assert widget.amount() == 2_500_000
    widget.set_amount(750_000)
    assert widget.amount() == 750_000


def test_amount_line_edit_groups_digits_while_typing(
    qapp: QApplication,
) -> None:
    widget = AmountLineEdit()
    widget.show()
    widget.setFocus()

    QTest.keyClicks(widget, "1234567")

    assert widget.text() == "۱٬۲۳۴٬۵۶۷"
    assert widget.amount() == 1_234_567
    widget.deleteLater()


def test_jalali_date_edit_round_trip(qapp: QApplication) -> None:
    widget = JalaliDateEdit()
    expected = QDate(2024, 3, 20)
    widget.set_date(expected)
    assert widget.date() == expected
    widget.deleteLater()


# ---------------------------------------------------------------------------
# Main window and pages
# ---------------------------------------------------------------------------


def test_main_window_has_all_pages(
    qapp: QApplication, finance: FinanceService
) -> None:
    window = MainWindow(finance)
    window.show()
    qapp.processEvents()

    assert window.windowTitle() == "مدیریت مالی شخصی"
    assert set(window.pages) == {
        "dashboard",
        "transactions",
        "categories",
        "budgets",
        "reports",
        "settings",
    }
    assert window.stack.count() == 6

    for key in window.pages:
        window.navigate(key)
        assert window.stack.currentWidget() is window.pages[key]
        assert window.nav_buttons[key].isChecked()

    window.close()
    window.deleteLater()


def test_dashboard_shows_monthly_totals(
    qapp: QApplication, finance: FinanceService
) -> None:
    add_transaction(
        finance,
        title="حقوق",
        amount=10_000_000,
        category_name="حقوق",
        transaction_type="income",
    )
    add_transaction(
        finance,
        title="ناهار",
        amount=1_500_000,
        category_name="خوراک",
    )

    window = MainWindow(finance)
    window.show()
    qapp.processEvents()
    dashboard = window.pages["dashboard"]

    assert dashboard.income_card.value_label.text() == format_toman(10_000_000)
    assert dashboard.expense_card.value_label.text() == format_toman(1_500_000)
    assert dashboard.balance_card.value_label.text() == format_toman(8_500_000)
    assert dashboard.recent_table.rowCount() == 2

    window.close()
    window.deleteLater()


def test_transactions_page_filters_rows(
    qapp: QApplication, finance: FinanceService
) -> None:
    add_transaction(
        finance,
        title="ناهار",
        amount=50_000,
        category_name="خوراک",
    )
    add_transaction(
        finance,
        title="حقوق",
        amount=8_000_000,
        category_name="حقوق",
        transaction_type="income",
    )

    window = MainWindow(finance)
    page = window.pages["transactions"]
    page.refresh()

    assert page.table.transaction_count == 2

    page.search_edit.setText("ناهار")
    assert page.table.transaction_count == 1

    page.search_edit.clear()
    page.type_combo.setCurrentIndex(2)
    assert page.table.transaction_count == 1

    page._reset_filters()
    assert page.table.transaction_count == 2

    window.close()
    window.deleteLater()


def test_transactions_are_grouped_by_day_with_daily_totals(
    qapp: QApplication, finance: FinanceService
) -> None:
    add_transaction(
        finance,
        title="صبحانه",
        amount=30_000,
        category_name="خوراک",
        date="2024-03-20",
    )
    add_transaction(
        finance,
        title="ناهار",
        amount=70_000,
        category_name="خوراک",
        date="2024-03-20",
    )
    add_transaction(
        finance,
        title="تاکسی",
        amount=20_000,
        category_name="حمل و نقل",
        date="2024-03-21",
    )

    window = MainWindow(finance)
    page = window.pages["transactions"]
    page.refresh()

    assert page.table.transaction_count == 3
    assert page.table.rowCount() == 5

    headers = [
        page.table.item(row, 0).text()
        for row in range(page.table.rowCount())
        if page.table.item(row, 0) is not None
        and "مجموع خرج" in page.table.item(row, 0).text()
    ]
    assert any("مجموع خرج: ۱۰۰٬۰۰۰ تومان" in header for header in headers)
    assert any("مجموع خرج: ۲۰٬۰۰۰ تومان" in header for header in headers)

    window.close()
    window.deleteLater()


def test_budgets_page_lists_current_month(
    qapp: QApplication, finance: FinanceService
) -> None:
    month_key = current_jalali_month_key()
    food = next(
        category
        for category in finance.categories.list_all("expense")
        if category.name == "خوراک"
    )
    finance.budgets.create(
        category_id=food.id,
        amount=2_000_000,
        month=month_key,
    )
    add_transaction(
        finance,
        title="خرید",
        amount=600_000,
        category_name="خوراک",
    )

    window = MainWindow(finance)
    budgets_page = window.pages["budgets"]
    budgets_page.refresh()

    assert budgets_page.table.rowCount() == 1
    assert budgets_page.spent_card.value_label.text() == format_toman(600_000)

    window.close()
    window.deleteLater()


def test_theme_is_saved_from_settings_page(
    qapp: QApplication, finance: FinanceService
) -> None:
    window = MainWindow(finance)
    settings_page = window.pages["settings"]

    settings_page.theme_combo.setCurrentIndex(1)

    assert finance.settings.get("theme") == "dark"
    assert qapp.styleSheet() != ""

    window.close()
    window.deleteLater()


# ---------------------------------------------------------------------------
# Dialogs
# ---------------------------------------------------------------------------


def test_transaction_dialog_creates_transaction(
    qapp: QApplication, finance: FinanceService
) -> None:
    dialog = TransactionDialog(finance)
    dialog.title_edit.setText("تست تراکنش")
    dialog.amount_edit.setText("۱۲۵٬۰۰۰")

    dialog._save()

    assert dialog.result() == QDialog.DialogCode.Accepted
    transactions = finance.transactions.list_all()
    assert len(transactions) == 1
    assert transactions[0].title == "تست تراکنش"
    assert transactions[0].amount == 125_000
    dialog.deleteLater()


def test_transaction_dialog_edits_existing_transaction(
    qapp: QApplication, finance: FinanceService
) -> None:
    transaction = add_transaction(
        finance,
        title="ناهار",
        amount=100_000,
        category_name="خوراک",
    )
    retrieved = finance.transactions.get(transaction.id)

    dialog = TransactionDialog(finance, transaction=retrieved)
    assert dialog.title_edit.text() == "ناهار"
    assert dialog.amount_edit.amount() == 100_000
    dialog.amount_edit.setText("۱۸۰٬۰۰۰")
    dialog.title_edit.setText("ناهار و قهوه")
    dialog._save()

    assert dialog.result() == QDialog.DialogCode.Accepted
    updated = finance.transactions.get(transaction.id)
    assert updated.title == "ناهار و قهوه"
    assert updated.amount == 180_000
    dialog.deleteLater()


def test_category_dialog_edits_existing_category(
    qapp: QApplication, finance: FinanceService
) -> None:
    category = finance.categories.create("پس‌انداز", "expense")

    dialog = CategoryDialog(finance, category=category)
    assert dialog.name_edit.text() == "پس‌انداز"
    assert not dialog.type_combo.isEnabled()
    dialog.name_edit.setText("پس‌انداز بلندمدت")
    dialog._save()

    assert dialog.result() == QDialog.DialogCode.Accepted
    renamed = finance.categories.get(category.id)
    assert renamed.name == "پس‌انداز بلندمدت"
    assert renamed.type == "expense"
    dialog.deleteLater()


def test_transaction_dialog_quick_adds_category(
    qapp: QApplication,
    finance: FinanceService,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    dialog = TransactionDialog(finance)
    created: dict[str, object] = {}

    def fake_exec(category_dialog: CategoryDialog) -> QDialog.DialogCode:
        category = category_dialog.finance.categories.create("کافه", "expense")
        category_dialog.saved_category = category
        created["category"] = category
        return QDialog.DialogCode.Accepted

    monkeypatch.setattr(CategoryDialog, "exec", fake_exec)
    dialog.add_category_button.click()

    category = created["category"]
    assert dialog.category_combo.findData(category.id) >= 0
    assert dialog.category_combo.currentData() == category.id
    dialog.deleteLater()


def test_category_dialog_creates_category(
    qapp: QApplication, finance: FinanceService
) -> None:
    dialog = CategoryDialog(finance)
    dialog.name_edit.setText("پس‌انداز")

    dialog._save()

    assert dialog.result() == QDialog.DialogCode.Accepted
    assert any(
        category.name == "پس‌انداز"
        for category in finance.categories.list_all("expense")
    )
    dialog.deleteLater()


def test_budget_dialog_creates_budget(
    qapp: QApplication, finance: FinanceService
) -> None:
    dialog = BudgetDialog(finance, month_key=current_jalali_month_key())
    dialog.amount_edit.setText("۴٬۰۰۰٬۰۰۰")

    dialog._save()

    assert dialog.result() == QDialog.DialogCode.Accepted
    budgets = finance.budgets.list_all(current_jalali_month_key())
    assert len(budgets) == 1
    assert budgets[0].amount == 4_000_000
    dialog.deleteLater()


def test_budget_dialog_edits_existing_budget(
    qapp: QApplication, finance: FinanceService
) -> None:
    food = next(
        category
        for category in finance.categories.list_all("expense")
        if category.name == "خوراک"
    )
    month_key = current_jalali_month_key()
    budget = finance.budgets.create(
        category_id=food.id,
        amount=2_000_000,
        month=month_key,
    )

    dialog = BudgetDialog(finance, budget=budget)
    assert dialog.amount_edit.amount() == 2_000_000
    assert dialog.month_selector.month_key() == month_key
    dialog.amount_edit.setText("۲٬۵۰۰٬۰۰۰")
    dialog._save()

    assert dialog.result() == QDialog.DialogCode.Accepted
    updated = finance.budgets.get(budget.id)
    assert updated.amount == 2_500_000
    dialog.deleteLater()


# ---------------------------------------------------------------------------
# CLI initialization
# ---------------------------------------------------------------------------


def test_init_only_cli_creates_database(tmp_path: Path) -> None:
    project_root = Path(__file__).resolve().parents[1]
    database_path = tmp_path / "cli.db"

    result = subprocess.run(
        [
            sys.executable,
            "main.py",
            "--init-only",
            "--db",
            str(database_path),
        ],
        cwd=project_root,
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr
    assert database_path.is_file()
    database = Database(database_path)
    finance = FinanceService(database)
    assert len(finance.categories.list_all()) == 8


# ---------------------------------------------------------------------------
# Phase 3: Monthly analysis, date range, empty days, category percentages
# ---------------------------------------------------------------------------


def test_reports_monthly_analysis_uses_jalali_months(
    qapp: QApplication, finance: FinanceService
) -> None:
    from app.ui.pages.reports import ReportsPage

    # 2024-03-20 is 1 Farvardin 1403; 2024-03-19 is 30 Esfand 1402
    add_transaction(
        finance,
        title="درآمد فروردین",
        amount=5_000_000,
        category_name="حقوق",
        transaction_type="income",
        date="2024-03-20",
    )
    add_transaction(
        finance,
        title="خرج فروردین",
        amount=1_000_000,
        category_name="خوراک",
        date="2024-04-10",
    )
    add_transaction(
        finance,
        title="درآمد اسفند",
        amount=3_000_000,
        category_name="حقوق",
        transaction_type="income",
        date="2024-03-19",
    )
    add_transaction(
        finance,
        title="خرج اسفند",
        amount=800_000,
        category_name="حمل و نقل",
        date="2024-03-19",
    )

    page = ReportsPage(finance)
    page.month_count_combo.setCurrentIndex(
        page.month_count_combo.findData(12)
    )
    page.refresh_monthly()

    # find rows for 1402-12 and 1403-01
    from app.ui.formatting import format_month_key
    labels = {
        page.monthly_table.item(r, 0).text(): r
        for r in range(page.monthly_table.rowCount())
    }
    r_farvardin = labels[format_month_key("1403-01")]
    r_esfand = labels[format_month_key("1402-12")]

    assert page.monthly_table.item(r_farvardin, 1).text() == format_toman(5_000_000, with_unit=False)
    assert page.monthly_table.item(r_farvardin, 2).text() == format_toman(1_000_000, with_unit=False)
    assert page.monthly_table.item(r_esfand, 1).text() == format_toman(3_000_000, with_unit=False)
    assert page.monthly_table.item(r_esfand, 2).text() == format_toman(800_000, with_unit=False)
    page.deleteLater()


def test_reports_custom_range_and_category_breakdown(
    qapp: QApplication, finance: FinanceService
) -> None:
    from app.ui.pages.reports import ReportsPage

    add_transaction(
        finance, title="in1", amount=2_000_000, category_name="حقوق",
        transaction_type="income", date="2024-05-01",
    )
    add_transaction(
        finance, title="in2", amount=1_000_000, category_name="درآمد متفرقه",
        transaction_type="income", date="2024-05-10",
    )
    add_transaction(
        finance, title="ex1", amount=600_000, category_name="خوراک",
        date="2024-05-03",
    )
    add_transaction(
        finance, title="ex2", amount=400_000, category_name="قبوض",
        date="2024-05-12",
    )
    add_transaction(
        finance, title="outside", amount=999_999, category_name="خوراک",
        date="2024-05-20",
    )

    page = ReportsPage(finance)
    page.range_start.set_date(QDate(2024, 5, 1))
    page.range_end.set_date(QDate(2024, 5, 15))
    page.refresh_range()

    assert page.range_income.value_label.text() == format_toman(3_000_000)
    assert page.range_expense.value_label.text() == format_toman(1_000_000)
    assert page.range_balance.value_label.text() == format_toman(2_000_000)
    assert page.range_count.value_label.text() == to_persian_digits(4)

    # category breakdown for range mode
    idx = page.breakdown_mode.findData("range")
    page.breakdown_mode.setCurrentIndex(idx)
    page.refresh_breakdown()

    exp_table = page.expense_breakdown_table
    inc_table = page.income_breakdown_table
    assert exp_table.rowCount() == 2
    assert inc_table.rowCount() == 2
    # خوراک 600k out of 1M -> 60.0%
    assert exp_table.item(0, 0).text() == "خوراک"
    assert exp_table.item(0, 2).text() == "۶۰٫۰٪"
    assert exp_table.item(1, 2).text() == "۴۰٫۰٪"
    # حقوق 2M out of 3M -> 66.7%
    assert inc_table.item(0, 0).text() == "حقوق"
    assert inc_table.item(0, 2).text() == "۶۶٫۷٪"

    page.deleteLater()


def test_transactions_page_displays_days_with_no_transactions(
    qapp: QApplication, finance: FinanceService
) -> None:
    # Jalali month 1403-02 (Ordibehesht) is 2024-04-20 .. 2024-05-20 (31 days)
    add_transaction(
        finance, title="day1", amount=50_000, category_name="خوراک",
        date="2024-04-20",
    )
    add_transaction(
        finance, title="day10", amount=70_000, category_name="خوراک",
        date="2024-04-29",
    )

    from app.ui.formatting import date_from_jalali, month_date_range
    start_iso, end_iso = month_date_range("1403-02")
    assert start_iso == "2024-04-20" and end_iso == "2024-05-20"

    window = MainWindow(finance)
    page = window.pages["transactions"]
    page.range_start.set_date(QDate.fromString(start_iso, "yyyy-MM-dd"))
    page.range_end.set_date(QDate.fromString(end_iso, "yyyy-MM-dd"))
    page.range_active_check.setChecked(True)
    qapp.processEvents()

    # 31 day headers + 2 transaction rows
    assert page.table.rowCount() == 33
    assert page.table.transaction_count == 2
    # summary only includes actual transactions, not extra days
    assert page.income_summary.value_label.text() == format_toman(0)
    assert page.expense_summary.value_label.text() == format_toman(120_000)

    # disabling empty days collapses to days with transactions
    page.empty_days_check.setChecked(False)
    assert page.table.rowCount() == 4

    page._reset_filters()
    assert page.range_active_check.isChecked() is False

    window.close()
    window.deleteLater()
