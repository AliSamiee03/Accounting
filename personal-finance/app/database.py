"""Database connection management, schema definition, and default data.

This module is intentionally independent from the user interface so that it
can be shared by the PySide6 front-end, the command line entry point, and the
test suite.
"""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

APP_DIRECTORY = "personal-finance"
DATABASE_FILENAME = "finance.db"

VALID_TYPES = ("income", "expense")

DEFAULT_CATEGORIES: dict[str, tuple[str, ...]] = {
    "expense": (
        "خوراک",
        "حمل و نقل",
        "خرید",
        "قبوض",
        "تفریح",
        "سلامت",
    ),
    "income": (
        "حقوق",
        "درآمد متفرقه",
    ),
}

DEFAULT_SETTINGS: dict[str, str] = {
    "currency": "TOMAN",
    "language": "fa",
    "theme": "light",
}

# Notes on the schema:
# * Amounts are INTEGER values (Toman) and the ``typeof`` checks reject floats
#   even though SQLite would otherwise accept them in an INTEGER column.
# * The date and month checks validate both the textual format and the actual
#   calendar value via SQLite's strftime().
# * ON DELETE RESTRICT (together with PRAGMA foreign_keys = ON) protects
#   categories that are still referenced by other records.
SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS categories (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    name       TEXT NOT NULL,
    type       TEXT NOT NULL CHECK (type IN ('income', 'expense')),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (name, type)
);

CREATE TABLE IF NOT EXISTS transactions (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    title       TEXT NOT NULL,
    amount      INTEGER NOT NULL
                CHECK (typeof(amount) = 'integer' AND amount > 0),
    type        TEXT NOT NULL CHECK (type IN ('income', 'expense')),
    category_id INTEGER NOT NULL
                REFERENCES categories (id) ON DELETE RESTRICT,
    description TEXT,
    date        TEXT NOT NULL
                CHECK (date IS strftime('%Y-%m-%d', date)),
    created_at  TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS budgets (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    category_id INTEGER NOT NULL
                REFERENCES categories (id) ON DELETE RESTRICT,
    amount      INTEGER NOT NULL
                CHECK (typeof(amount) = 'integer' AND amount > 0),
    month       TEXT NOT NULL
                CHECK (month GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]'
                       AND month IS strftime('%Y-%m', month || '-01')),
    created_at  TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (category_id, month)
);

CREATE TABLE IF NOT EXISTS settings (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_transactions_date
    ON transactions (date);
CREATE INDEX IF NOT EXISTS idx_transactions_category_id
    ON transactions (category_id);
CREATE INDEX IF NOT EXISTS idx_transactions_type
    ON transactions (type);
CREATE INDEX IF NOT EXISTS idx_categories_type
    ON categories (type);
CREATE INDEX IF NOT EXISTS idx_budgets_month
    ON budgets (month);
"""


def default_database_path() -> Path:
    """Return the default database location outside the project directory."""
    return Path.home() / ".local" / "share" / APP_DIRECTORY / DATABASE_FILENAME


class Database:
    """Manage connections to one SQLite database file.

    Every :meth:`connect` block opens a fresh connection with foreign keys
    enabled. The block commits on success, rolls back on any exception, and
    always closes the connection.
    """

    def __init__(self, path: str | Path | None = None) -> None:
        self.path = (
            Path(path).expanduser() if path is not None else default_database_path()
        )

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        """Yield a configured connection and manage its transaction."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(self.path, timeout=10.0)
        connection.row_factory = sqlite3.Row
        try:
            connection.execute("PRAGMA foreign_keys = ON")
            connection.execute("PRAGMA busy_timeout = 10000")
            yield connection
            connection.commit()
        except BaseException:
            connection.rollback()
            raise
        finally:
            connection.close()

    def initialize(self) -> None:
        """Create missing schema objects and seed defaults.

        The method is idempotent: existing tables, user data, and modified
        settings are never replaced.
        """
        with self.connect() as connection:
            connection.executescript(SCHEMA_SQL)
            self._seed_defaults(connection)

    @staticmethod
    def _seed_defaults(connection: sqlite3.Connection) -> None:
        """Insert default categories and settings without overwriting data.

        Default categories are only inserted when the categories table is
        empty. This keeps the first launch convenient without re-creating
        categories that the user deliberately deleted later.
        """
        has_categories = connection.execute(
            "SELECT 1 FROM categories LIMIT 1"
        ).fetchone()
        if has_categories is None:
            connection.executemany(
                "INSERT OR IGNORE INTO categories (name, type) VALUES (?, ?)",
                [
                    (name, category_type)
                    for category_type, names in DEFAULT_CATEGORIES.items()
                    for name in names
                ],
            )
        connection.executemany(
            "INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)",
            list(DEFAULT_SETTINGS.items()),
        )
