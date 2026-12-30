# Accounting — مدیریت مالی شخصی

An offline Persian personal income and expense manager built with Python, PySide6, and SQLite.

All application source code, tests, packaging scripts, and documentation live in the
[`personal-finance/`](personal-finance/) directory. See
[`personal-finance/README.md`](personal-finance/README.md) for full details.

## Quick start

```bash
cd personal-finance
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python main.py
```

## Features

- Full Persian (Farsi) RTL interface with Solar Hijri (Jalali) calendar dates.
- **Monthly financial analysis** — income, expense, and balance for each Persian month.
- **Custom date range filtering** — totals and filtered transactions for any Jalali date range.
- **Complete transaction history** — days without income or expenses can be displayed alongside active days.
- **Category percentage analysis** — percentage breakdowns of income and expense categories.
- Monthly budgets, category management, light/dark themes, and offline local SQLite storage.

## Tests

```bash
cd personal-finance
.venv/bin/python -m pytest -q
```
