"""Immutable data containers for rows read from the database."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True, slots=True)
class Category:
    id: int
    name: str
    type: str
    created_at: str

    @classmethod
    def from_row(cls, row: sqlite3.Row) -> "Category":
        return cls(
            id=row["id"],
            name=row["name"],
            type=row["type"],
            created_at=row["created_at"],
        )


@dataclass(frozen=True, slots=True)
class Transaction:
    id: int
    title: str
    amount: int
    type: str
    category_id: int
    description: Optional[str]
    date: str
    created_at: str

    @classmethod
    def from_row(cls, row: sqlite3.Row) -> "Transaction":
        return cls(
            id=row["id"],
            title=row["title"],
            amount=row["amount"],
            type=row["type"],
            category_id=row["category_id"],
            description=row["description"],
            date=row["date"],
            created_at=row["created_at"],
        )


@dataclass(frozen=True, slots=True)
class Budget:
    id: int
    category_id: int
    amount: int
    month: str
    created_at: str

    @classmethod
    def from_row(cls, row: sqlite3.Row) -> "Budget":
        return cls(
            id=row["id"],
            category_id=row["category_id"],
            amount=row["amount"],
            month=row["month"],
            created_at=row["created_at"],
        )


@dataclass(frozen=True, slots=True)
class Totals:
    """Aggregated income and expense for a date range."""

    income: int
    expense: int

    @property
    def balance(self) -> int:
        return self.income - self.expense


@dataclass(frozen=True, slots=True)
class BudgetStatus:
    """A monthly budget combined with the spending in that period."""

    budget_id: int
    category_id: int
    category_name: str
    month: str
    amount: int
    spent: int

    @property
    def remaining(self) -> int:
        return self.amount - self.spent

    @property
    def usage_percent(self) -> float:
        if self.amount <= 0:
            return 0.0
        return self.spent / self.amount * 100

    @property
    def is_over_budget(self) -> bool:
        return self.spent > self.amount

@dataclass(frozen=True, slots=True)
class CategoryTotal:
    """Aggregated amount for one category within a period."""

    category_id: int
    category_name: str
    type: str
    total: int


@dataclass(frozen=True, slots=True)
class MonthlyTotal:
    """Aggregated income/expense totals for a Jalali month."""

    month: str  # YYYY-MM Jalali month key
    income: int
    expense: int

    @property
    def balance(self) -> int:
        return self.income - self.expense


