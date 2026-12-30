"""Persian/Jalali formatting helpers and Toman amount parsing.

The database keeps transaction dates as Gregorian ISO strings and budget
months as ``YYYY-MM`` keys. The user interface converts dates to the Jalali
calendar for display and input, and stores Toman amounts as integers.
"""

from __future__ import annotations

import re

from PySide6.QtCore import QCalendar, QDate

PERSIAN_MONTH_NAMES = (
    "فروردین",
    "اردیبهشت",
    "خرداد",
    "تیر",
    "مرداد",
    "شهریور",
    "مهر",
    "آبان",
    "آذر",
    "دی",
    "بهمن",
    "اسفند",
)

PERSIAN_WEEKDAY_NAMES = {
    1: "دوشنبه",
    2: "سه‌شنبه",
    3: "چهارشنبه",
    4: "پنجشنبه",
    5: "جمعه",
    6: "شنبه",
    7: "یکشنبه",
}

_PERSIAN_CALENDAR = QCalendar("persian")
_MONTH_KEY_PATTERN = re.compile(r"^(\d{4})-(\d{2})$")

_TO_PERSIAN_DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")
_TO_ENGLISH_DIGITS = str.maketrans(
    "۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩",
    "01234567890123456789",
)


def to_persian_digits(value: object) -> str:
    return str(value).translate(_TO_PERSIAN_DIGITS)


def to_english_digits(value: str) -> str:
    return value.translate(_TO_ENGLISH_DIGITS)


def format_number(value: int) -> str:
    text = f"{value:,}".replace(",", "٬").replace("-", "−")
    return to_persian_digits(text)


def format_toman(amount: int, *, with_unit: bool = True) -> str:
    suffix = " تومان" if with_unit else ""
    return f"{format_number(amount)}{suffix}"


def parse_amount(text: str) -> int:
    """Parse a Toman amount typed with Latin or Persian digits.

    Group separators, spaces, and an optional ``تومان`` suffix are ignored.
    A ``ValueError`` is raised when no integer can be extracted.
    """
    normalized = to_english_digits(str(text))
    for token in ("تومان", "٬", ",", "‌", " "):
        normalized = normalized.replace(token, "")
    normalized = normalized.strip()
    if not normalized:
        raise ValueError("empty amount")
    return int(normalized)


def jalali_parts(value: QDate) -> tuple[int, int, int]:
    if not value.isValid():
        raise ValueError("invalid QDate")
    parts = _PERSIAN_CALENDAR.partsFromDate(value)
    return int(parts.year), int(parts.month), int(parts.day)


def date_from_jalali(year: int, month: int, day: int) -> QDate:
    value = _PERSIAN_CALENDAR.dateFromParts(year, month, day)
    if not value.isValid():
        raise ValueError("invalid Jalali date")
    if jalali_parts(value) != (year, month, day):
        raise ValueError("invalid Jalali date")
    return value


def days_in_jalali_month(year: int, month: int) -> int:
    start = date_from_jalali(year, month, 1)
    if month == 12:
        following = date_from_jalali(year + 1, 1, 1)
    else:
        following = date_from_jalali(year, month + 1, 1)
    return start.daysTo(following)


def format_jalali_date(value: QDate) -> str:
    year, month, day = jalali_parts(value)
    return (
        f"{to_persian_digits(day)} "
        f"{PERSIAN_MONTH_NAMES[month - 1]} "
        f"{to_persian_digits(year)}"
    )


def format_jalali_date_iso(iso_date: str) -> str:
    value = QDate.fromString(iso_date, "yyyy-MM-dd")
    if not value.isValid():
        return iso_date
    return format_jalali_date(value)


def format_jalali_weekday_date_iso(iso_date: str) -> str:
    """Return a Jalali date prefixed with its Persian weekday name."""
    value = QDate.fromString(iso_date, "yyyy-MM-dd")
    if not value.isValid():
        return iso_date
    weekday = PERSIAN_WEEKDAY_NAMES.get(value.dayOfWeek())
    if weekday is None:
        return format_jalali_date(value)
    return f"{weekday}، {format_jalali_date(value)}"


def month_key_from_date(value: QDate) -> str:
    year, month, _ = jalali_parts(value)
    return f"{year:04d}-{month:02d}"


def current_jalali_month_key() -> str:
    return month_key_from_date(QDate.currentDate())


def parse_month_key(month_key: str) -> tuple[int, int]:
    match = _MONTH_KEY_PATTERN.fullmatch(str(month_key))
    if match is None:
        raise ValueError(f"invalid month key: {month_key!r}")
    year, month = int(match.group(1)), int(match.group(2))
    if not 1 <= year <= 9999 or not 1 <= month <= 12:
        raise ValueError(f"invalid month key: {month_key!r}")
    return year, month


def format_month_key(month_key: str) -> str:
    year, month = parse_month_key(month_key)
    return f"{PERSIAN_MONTH_NAMES[month - 1]} {to_persian_digits(year)}"


def shift_month_key(month_key: str, delta: int) -> str:
    year, month = parse_month_key(month_key)
    absolute = year * 12 + (month - 1) + delta
    new_year, new_month_index = divmod(absolute, 12)
    return f"{new_year:04d}-{new_month_index + 1:02d}"


def month_date_range(month_key: str) -> tuple[str, str]:
    """Return the inclusive Gregorian ISO range covered by a Jalali month."""
    year, month = parse_month_key(month_key)
    start = date_from_jalali(year, month, 1)
    if month == 12:
        following = date_from_jalali(year + 1, 1, 1)
    else:
        following = date_from_jalali(year, month + 1, 1)
    end = following.addDays(-1)
    return (
        start.toString("yyyy-MM-dd"),
        end.toString("yyyy-MM-dd"),
    )


def today_iso() -> str:
    return QDate.currentDate().toString("yyyy-MM-dd")


def iso_to_jalali_date(iso_date: str) -> QDate:
    value = QDate.fromString(iso_date, "yyyy-MM-dd")
    if not value.isValid():
        raise ValueError(f"invalid ISO date: {iso_date!r}")
    return value
