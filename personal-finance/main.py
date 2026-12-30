#!/usr/bin/env python3
"""Desktop entry point for the Personal Finance Tracker."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from app.database import Database


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="مدیریت مالی شخصی — دفترچه درآمد و هزینه",
    )
    parser.add_argument(
        "--db",
        type=Path,
        default=None,
        help=(
            "مسیر سفارشی فایل پایگاه داده "
            "(پیش‌فرض: ~/.local/share/personal-finance/finance.db)"
        ),
    )
    parser.add_argument(
        "--init-only",
        action="store_true",
        help="فقط پایگاه داده را آماده کن و برنامه گرافیکی را باز نکن",
    )
    from app import application_version

    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {application_version()}",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    database = Database(args.db)
    database.initialize()

    if args.init_only:
        print(f"پایگاه داده آماده است: {database.path}")
        return 0

    from PySide6.QtCore import QLocale, Qt
    from PySide6.QtWidgets import QApplication

    from app.services import FinanceService
    from app.ui.main_window import MainWindow

    QLocale.setDefault(QLocale("fa_IR"))
    app = QApplication([sys.argv[0]])
    app.setApplicationName("personal-finance")
    app.setApplicationDisplayName("مدیریت مالی شخصی")
    app.setOrganizationName("personal-finance")
    app.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
    app.setStyle("Fusion")

    window = MainWindow(FinanceService(database))
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
