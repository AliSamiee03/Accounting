"""Personal Finance Tracker application package."""

from __future__ import annotations

import sys
from pathlib import Path


def application_version() -> str:
    """Read the application version from VERSION (source or PyInstaller)."""
    candidates: list[Path] = []
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        candidates.append(Path(meipass) / "VERSION")
    candidates.append(
        Path(__file__).resolve().parents[1] / "VERSION"
    )
    for path in candidates:
        if path.is_file():
            text = path.read_text(encoding="utf-8").strip()
            if text:
                return text
    return "unknown"
