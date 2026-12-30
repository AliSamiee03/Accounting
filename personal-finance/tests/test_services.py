"""Tests for the Phase 2 service extensions used by the desktop UI."""

from __future__ import annotations

from pathlib import Path

import pytest

from app.database import Database
from app.services import (
    ConflictError,
    FinanceService,
    NotFoundError,
    ValidationError,
)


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
    category_id: int,
    date: str,
    transaction_type: str = "expense",
    description: str | None = None,
):
    return finance.transactions.create(
        title=title,
        amount=amount,
        transaction_type=transaction_type,
        category_id=category_id,
        date=date,
        description=description,
    )


# ---------------------------------------------------------------------------
# Category updates
# ---------------------------------------------------------------------------


def test_category_can_be_renamed(finance: FinanceService) -> None:
    category = finance.categories.create("نام قدیمی", "expense")

    updated = finance.categories.update(category.id, name="نام جدید")

    assert updated.id == category.id
    assert updated.name == "نام جدید"
    assert updated.type == "expense"


def test_category_rename_rejects_duplicate(finance: FinanceService) -> None:
    first = finance.categories.create("تکراری", "expense")
    finance.categories.create("دیگری", "expense")

    with pytest.raises(ConflictError):
        finance.categories.update(first.id, name="دیگری")


def test_category_update_rejects_missing_category(finance: FinanceService) -> None:
    with pytest.raises(NotFoundError):
        finance.categories.update(999_999, name="نام")


# ---------------------------------------------------------------------------
# Transaction updates and filters
# ---------------------------------------------------------------------------


def test_transaction_can_be_updated(finance: FinanceService) -> None:
    expense_category = finance.categories.list_all("expense")[0]
    other_category = finance.categories.list_all("expense")[1]
    transaction = add_transaction(
        finance,
        title="قدیمی",
        amount=10_000,
        category_id=expense_category.id,
        date="2024-05-01",
    )

    updated = finance.transactions.update(
        transaction.id,
        title="جدید",
        amount=25_000,
        transaction_type="expense",
        category_id=other_category.id,
        date="2024-06-02",
        description="توضیح تازه",
    )

    assert updated.id == transaction.id
    assert updated.title == "جدید"
    assert updated.amount == 25_000
    assert updated.category_id == other_category.id
    assert updated.date == "2024-06-02"
    assert updated.description == "توضیح تازه"


def test_transaction_update_rejects_type_mismatch(finance: FinanceService) -> None:
    income_category = finance.categories.list_all("income")[0]
    transaction = add_transaction(
        finance,
        title="درآمد",
        amount=100_000,
        category_id=income_category.id,
        date="2024-05-01",
        transaction_type="income",
    )

    with pytest.raises(ValidationError):
        finance.transactions.update(
            transaction.id,
            title="درآمد",
            amount=100_000,
            transaction_type="expense",
            category_id=income_category.id,
            date="2024-05-01",
        )


def test_transaction_update_rejects_missing_transaction(
    finance: FinanceService,
) -> None:
    category = finance.categories.list_all("expense")[0]

    with pytest.raises(NotFoundError):
        finance.transactions.update(
            999_999,
            title="ناموجود",
            amount=1_000,
            transaction_type="expense",
            category_id=category.id,
            date="2024-05-01",
        )


def test_list_filtered_filters_dates_types_categories_and_search(
    finance: FinanceService,
) -> None:
    food = finance.categories.list_all("expense")[0]
    fun = finance.categories.list_all("expense")[1]
    salary = finance.categories.list_all("income")[0]

    add_transaction(
        finance,
        title="ناهار",
        amount=50_000,
        category_id=food.id,
        date="2024-05-10",
        description="رستوران",
    )
    add_transaction(
        finance,
        title="سینما",
        amount=80_000,
        category_id=fun.id,
        date="2024-05-20",
    )
    add_transaction(
        finance,
        title="حقوق اردیبهشت",
        amount=5_000_000,
        category_id=salary.id,
        date="2024-05-01",
        transaction_type="income",
    )
    add_transaction(
        finance,
        title="خرید تابستان",
        amount=120_000,
        category_id=food.id,
        date="2024-06-05",
    )

    assert len(finance.transactions.list_filtered()) == 4
    assert {
        transaction.title
        for transaction in finance.transactions.list_filtered(
            start_date="2024-05-01", end_date="2024-05-31"
        )
    } == {"ناهار", "سینما", "حقوق اردیبهشت"}
    assert [
        transaction.title
        for transaction in finance.transactions.list_filtered(
            transaction_type="income"
        )
    ] == ["حقوق اردیبهشت"]
    assert {
        transaction.title
        for transaction in finance.transactions.list_filtered(
            category_id=food.id
        )
    } == {"ناهار", "خرید تابستان"}
    assert [
        transaction.title
        for transaction in finance.transactions.list_filtered(search="سینما")
    ] == ["سینما"]
    assert [
        transaction.title
        for transaction in finance.transactions.list_filtered(search="رستوران")
    ] == ["ناهار"]
    assert len(finance.transactions.list_filtered(limit=2)) == 2


def test_list_filtered_treats_like_wildcards_literally(
    finance: FinanceService,
) -> None:
    food = finance.categories.list_all("expense")[0]
    add_transaction(
        finance,
        title="تخفیف 100%",
        amount=10_000,
        category_id=food.id,
        date="2024-05-10",
    )
    add_transaction(
        finance,
        title="بدون درصد",
        amount=20_000,
        category_id=food.id,
        date="2024-05-11",
    )

    results = finance.transactions.list_filtered(search="%")

    assert [transaction.title for transaction in results] == ["تخفیف 100%"]


def test_list_filtered_rejects_invalid_range(finance: FinanceService) -> None:
    with pytest.raises(ValidationError):
        finance.transactions.list_filtered(
            start_date="2024-06-01", end_date="2024-05-01"
        )


def test_totals_sum_income_and_expense(finance: FinanceService) -> None:
    food = finance.categories.list_all("expense")[0]
    salary = finance.categories.list_all("income")[0]

    add_transaction(
        finance,
        title="حقوق",
        amount=7_000_000,
        category_id=salary.id,
        date="2024-05-01",
        transaction_type="income",
    )
    add_transaction(
        finance,
        title="خرید",
        amount=1_500_000,
        category_id=food.id,
        date="2024-05-02",
    )
    add_transaction(
        finance,
        title="خرید دیگر",
        amount=500_000,
        category_id=food.id,
        date="2024-05-31",
    )
    add_transaction(
        finance,
        title="خارج از بازه",
        amount=900_000,
        category_id=food.id,
        date="2024-06-01",
    )

    totals = finance.transactions.totals(
        start_date="2024-05-01", end_date="2024-05-31"
    )

    assert totals.income == 7_000_000
    assert totals.expense == 2_000_000
    assert totals.balance == 5_000_000


def test_totals_returns_zero_for_empty_range(finance: FinanceService) -> None:
    totals = finance.transactions.totals(
        start_date="2020-01-01", end_date="2020-01-31"
    )

    assert totals.income == 0
    assert totals.expense == 0
    assert totals.balance == 0


def test_totals_rejects_invalid_range(finance: FinanceService) -> None:
    with pytest.raises(ValidationError):
        finance.transactions.totals(
            start_date="2024-06-01", end_date="2024-05-01"
        )


# ---------------------------------------------------------------------------
# Budget updates and spending status
# ---------------------------------------------------------------------------


def test_budget_can_be_updated(finance: FinanceService) -> None:
    category = finance.categories.list_all("expense")[0]
    other_category = finance.categories.list_all("expense")[1]
    budget = finance.budgets.create(
        category_id=category.id, amount=1_000_000, month="2024-05"
    )

    updated = finance.budgets.update(
        budget.id,
        category_id=other_category.id,
        amount=1_200_000,
        month="2024-06",
    )

    assert updated.id == budget.id
    assert updated.category_id == other_category.id
    assert updated.amount == 1_200_000
    assert updated.month == "2024-06"


def test_budget_update_rejects_conflict(finance: FinanceService) -> None:
    category = finance.categories.list_all("expense")[0]
    first = finance.budgets.create(
        category_id=category.id, amount=1_000_000, month="2024-05"
    )
    finance.budgets.create(
        category_id=category.id, amount=2_000_000, month="2024-06"
    )

    with pytest.raises(ConflictError):
        finance.budgets.update(
            first.id,
            category_id=category.id,
            amount=1_000_000,
            month="2024-06",
        )


def test_budget_update_rejects_missing_budget(finance: FinanceService) -> None:
    category = finance.categories.list_all("expense")[0]

    with pytest.raises(NotFoundError):
        finance.budgets.update(
            999_999,
            category_id=category.id,
            amount=1_000_000,
            month="2024-05",
        )


def test_list_with_spending_computes_expense_totals(
    finance: FinanceService,
) -> None:
    food = finance.categories.list_all("expense")[0]
    salary = finance.categories.list_all("income")[0]
    budget = finance.budgets.create(
        category_id=food.id, amount=1_000_000, month="2024-05"
    )

    add_transaction(
        finance,
        title="خرید یک",
        amount=300_000,
        category_id=food.id,
        date="2024-05-03",
    )
    add_transaction(
        finance,
        title="خرید دو",
        amount=250_000,
        category_id=food.id,
        date="2024-05-31",
    )
    add_transaction(
        finance,
        title="بیرون از ماه",
        amount=900_000,
        category_id=food.id,
        date="2024-06-01",
    )
    add_transaction(
        finance,
        title="درآمد هم‌دسته",
        amount=800_000,
        category_id=salary.id,
        date="2024-05-10",
        transaction_type="income",
    )

    statuses = finance.budgets.list_with_spending(
        month="2024-05",
        start_date="2024-05-01",
        end_date="2024-05-31",
    )

    assert len(statuses) == 1
    status = statuses[0]
    assert status.budget_id == budget.id
    assert status.category_id == food.id
    assert status.category_name == food.name
    assert status.amount == 1_000_000
    assert status.spent == 550_000
    assert status.remaining == 450_000
    assert status.usage_percent == pytest.approx(55.0)
    assert status.is_over_budget is False


def test_budget_status_reports_over_budget(finance: FinanceService) -> None:
    food = finance.categories.list_all("expense")[0]
    finance.budgets.create(
        category_id=food.id, amount=100_000, month="2024-05"
    )
    add_transaction(
        finance,
        title="پرهزینه",
        amount=150_000,
        category_id=food.id,
        date="2024-05-10",
    )

    status = finance.budgets.list_with_spending(
        month="2024-05",
        start_date="2024-05-01",
        end_date="2024-05-31",
    )[0]

    assert status.remaining == -50_000
    assert status.is_over_budget is True
    assert status.usage_percent == pytest.approx(150.0)


def test_list_with_spending_rejects_invalid_range(finance: FinanceService) -> None:
    with pytest.raises(ValidationError):
        finance.budgets.list_with_spending(
            month="2024-05",
            start_date="2024-06-01",
            end_date="2024-05-01",
        )


# ---------------------------------------------------------------------------
# Category totals for analysis
# ---------------------------------------------------------------------------


def test_totals_by_category_groups_and_filters(
    finance: FinanceService,
) -> None:
    food = finance.categories.list_all("expense")[0]
    transport = finance.categories.list_all("expense")[1]
    salary = finance.categories.list_all("income")[0]

    add_transaction(
        finance, title="a", amount=30_000, category_id=food.id, date="2024-03-21"
    )
    add_transaction(
        finance, title="b", amount=20_000, category_id=food.id, date="2024-03-25"
    )
    add_transaction(
        finance, title="c", amount=40_000, category_id=transport.id, date="2024-03-22"
    )
    add_transaction(
        finance,
        title="salary",
        amount=10_000_000,
        category_id=salary.id,
        date="2024-03-22",
        transaction_type="income",
    )
    # outside range
    add_transaction(
        finance, title="old", amount=999_000, category_id=food.id, date="2024-03-19"
    )

    expenses = finance.transactions.totals_by_category(
        start_date="2024-03-20", end_date="2024-03-31", transaction_type="expense"
    )
    assert [(r.category_name, r.total) for r in expenses] == [
        (food.name, 50_000),
        (transport.name, 40_000),
    ]
    assert sum(r.total for r in expenses) == 90_000

    incomes = finance.transactions.totals_by_category(
        start_date="2024-03-20", end_date="2024-03-31", transaction_type="income"
    )
    assert len(incomes) == 1
    assert incomes[0].total == 10_000_000

    with pytest.raises(ValidationError):
        finance.transactions.totals_by_category(
            start_date="2024-04-01", end_date="2024-03-01"
        )
