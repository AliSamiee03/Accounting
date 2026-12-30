"""Tests for the database layer.

Every test uses a temporary database created under pytest's ``tmp_path`` so
the real user database is never opened or modified.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from app.database import Database, default_database_path
from app.services import (
    ConflictError,
    FinanceService,
    NotFoundError,
    ValidationError,
)

EXPECTED_TABLES = {"categories", "transactions", "budgets", "settings"}
EXPECTED_EXPENSE_CATEGORIES = [
    "خوراک",
    "حمل و نقل",
    "خرید",
    "قبوض",
    "تفریح",
    "سلامت",
]
EXPECTED_INCOME_CATEGORIES = ["حقوق", "درآمد متفرقه"]


@pytest.fixture()
def db_path(tmp_path: Path) -> Path:
    return tmp_path / "data" / "finance.db"


@pytest.fixture()
def database(db_path: Path) -> Database:
    db = Database(db_path)
    db.initialize()
    return db


@pytest.fixture()
def finance(database: Database) -> FinanceService:
    return FinanceService(database)


def make_transaction(finance: FinanceService, category_id: int, **overrides):
    values = {
        "title": "هزینه آزمایشی",
        "amount": 50_000,
        "transaction_type": "expense",
        "category_id": category_id,
        "date": "2024-05-01",
        "description": None,
    }
    values.update(overrides)
    return finance.transactions.create(**values)


# ---------------------------------------------------------------------------
# Initialization and schema
# ---------------------------------------------------------------------------


def test_default_database_path_is_outside_the_project() -> None:
    expected = Path.home() / ".local" / "share" / "personal-finance" / "finance.db"
    assert default_database_path() == expected


def test_initialize_creates_database_file_and_parent_directory(db_path: Path) -> None:
    assert not db_path.exists()
    assert not db_path.parent.exists()

    Database(db_path).initialize()

    assert db_path.is_file()
    assert db_path.parent.is_dir()


def test_initialize_creates_all_four_tables(database: Database) -> None:
    with database.connect() as connection:
        rows = connection.execute(
            "SELECT name FROM sqlite_master "
            "WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
        ).fetchall()
    assert {row["name"] for row in rows} == EXPECTED_TABLES


def test_initialize_creates_transaction_and_category_indexes(database: Database) -> None:
    with database.connect() as connection:
        rows = connection.execute(
            "SELECT name FROM sqlite_master "
            "WHERE type = 'index' AND name NOT LIKE 'sqlite_%'"
        ).fetchall()
    index_names = {row["name"] for row in rows}
    assert "idx_transactions_date" in index_names
    assert "idx_transactions_category_id" in index_names


def test_connection_enables_foreign_keys(database: Database) -> None:
    with database.connect() as connection:
        assert connection.execute("PRAGMA foreign_keys").fetchone()[0] == 1


def test_connection_is_closed_after_context_exits(database: Database) -> None:
    with database.connect() as connection:
        connection.execute("SELECT 1")

    with pytest.raises(sqlite3.ProgrammingError):
        connection.execute("SELECT 1")


def test_connection_rolls_back_on_exception(database: Database) -> None:
    with pytest.raises(RuntimeError):
        with database.connect() as connection:
            connection.execute(
                "INSERT INTO categories (name, type) VALUES (?, ?)",
                ("دسته بازگشتی", "expense"),
            )
            raise RuntimeError("boom")

    with database.connect() as connection:
        row = connection.execute(
            "SELECT id FROM categories WHERE name = ?", ("دسته بازگشتی",)
        ).fetchone()
    assert row is None


# ---------------------------------------------------------------------------
# Default data
# ---------------------------------------------------------------------------


def test_default_categories_are_seeded(finance: FinanceService) -> None:
    expense = finance.categories.list_all("expense")
    income = finance.categories.list_all("income")

    assert [category.name for category in expense] == EXPECTED_EXPENSE_CATEGORIES
    assert all(category.type == "expense" for category in expense)
    assert [category.name for category in income] == EXPECTED_INCOME_CATEGORIES
    assert all(category.type == "income" for category in income)


def test_default_settings_are_seeded(finance: FinanceService) -> None:
    assert finance.settings.get_all() == {
        "currency": "TOMAN",
        "language": "fa",
        "theme": "light",
    }


def test_repeated_initialization_does_not_duplicate_defaults(
    database: Database, finance: FinanceService
) -> None:
    database.initialize()
    database.initialize()

    assert len(finance.categories.list_all("expense")) == 6
    assert len(finance.categories.list_all("income")) == 2
    assert len(finance.categories.list_all()) == 8
    assert len(finance.settings.get_all()) == 3


def test_repeated_initialization_keeps_user_settings(
    database: Database, finance: FinanceService
) -> None:
    finance.settings.set("theme", "dark")

    database.initialize()

    assert finance.settings.get("theme") == "dark"


def test_deleted_default_category_is_not_reseeded(
    database: Database, finance: FinanceService
) -> None:
    category = finance.categories.list_all("expense")[0]
    finance.categories.delete(category.id)

    database.initialize()

    remaining = finance.categories.list_all("expense")
    assert len(remaining) == 5
    assert category.name not in {item.name for item in remaining}


# ---------------------------------------------------------------------------
# Foreign keys and deletion protection
# ---------------------------------------------------------------------------


def test_foreign_keys_reject_unknown_category(database: Database) -> None:
    with pytest.raises(sqlite3.IntegrityError):
        with database.connect() as connection:
            connection.execute(
                """
                INSERT INTO transactions
                    (title, amount, type, category_id, date)
                VALUES (?, ?, ?, ?, ?)
                """,
                ("بدون دسته", 10_000, "expense", 999_999, "2024-05-01"),
            )


def test_category_with_transactions_cannot_be_deleted(
    finance: FinanceService,
) -> None:
    category = finance.categories.create("دسته محافظت‌شده", "expense")
    transaction = make_transaction(finance, category.id)

    with pytest.raises(ConflictError):
        finance.categories.delete(category.id)

    assert finance.categories.get(category.id).id == category.id
    assert finance.transactions.get(transaction.id).id == transaction.id

    finance.transactions.delete(transaction.id)
    finance.categories.delete(category.id)
    with pytest.raises(NotFoundError):
        finance.categories.get(category.id)


def test_category_with_budget_cannot_be_deleted(finance: FinanceService) -> None:
    category = finance.categories.create("بودجه‌دار", "expense")
    finance.budgets.create(category_id=category.id, amount=1_000_000, month="2024-05")

    with pytest.raises(ConflictError):
        finance.categories.delete(category.id)


# ---------------------------------------------------------------------------
# Transaction validation
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("amount", [0, -1, 1.5, "1000", True, None, 2**63])
def test_invalid_transaction_amounts_are_rejected(
    finance: FinanceService, amount: object
) -> None:
    category = finance.categories.list_all("expense")[0]

    with pytest.raises(ValidationError):
        make_transaction(finance, category.id, amount=amount)


def test_database_rejects_float_amounts(database: Database) -> None:
    with database.connect() as connection:
        category_id = connection.execute(
            "SELECT id FROM categories WHERE name = ?", ("خوراک",)
        ).fetchone()["id"]

    with pytest.raises(sqlite3.IntegrityError):
        with database.connect() as connection:
            connection.execute(
                """
                INSERT INTO transactions
                    (title, amount, type, category_id, date)
                VALUES (?, ?, ?, ?, ?)
                """,
                ("مبلغ اعشاری", 12_500.5, "expense", category_id, "2024-05-01"),
            )


@pytest.mark.parametrize("bad_type", ["transfer", "", "Income", None, 7])
def test_invalid_transaction_types_are_rejected(
    finance: FinanceService, bad_type: object
) -> None:
    category = finance.categories.list_all("expense")[0]

    with pytest.raises(ValidationError):
        make_transaction(finance, category.id, transaction_type=bad_type)


def test_database_rejects_invalid_transaction_type(database: Database) -> None:
    with database.connect() as connection:
        category_id = connection.execute(
            "SELECT id FROM categories WHERE name = ?", ("خوراک",)
        ).fetchone()["id"]

    with pytest.raises(sqlite3.IntegrityError):
        with database.connect() as connection:
            connection.execute(
                """
                INSERT INTO transactions
                    (title, amount, type, category_id, date)
                VALUES (?, ?, ?, ?, ?)
                """,
                ("نوع نامعتبر", 10_000, "transfer", category_id, "2024-05-01"),
            )


def test_transaction_type_must_match_category_type(finance: FinanceService) -> None:
    income_category = finance.categories.list_all("income")[0]

    with pytest.raises(ValidationError):
        make_transaction(finance, income_category.id, transaction_type="expense")


@pytest.mark.parametrize(
    "bad_date",
    ["2024-02-30", "2024-13-01", "2024/05/01", "01-05-2024", "2024-5-1", ""],
)
def test_invalid_transaction_dates_are_rejected(
    finance: FinanceService, bad_date: str
) -> None:
    category = finance.categories.list_all("expense")[0]

    with pytest.raises(ValidationError):
        make_transaction(finance, category.id, date=bad_date)


def test_database_rejects_invalid_calendar_date(database: Database) -> None:
    with database.connect() as connection:
        category_id = connection.execute(
            "SELECT id FROM categories WHERE name = ?", ("خوراک",)
        ).fetchone()["id"]

    with pytest.raises(sqlite3.IntegrityError):
        with database.connect() as connection:
            connection.execute(
                """
                INSERT INTO transactions
                    (title, amount, type, category_id, date)
                VALUES (?, ?, ?, ?, ?)
                """,
                ("تاریخ نامعتبر", 10_000, "expense", category_id, "2024-02-30"),
            )


def test_transaction_requires_existing_category(finance: FinanceService) -> None:
    with pytest.raises(NotFoundError):
        make_transaction(finance, 999_999)


def test_valid_transaction_round_trips(finance: FinanceService) -> None:
    category = finance.categories.list_all("expense")[0]

    transaction = make_transaction(
        finance,
        category.id,
        title="  نان  ",
        amount=15_000,
        description="  خرید روزانه  ",
    )

    stored = finance.transactions.get(transaction.id)
    assert stored.title == "نان"
    assert stored.amount == 15_000
    assert stored.type == "expense"
    assert stored.category_id == category.id
    assert stored.description == "خرید روزانه"
    assert stored.date == "2024-05-01"


# ---------------------------------------------------------------------------
# Budgets
# ---------------------------------------------------------------------------


def test_budget_is_unique_per_category_and_month(finance: FinanceService) -> None:
    category = finance.categories.create("بودجه آزمایشی", "expense")
    other_category = finance.categories.create("بودجه دیگر", "expense")

    first = finance.budgets.create(
        category_id=category.id, amount=500_000, month="2024-05"
    )
    assert first.month == "2024-05"

    with pytest.raises(ConflictError):
        finance.budgets.create(
            category_id=category.id, amount=700_000, month="2024-05"
        )

    next_month = finance.budgets.create(
        category_id=category.id, amount=700_000, month="2024-06"
    )
    other = finance.budgets.create(
        category_id=other_category.id, amount=300_000, month="2024-05"
    )

    assert next_month.id != first.id
    assert other.id != first.id
    assert len(finance.budgets.list_all()) == 3
    assert len(finance.budgets.list_all("2024-05")) == 2


@pytest.mark.parametrize("bad_month", ["2024-13", "2024-1", "2024/05", "", None])
def test_invalid_budget_months_are_rejected(
    finance: FinanceService, bad_month: object
) -> None:
    category = finance.categories.list_all("expense")[0]

    with pytest.raises(ValidationError):
        finance.budgets.create(
            category_id=category.id, amount=100_000, month=bad_month
        )


@pytest.mark.parametrize("amount", [0, -100, 10.5, "5000", True])
def test_invalid_budget_amounts_are_rejected(
    finance: FinanceService, amount: object
) -> None:
    category = finance.categories.list_all("expense")[0]

    with pytest.raises(ValidationError):
        finance.budgets.create(
            category_id=category.id, amount=amount, month="2024-05"
        )


def test_budget_requires_existing_category(finance: FinanceService) -> None:
    with pytest.raises(NotFoundError):
        finance.budgets.create(category_id=999_999, amount=100_000, month="2024-05")


# ---------------------------------------------------------------------------
# Categories, settings, and constraints
# ---------------------------------------------------------------------------


def test_duplicate_category_name_and_type_is_rejected(
    finance: FinanceService,
) -> None:
    finance.categories.create("دسته تکراری", "expense")

    with pytest.raises(ConflictError):
        finance.categories.create("دسته تکراری", "expense")

    # The same name is allowed for the other type.
    income = finance.categories.create("دسته تکراری", "income")
    assert income.type == "income"


def test_settings_can_be_read_and_updated(finance: FinanceService) -> None:
    assert finance.settings.get("currency") == "TOMAN"
    assert finance.settings.get("missing", "fallback") == "fallback"

    finance.settings.set("currency", "USD")

    assert finance.settings.get("currency") == "USD"
