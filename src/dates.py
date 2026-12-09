import calendar
import re
from datetime import date

from src.global_variables import BASE_URL

SPANISH_MONTHS = {
    "enero": 1,
    "febrero": 2,
    "marzo": 3,
    "abril": 4,
    "mayo": 5,
    "junio": 6,
    "julio": 7,
    "agosto": 8,
    "septiembre": 9,
    "octubre": 10,
    "noviembre": 11,
    "diciembre": 12,
}

DATE_RE = re.compile(
    r"(Lunes|Martes|Miércoles|Jueves|Viernes|Sábado|Domingo),\s+\d+\s+(?:de\s+)?\w+\s+(?:de\s+)?\d{4}",
    re.I
)

# Releases with only a month known ("sin día"), e.g. 'Diciembre de 2026'
MONTH_DATE_RE = re.compile(r"[^\W\d_]+\s+de\s+\d{4}", re.I)


def is_calendar_date(text: str) -> bool:
    """
    Check whether a string is a calendar date header: either a full day
    ('Martes, 1 de diciembre de 2026') or a month only ('Diciembre de 2026').
    """
    text = text.strip()
    if DATE_RE.fullmatch(text):
        return True
    return bool(MONTH_DATE_RE.fullmatch(text)) and text.split()[0].lower() in SPANISH_MONTHS

def month_year_iter(start: date, months_ahead: int = 12):
    """
    Generate (month, year) tuples starting from 'start' date for 'months_ahead
    months.
    Args:
        start (date): The starting date.
        months_ahead (int): Number of months to generate.
    Yields:
        tuple[int, int]: A tuple of (month, year).
    """
    y, m = start.year, start.month
    for _ in range(months_ahead):
        yield m, y
        m += 1
        if m == 13:
            m = 1
            y += 1

def parse_spanish_date(date_str: str) -> date:
    """
    Parse a Spanish date string into a date object. Accepts
    'Lunes, 8 Enero 2026', 'Lunes, 8 de enero de 2026' and month-only dates
    such as 'Diciembre de 2026'. A month-only date maps to the last day of
    that month, so it sorts after the known days and only counts as past once
    the whole month has gone by.
    Args:
        date_str (str): The Spanish date string.
    Returns:
        date: The corresponding date object.
    """
    # Remove weekday, if any
    rest = date_str.split(",", 1)[1] if "," in date_str else date_str
    # '8 Enero 2026', '8 de enero de 2026' or 'diciembre de 2026'
    parts = [p for p in rest.split() if p.lower() != "de"]

    if len(parts) == 2:
        month_str, year_str = parts
        year, month = int(year_str), SPANISH_MONTHS[month_str.lower()]
        return date(year, month, calendar.monthrange(year, month)[1])

    day_str, month_str, year_str = parts
    day = int(day_str)
    month = SPANISH_MONTHS[month_str.lower()]
    year = int(year_str)

    return date(year, month, day)


def calendar_url_for(month: int, year: int) -> str:
    """
    Generate the calendar URL for a given month and year.
    Args:
        month (int): The month (1-12).
        year (int): The year (e.g., 2026).
    Returns:
        str: The calendar URL.
    """
    return f"{BASE_URL}/calendario/{year}/{month:02d}"