from datetime import date

import pytest

from src.dates import DATE_RE, SPANISH_MONTHS, is_calendar_date, calendar_url_for, month_year_iter, parse_spanish_date


def test_parse_spanish_date_basic():
    assert parse_spanish_date("Lunes, 8 Enero 2026") == date(2026, 1, 8)


def test_parse_spanish_date_case_insensitive():
    assert parse_spanish_date("Lunes, 8 ENERO 2026") == date(2026, 1, 8)
    assert parse_spanish_date("Lunes, 8 enero 2026") == date(2026, 1, 8)


def test_parse_spanish_date_all_months():
    for name, num in SPANISH_MONTHS.items():
        d = parse_spanish_date(f"Lunes, 1 {name.capitalize()} 2026")
        assert d.month == num


def test_parse_spanish_date_with_de():
    assert parse_spanish_date("Martes, 1 de diciembre de 2026") == date(2026, 12, 1)
    assert parse_spanish_date("Miércoles, 2 de diciembre de 2026") == date(2026, 12, 2)


def test_date_re_matches_both_formats():
    assert DATE_RE.search("Lunes, 8 Enero 2026")
    assert DATE_RE.search("Martes, 1 de diciembre de 2026")
    # Month-only entries ("sin día") are not day headers
    assert not DATE_RE.search("Diciembre de 2026")


def test_parse_spanish_date_month_only_is_last_day():
    assert parse_spanish_date("Diciembre de 2026") == date(2026, 12, 31)
    assert parse_spanish_date("Febrero de 2028") == date(2028, 2, 29)


def test_is_calendar_date():
    assert is_calendar_date("Martes, 1 de diciembre de 2026")
    assert is_calendar_date("Lunes, 8 Enero 2026")
    assert is_calendar_date("Diciembre de 2026")
    assert not is_calendar_date("Calendario de 2027")
    assert not is_calendar_date("Próximamente")
    assert not is_calendar_date("- Diciembre de 2026")


def test_parse_spanish_date_invalid_month():
    with pytest.raises(KeyError):
        parse_spanish_date("Lunes, 8 January 2026")


def test_parse_spanish_date_all_weekdays():
    weekdays = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]
    for day in weekdays:
        d = parse_spanish_date(f"{day}, 1 Enero 2026")
        assert d == date(2026, 1, 1)


def test_month_year_iter_basic():
    result = list(month_year_iter(date(2026, 1, 1), months_ahead=3))
    assert result == [(1, 2026), (2, 2026), (3, 2026)]


def test_month_year_iter_year_rollover():
    result = list(month_year_iter(date(2025, 11, 1), months_ahead=4))
    assert result == [(11, 2025), (12, 2025), (1, 2026), (2, 2026)]


def test_month_year_iter_from_december():
    result = list(month_year_iter(date(2025, 12, 1), months_ahead=2))
    assert result == [(12, 2025), (1, 2026)]


def test_month_year_iter_default_count():
    result = list(month_year_iter(date(2026, 1, 1)))
    assert len(result) == 12


def test_month_year_iter_spans_two_years():
    result = list(month_year_iter(date(2025, 7, 1), months_ahead=12))
    years = {y for _, y in result}
    assert years == {2025, 2026}


def test_calendar_url_for_path_format():
    assert calendar_url_for(3, 2026) == "https://www.listadomanga.es/calendario/2026/03"
    assert calendar_url_for(12, 2026) == "https://www.listadomanga.es/calendario/2026/12"


def test_calendar_url_for_starts_with_https():
    url = calendar_url_for(1, 2026)
    assert url.startswith("https://")
