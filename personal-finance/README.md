# Personal Finance Tracker

An offline personal income and expense manager for Linux Mint. The application
has a Persian (Farsi), right-to-left desktop interface built with PySide6, and
stores everything in a local SQLite database. Phase 1 delivered the data layer;
Phase 2 adds the desktop UI on top of the same schema and services.

Amounts are stored as integer Toman values. Dates are stored as Gregorian ISO
strings (`YYYY-MM-DD`) and shown in the Jalali (Persian) calendar. No network
connection is used at runtime.

## Features

- **Dashboard** — monthly income, expense, and balance cards; budget progress;
  recent transactions; Jalali month navigation.
- **Transactions** — create, edit, and delete income/expense entries with
  Jalali date selection, live search, and type/category filters. Amounts are
  grouped with thousand separators while typing, and the list is grouped by
  day with the total expense and income of each day. Filter by Persian month
  presets or a custom Jalali date range and optionally display days with no
  income or expenses for a complete daily overview.
- **Reports (گزارش‌ها)** — detailed monthly income/expense analysis for each
  Persian (Solar Hijri) month, custom date range totals, and percentage
  breakdowns of income and expense categories for a selected month, custom
  range, or all time.
- **Categories** — manage expense and income categories. Category types cannot
  be changed after creation so existing transactions stay consistent. New
  categories can also be created directly from the transaction and budget
  dialogs.
- **Budgets** — set a monthly spending limit per expense category and see
  spending, remaining amount, and a colour-coded progress bar.
- **Settings** — switch between the light and dark themes, and view the
  database location.
- **Persian UI** — RTL layout, Persian digits and month names, Toman amounts,
  and Persian validation messages throughout.

## Install on Linux Mint

Build the Debian package (see [Build the Debian package](#build-the-debian-package)):

```bash
packaging/build_deb.sh
```

This produces `dist/personal-finance_2.3.0_amd64.deb`. Install it with:

```bash
sudo apt install ./dist/personal-finance_2.3.0_amd64.deb
```

Then open **مدیریت مالی شخصی** from the application menu, or run:

```bash
personal-finance
```

The package bundles Python, PySide6, and Qt, so it does not use the project
virtualenv. It is built for 64-bit x86 (`amd64`). `apt` installs the small
`libxcb-cursor0` runtime library automatically if it is missing.

To uninstall:

```bash
sudo apt remove personal-finance
```

Your data at `~/.local/share/personal-finance/finance.db` is preserved when the
application is removed.

To update an existing installation, close the application, then install the
newer package the same way. Your database and settings are kept.

## Requirements

- Linux Mint (or another Linux distribution)
- Python 3.10 or newer
- SQLite (bundled with Python's standard library)
- PySide6 6.6 or newer
- No internet connection is required at runtime

## Setup

```bash
cd personal-finance
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

On a minimal system, Qt may need its usual X11/Wayland runtime libraries. A
standard Linux Mint desktop already provides them.

## Run from source

```bash
python main.py
```

The database is created and seeded automatically on first launch, then the
desktop window opens. Use a different database file when needed:

```bash
python main.py --db /path/to/finance.db
```

To initialize the database without opening the window:

```bash
python main.py --init-only
```

This is safe to run repeatedly: tables are created only when missing, default
settings use `INSERT OR IGNORE`, and default categories are added only while
the categories table is empty, so existing data and user changes are
preserved.

## Build the Debian package

PyInstaller is a build-only dependency and is not needed at runtime:

```bash
python -m pip install pyinstaller
packaging/build_deb.sh
```

The script bundles the application, desktop entry, and icons into
`dist/personal-finance_<version>_<arch>.deb`. The version is read from
`VERSION`. Rebuild on each target architecture (`amd64`, `arm64`, …); the
packaged executable is architecture-specific.

## Database storage location

The application stores its database outside the project directory:

```
~/.local/share/personal-finance/finance.db
```

The parent directory is created automatically. The `database/` directory in
this repository is only a placeholder for project documentation and local
scratch files; it does not contain the live database.

## Run the tests

```bash
python -m pytest -q
```

The GUI tests run headless through Qt's `offscreen` platform and set
`QT_QPA_PLATFORM=offscreen` themselves, so they work on a machine without a
display. Tests always create temporary databases under pytest's `tmp_path`;
they never open or modify the real database at
`~/.local/share/personal-finance/finance.db`.

To watch the interface while developing on a headless machine, run it under
Xvfb or force the offscreen platform and render screenshots with `QWidget.grab`.

## Project structure

```
personal-finance/
├── main.py                      # application entry point (GUI + --init-only)
├── VERSION                      # package version
├── requirements.txt
├── README.md
├── app/
│   ├── __init__.py
│   ├── database.py              # connection manager, schema, default data
│   ├── models.py                # immutable row models
│   ├── services.py              # validation and business logic
│   └── ui/
│       ├── __init__.py
│       ├── formatting.py        # Jalali dates, Persian digits, Toman parsing
│       ├── theme.py             # light/dark QSS themes with green accents
│       ├── widgets.py           # shared inputs, cards, tables, progress rows
│       ├── dialogs.py           # transaction/category/budget dialogs
│       ├── main_window.py       # sidebar navigation and page wiring
│       └── pages/
│           ├── __init__.py
│           ├── dashboard.py
│           ├── transactions.py
│           ├── categories.py
│           ├── budgets.py
│           ├── reports.py
│           └── settings.py
├── packaging/
│   ├── build_deb.sh             # PyInstaller + dpkg-deb build script
│   ├── personal-finance.desktop
│   └── icons/                   # application icon sizes for the desktop
├── database/
│   └── .gitkeep
├── dist/                        # generated .deb packages (git-ignored)
└── tests/
    ├── __init__.py
    ├── test_database.py         # schema, constraints, seeding
    ├── test_services.py         # updates, filters, totals, budget status
    └── test_gui.py              # headless UI, dialogs, CLI, formatting
```

## Architecture

- **`app/database.py`** — `Database` owns the database file path and exposes a
  `connect()` context manager. Each block opens a connection with
  `PRAGMA foreign_keys = ON`, commits on success, rolls back on exceptions, and
  always closes the connection. `initialize()` creates the schema and seeds
  defaults idempotently.
- **`app/models.py`** — Frozen dataclasses (`Category`, `Transaction`,
  `Budget`, `Totals`, `BudgetStatus`) represent rows and computed aggregates.
- **`app/services.py`** — `FinanceService` groups `CategoryService`,
  `TransactionService`, `BudgetService`, and `SettingsService`. They validate
  inputs (positive integer Toman amounts, ISO dates, `YYYY-MM` months, allowed
  types), verify category existence/type consistency, and convert constraint
  failures into `ValidationError`, `NotFoundError`, or `ConflictError`. The UI
  translates these exceptions into Persian messages instead of showing the
  English service text.
- **`app/ui/`** — The PySide6 front-end. `main_window.py` owns the sidebar and
  the stacked pages. Each page refreshes from the services and emits a
  `dataChanged` signal so other pages stay in sync. Dialogs validate input,
  call the services, and display Persian errors.
- **`main.py`** — Creates the database, initializes it, configures the
  application locale/direction, and opens `MainWindow`. `--init-only` keeps the
  Phase 1 behaviour for scripted setup.

All SQL uses parameterized queries. Amount columns are `INTEGER` and include
`typeof(amount) = 'integer'` checks, so floats cannot be stored.

### Calendar handling

Qt's `QCalendar("persian")` converts between Gregorian `QDate` values and
Jalali year/month/day parts. The UI displays and accepts Jalali dates, but the
database and services keep Gregorian ISO dates. Budgets use a Jalali `YYYY-MM`
key in the UI; the dashboard and budget pages convert that key to inclusive
Gregorian start/end dates before querying spending.

## Known limitations

- No charts, imports, exports, or recurring transactions yet.
- No schema migration/versioning system yet. Future schema changes will need a
  migration strategy that preserves existing data.
- Dates use the Gregorian ISO format (`YYYY-MM-DD`) at the database level.
- Category search/name uniqueness is exact and case-sensitive, as defined by
  SQLite's `UNIQUE` constraint.
- SQLite does not support changing `ON DELETE RESTRICT`; deleting a category
  with transactions or budgets requires removing those records first.
- Default categories are seeded only when the categories table is empty, so
  renaming or deleting one of them is preserved across launches. If you delete
  every category, the defaults are created again on the next launch.
- The interface is designed for desktop use and has no touch/mobile layout.
- A single currency (Toman) and a Persian-only interface are assumed.
