"""Business logic for categories, transactions, budgets, and settings.

The service layer validates input, enforces relationships between records,
and translates SQLite constraint errors into domain errors. It never talks to
the user interface directly.
"""

from __future__ import annotations

import re
import sqlite3
from datetime import date as calendar_date
from typing import Optional

from app.database import VALID_TYPES, Database
from app.models import (
    Budget,
    BudgetStatus,
    Category,
    CategoryTotal,
    Totals,
    Transaction,
)

_DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_MONTH_PATTERN = re.compile(r"^(\d{4})-(\d{2})$")
_MAX_SQLITE_INTEGER = 2**63 - 1


class ServiceError(Exception):
    """Base class for errors raised by the service layer."""


class ValidationError(ServiceError, ValueError):
    """Input data does not satisfy the business rules."""


class NotFoundError(ServiceError, LookupError):
    """A requested record does not exist."""


class ConflictError(ServiceError):
    """The operation conflicts with existing data or a database constraint."""


def _require_text(value: object, field_name: str) -> str:
    if not isinstance(value, str):
        raise ValidationError(f"{field_name} must be text.")
    cleaned = value.strip()
    if not cleaned:
        raise ValidationError(f"{field_name} must not be empty.")
    return cleaned


def _optional_text(value: object, field_name: str) -> Optional[str]:
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValidationError(f"{field_name} must be text or empty.")
    cleaned = value.strip()
    return cleaned or None


def _require_positive_id(value: object, field_name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ValidationError(f"{field_name} must be a positive integer.")
    if value > _MAX_SQLITE_INTEGER:
        raise ValidationError(f"{field_name} is out of the supported range.")
    return value


def _require_amount(value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValidationError("amount must be an integer number of Toman.")
    if value <= 0:
        raise ValidationError("amount must be greater than zero.")
    if value > _MAX_SQLITE_INTEGER:
        raise ValidationError("amount is out of the supported range.")
    return value


def _require_type(value: object) -> str:
    if value not in VALID_TYPES:
        raise ValidationError("type must be either 'income' or 'expense'.")
    return str(value)


def _require_date(value: object) -> str:
    if not isinstance(value, str) or not _DATE_PATTERN.fullmatch(value):
        raise ValidationError("date must use the YYYY-MM-DD format.")
    try:
        calendar_date.fromisoformat(value)
    except ValueError as exc:
        raise ValidationError("date is not a valid calendar date.") from exc
    return value


def _require_month(value: object) -> str:
    match = _MONTH_PATTERN.fullmatch(value) if isinstance(value, str) else None
    if match is None:
        raise ValidationError("month must use the YYYY-MM format.")
    year, month = int(match.group(1)), int(match.group(2))
    if not 1 <= year <= 9999 or not 1 <= month <= 12:
        raise ValidationError("month is not a valid calendar month.")
    return str(value)


def _require_date_range(start_date: object, end_date: object) -> tuple[str, str]:
    start = _require_date(start_date)
    end = _require_date(end_date)
    if start > end:
        raise ValidationError("start_date must not be after end_date.")
    return start, end


class _BaseService:
    def __init__(self, database: Database) -> None:
        self.database = database


class CategoryService(_BaseService):
    """Read and write categories."""

    def create(self, name: str, category_type: str) -> Category:
        name = _require_text(name, "name")
        category_type = _require_type(category_type)
        try:
            with self.database.connect() as connection:
                cursor = connection.execute(
                    "INSERT INTO categories (name, type) VALUES (?, ?)",
                    (name, category_type),
                )
                row = connection.execute(
                    "SELECT * FROM categories WHERE id = ?",
                    (cursor.lastrowid,),
                ).fetchone()
        except sqlite3.IntegrityError as exc:
            raise ConflictError(
                f"A {category_type} category named {name!r} already exists."
            ) from exc

        if row is None:  # Defensive: should never happen after an insert.
            raise ServiceError("Category could not be read after insertion.")
        return Category.from_row(row)

    def update(self, category_id: int, *, name: str) -> Category:
        """Rename a category.

        Changing the type is intentionally unsupported: existing transactions
        rely on the category type staying consistent.
        """
        category_id = _require_positive_id(category_id, "category_id")
        name = _require_text(name, "name")
        with self.database.connect() as connection:
            existing = connection.execute(
                "SELECT * FROM categories WHERE id = ?", (category_id,)
            ).fetchone()
            if existing is None:
                raise NotFoundError(f"Category {category_id} does not exist.")
            try:
                connection.execute(
                    "UPDATE categories SET name = ? WHERE id = ?",
                    (name, category_id),
                )
            except sqlite3.IntegrityError as exc:
                raise ConflictError(
                    f"A {existing['type']} category named {name!r} already exists."
                ) from exc
            row = connection.execute(
                "SELECT * FROM categories WHERE id = ?", (category_id,)
            ).fetchone()

        if row is None:  # Defensive: should never happen after an update.
            raise ServiceError("Category could not be read after update.")
        return Category.from_row(row)

    def list_all(self, category_type: Optional[str] = None) -> list[Category]:
        with self.database.connect() as connection:
            if category_type is None:
                rows = connection.execute(
                    "SELECT * FROM categories ORDER BY id"
                ).fetchall()
            else:
                category_type = _require_type(category_type)
                rows = connection.execute(
                    "SELECT * FROM categories WHERE type = ? ORDER BY id",
                    (category_type,),
                ).fetchall()
        return [Category.from_row(row) for row in rows]

    def get(self, category_id: int) -> Category:
        category_id = _require_positive_id(category_id, "category_id")
        with self.database.connect() as connection:
            row = connection.execute(
                "SELECT * FROM categories WHERE id = ?", (category_id,)
            ).fetchone()
        if row is None:
            raise NotFoundError(f"Category {category_id} does not exist.")
        return Category.from_row(row)

    def delete(self, category_id: int) -> None:
        category_id = _require_positive_id(category_id, "category_id")
        with self.database.connect() as connection:
            row = connection.execute(
                "SELECT id FROM categories WHERE id = ?", (category_id,)
            ).fetchone()
            if row is None:
                raise NotFoundError(f"Category {category_id} does not exist.")
            try:
                connection.execute(
                    "DELETE FROM categories WHERE id = ?", (category_id,)
                )
            except sqlite3.IntegrityError as exc:
                raise ConflictError(
                    "Category cannot be deleted while transactions or budgets "
                    "reference it."
                ) from exc


class TransactionService(_BaseService):
    """Read and write income/expense transactions."""

    def create(
        self,
        *,
        title: str,
        amount: int,
        transaction_type: str,
        category_id: int,
        date: str,
        description: Optional[str] = None,
    ) -> Transaction:
        title = _require_text(title, "title")
        amount = _require_amount(amount)
        transaction_type = _require_type(transaction_type)
        category_id = _require_positive_id(category_id, "category_id")
        date = _require_date(date)
        description = _optional_text(description, "description")

        with self.database.connect() as connection:
            category = connection.execute(
                "SELECT id, type FROM categories WHERE id = ?", (category_id,)
            ).fetchone()
            if category is None:
                raise NotFoundError(f"Category {category_id} does not exist.")
            if category["type"] != transaction_type:
                raise ValidationError(
                    "Transaction type must match the selected category type."
                )

            try:
                cursor = connection.execute(
                    """
                    INSERT INTO transactions
                        (title, amount, type, category_id, description, date)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        title,
                        amount,
                        transaction_type,
                        category_id,
                        description,
                        date,
                    ),
                )
            except sqlite3.IntegrityError as exc:
                raise ConflictError(
                    "Transaction could not be saved because it violates a "
                    "database constraint."
                ) from exc

            row = connection.execute(
                "SELECT * FROM transactions WHERE id = ?", (cursor.lastrowid,)
            ).fetchone()

        if row is None:  # Defensive: should never happen after an insert.
            raise ServiceError("Transaction could not be read after insertion.")
        return Transaction.from_row(row)

    def update(
        self,
        transaction_id: int,
        *,
        title: str,
        amount: int,
        transaction_type: str,
        category_id: int,
        date: str,
        description: Optional[str] = None,
    ) -> Transaction:
        transaction_id = _require_positive_id(transaction_id, "transaction_id")
        title = _require_text(title, "title")
        amount = _require_amount(amount)
        transaction_type = _require_type(transaction_type)
        category_id = _require_positive_id(category_id, "category_id")
        date = _require_date(date)
        description = _optional_text(description, "description")

        with self.database.connect() as connection:
            existing = connection.execute(
                "SELECT id FROM transactions WHERE id = ?", (transaction_id,)
            ).fetchone()
            if existing is None:
                raise NotFoundError(
                    f"Transaction {transaction_id} does not exist."
                )

            category = connection.execute(
                "SELECT id, type FROM categories WHERE id = ?", (category_id,)
            ).fetchone()
            if category is None:
                raise NotFoundError(f"Category {category_id} does not exist.")
            if category["type"] != transaction_type:
                raise ValidationError(
                    "Transaction type must match the selected category type."
                )

            try:
                connection.execute(
                    """
                    UPDATE transactions
                       SET title = ?, amount = ?, type = ?, category_id = ?,
                           description = ?, date = ?
                     WHERE id = ?
                    """,
                    (
                        title,
                        amount,
                        transaction_type,
                        category_id,
                        description,
                        date,
                        transaction_id,
                    ),
                )
            except sqlite3.IntegrityError as exc:
                raise ConflictError(
                    "Transaction could not be updated because it violates a "
                    "database constraint."
                ) from exc

            row = connection.execute(
                "SELECT * FROM transactions WHERE id = ?", (transaction_id,)
            ).fetchone()

        if row is None:  # Defensive: should never happen after an update.
            raise ServiceError("Transaction could not be read after update.")
        return Transaction.from_row(row)

    def list_all(self) -> list[Transaction]:
        return self.list_filtered()

    def list_filtered(
        self,
        *,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        transaction_type: Optional[str] = None,
        category_id: Optional[int] = None,
        search: Optional[str] = None,
        limit: Optional[int] = None,
    ) -> list[Transaction]:
        """Return transactions matching the supplied optional filters."""
        clauses: list[str] = []
        parameters: list[object] = []

        if start_date is not None:
            start_date = _require_date(start_date)
            clauses.append("date >= ?")
            parameters.append(start_date)
        if end_date is not None:
            end_date = _require_date(end_date)
            clauses.append("date <= ?")
            parameters.append(end_date)
        if start_date is not None and end_date is not None:
            if start_date > end_date:
                raise ValidationError("start_date must not be after end_date.")
        if transaction_type is not None:
            clauses.append("type = ?")
            parameters.append(_require_type(transaction_type))
        if category_id is not None:
            clauses.append("category_id = ?")
            parameters.append(_require_positive_id(category_id, "category_id"))
        if search is not None:
            if not isinstance(search, str):
                raise ValidationError("search must be text.")
            term = search.strip()
            if term:
                escaped = (
                    term.replace("\\", "\\\\")
                    .replace("%", "\\%")
                    .replace("_", "\\_")
                )
                pattern = f"%{escaped}%"
                clauses.append(
                    "(title LIKE ? ESCAPE '\\' "
                    "OR COALESCE(description, '') LIKE ? ESCAPE '\\')"
                )
                parameters.extend((pattern, pattern))

        sql = "SELECT * FROM transactions"
        if clauses:
            sql += " WHERE " + " AND ".join(clauses)
        sql += " ORDER BY date DESC, id DESC"
        if limit is not None:
            sql += " LIMIT ?"
            parameters.append(_require_positive_id(limit, "limit"))

        with self.database.connect() as connection:
            rows = connection.execute(sql, parameters).fetchall()
        return [Transaction.from_row(row) for row in rows]

    def totals(
        self, *, start_date: str, end_date: str
    ) -> Totals:
        """Aggregate income and expense amounts for an inclusive date range."""
        start_date, end_date = _require_date_range(start_date, end_date)
        with self.database.connect() as connection:
            rows = connection.execute(
                """
                SELECT type, COALESCE(SUM(amount), 0) AS total
                  FROM transactions
                 WHERE date BETWEEN ? AND ?
                 GROUP BY type
                """,
                (start_date, end_date),
            ).fetchall()

        values = {row["type"]: int(row["total"]) for row in rows}
        return Totals(
            income=values.get("income", 0),
            expense=values.get("expense", 0),
        )

    def get(self, transaction_id: int) -> Transaction:
        transaction_id = _require_positive_id(transaction_id, "transaction_id")
        with self.database.connect() as connection:
            row = connection.execute(
                "SELECT * FROM transactions WHERE id = ?", (transaction_id,)
            ).fetchone()
        if row is None:
            raise NotFoundError(f"Transaction {transaction_id} does not exist.")
        return Transaction.from_row(row)

    def delete(self, transaction_id: int) -> None:
        transaction_id = _require_positive_id(transaction_id, "transaction_id")
        with self.database.connect() as connection:
            cursor = connection.execute(
                "DELETE FROM transactions WHERE id = ?", (transaction_id,)
            )
            if cursor.rowcount == 0:
                raise NotFoundError(
                    f"Transaction {transaction_id} does not exist."
                )

    def totals_by_category(
        self,
        *,
        start_date: str,
        end_date: str,
        transaction_type: Optional[str] = None,
    ) -> list:
        """Return total amounts grouped by category for a date range."""
        start_date, end_date = _require_date_range(start_date, end_date)
        clauses = ["t.date BETWEEN ? AND ?"]
        params: list[object] = [start_date, end_date]
        if transaction_type is not None:
            clauses.append("t.type = ?")
            params.append(_require_type(transaction_type))
        where = " WHERE " + " AND ".join(clauses)
        sql = (
            "SELECT c.id AS category_id, c.name AS category_name, c.type AS type, "
            "COALESCE(SUM(t.amount), 0) AS total "
            "FROM transactions t "
            "JOIN categories c ON c.id = t.category_id"
            + where
            + " GROUP BY c.id, c.name, c.type ORDER BY total DESC, c.name"
        )
        with self.database.connect() as connection:
            rows = connection.execute(sql, params).fetchall()
        return [
            CategoryTotal(
                category_id=row["category_id"],
                category_name=row["category_name"],
                type=row["type"],
                total=int(row["total"]),
            )
            for row in rows
        ]

    def monthly_totals(
        self, *, start_date: str, end_date: str
    ) -> dict[str, dict[str, int]]:
        """Return income/expense totals keyed by Gregorian YYYY-MM from DB.
        The UI maps these to Jalali months; this is a raw grouped aggregate."""
        start_date, end_date = _require_date_range(start_date, end_date)
        with self.database.connect() as connection:
            rows = connection.execute(
                """
                SELECT substr(date, 1, 7) AS ym, type, COALESCE(SUM(amount), 0) AS total
                  FROM transactions
                 WHERE date BETWEEN ? AND ?
                 GROUP BY substr(date, 1, 7), type
                 ORDER BY ym DESC
                """,
                (start_date, end_date),
            ).fetchall()
        result: dict[str, dict[str, int]] = {}
        for row in rows:
            ym = str(row["ym"])
            result.setdefault(ym, {"income": 0, "expense": 0})
            result[ym][str(row["type"])] = int(row["total"])
        return result


class BudgetService(_BaseService):
    """Read and write monthly budgets."""

    def create(self, *, category_id: int, amount: int, month: str) -> Budget:
        category_id = _require_positive_id(category_id, "category_id")
        amount = _require_amount(amount)
        month = _require_month(month)

        try:
            with self.database.connect() as connection:
                category = connection.execute(
                    "SELECT id FROM categories WHERE id = ?", (category_id,)
                ).fetchone()
                if category is None:
                    raise NotFoundError(f"Category {category_id} does not exist.")

                cursor = connection.execute(
                    "INSERT INTO budgets (category_id, amount, month) "
                    "VALUES (?, ?, ?)",
                    (category_id, amount, month),
                )
                row = connection.execute(
                    "SELECT * FROM budgets WHERE id = ?", (cursor.lastrowid,)
                ).fetchone()
        except sqlite3.IntegrityError as exc:
            raise ConflictError(
                f"A budget for category {category_id} in {month} already exists."
            ) from exc

        if row is None:  # Defensive: should never happen after an insert.
            raise ServiceError("Budget could not be read after insertion.")
        return Budget.from_row(row)

    def update(
        self,
        budget_id: int,
        *,
        category_id: int,
        amount: int,
        month: str,
    ) -> Budget:
        budget_id = _require_positive_id(budget_id, "budget_id")
        category_id = _require_positive_id(category_id, "category_id")
        amount = _require_amount(amount)
        month = _require_month(month)

        with self.database.connect() as connection:
            existing = connection.execute(
                "SELECT id FROM budgets WHERE id = ?", (budget_id,)
            ).fetchone()
            if existing is None:
                raise NotFoundError(f"Budget {budget_id} does not exist.")

            category = connection.execute(
                "SELECT id FROM categories WHERE id = ?", (category_id,)
            ).fetchone()
            if category is None:
                raise NotFoundError(f"Category {category_id} does not exist.")

            try:
                connection.execute(
                    """
                    UPDATE budgets
                       SET category_id = ?, amount = ?, month = ?
                     WHERE id = ?
                    """,
                    (category_id, amount, month, budget_id),
                )
            except sqlite3.IntegrityError as exc:
                raise ConflictError(
                    f"A budget for category {category_id} in {month} "
                    "already exists."
                ) from exc

            row = connection.execute(
                "SELECT * FROM budgets WHERE id = ?", (budget_id,)
            ).fetchone()

        if row is None:  # Defensive: should never happen after an update.
            raise ServiceError("Budget could not be read after update.")
        return Budget.from_row(row)

    def list_all(self, month: Optional[str] = None) -> list[Budget]:
        with self.database.connect() as connection:
            if month is None:
                rows = connection.execute(
                    "SELECT * FROM budgets ORDER BY month DESC, category_id"
                ).fetchall()
            else:
                month = _require_month(month)
                rows = connection.execute(
                    "SELECT * FROM budgets WHERE month = ? ORDER BY category_id",
                    (month,),
                ).fetchall()
        return [Budget.from_row(row) for row in rows]

    def list_with_spending(
        self, *, month: str, start_date: str, end_date: str
    ) -> list[BudgetStatus]:
        """Return budgets for a month together with expense totals."""
        month = _require_month(month)
        start_date, end_date = _require_date_range(start_date, end_date)
        with self.database.connect() as connection:
            rows = connection.execute(
                """
                SELECT b.id          AS budget_id,
                       b.category_id AS category_id,
                       c.name        AS category_name,
                       b.month       AS month,
                       b.amount      AS amount,
                       COALESCE(SUM(t.amount), 0) AS spent
                  FROM budgets b
                  JOIN categories c ON c.id = b.category_id
                  LEFT JOIN transactions t
                    ON t.category_id = b.category_id
                   AND t.type = 'expense'
                   AND t.date BETWEEN ? AND ?
                 WHERE b.month = ?
                 GROUP BY b.id
                 ORDER BY c.name
                """,
                (start_date, end_date, month),
            ).fetchall()
        return [
            BudgetStatus(
                budget_id=row["budget_id"],
                category_id=row["category_id"],
                category_name=row["category_name"],
                month=row["month"],
                amount=row["amount"],
                spent=int(row["spent"]),
            )
            for row in rows
        ]

    def get(self, budget_id: int) -> Budget:
        budget_id = _require_positive_id(budget_id, "budget_id")
        with self.database.connect() as connection:
            row = connection.execute(
                "SELECT * FROM budgets WHERE id = ?", (budget_id,)
            ).fetchone()
        if row is None:
            raise NotFoundError(f"Budget {budget_id} does not exist.")
        return Budget.from_row(row)

    def delete(self, budget_id: int) -> None:
        budget_id = _require_positive_id(budget_id, "budget_id")
        with self.database.connect() as connection:
            cursor = connection.execute(
                "DELETE FROM budgets WHERE id = ?", (budget_id,)
            )
            if cursor.rowcount == 0:
                raise NotFoundError(f"Budget {budget_id} does not exist.")


class SettingsService(_BaseService):
    """Read and update application settings."""

    def get(self, key: str, default: Optional[str] = None) -> Optional[str]:
        key = _require_text(key, "key")
        with self.database.connect() as connection:
            row = connection.execute(
                "SELECT value FROM settings WHERE key = ?", (key,)
            ).fetchone()
        return row["value"] if row is not None else default

    def get_all(self) -> dict[str, str]:
        with self.database.connect() as connection:
            rows = connection.execute(
                "SELECT key, value FROM settings ORDER BY key"
            ).fetchall()
        return {row["key"]: row["value"] for row in rows}

    def set(self, key: str, value: str) -> None:
        key = _require_text(key, "key")
        value = _require_text(value, "value")
        with self.database.connect() as connection:
            connection.execute(
                """
                INSERT INTO settings (key, value) VALUES (?, ?)
                ON CONFLICT (key) DO UPDATE SET value = excluded.value
                """,
                (key, value),
            )


class FinanceService:
    """Facade that groups the individual services around one database."""

    def __init__(self, database: Database) -> None:
        self.database = database
        self.categories = CategoryService(database)
        self.transactions = TransactionService(database)
        self.budgets = BudgetService(database)
        self.settings = SettingsService(database)
