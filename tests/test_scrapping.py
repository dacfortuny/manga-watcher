from unittest.mock import Mock, patch

import pytest
import requests

from src.scrapping import extract_watch_entries, fetch_calendar_lines


def test_extract_watch_entries_basic():
    lines = ["Lunes, 8 Enero 2026", "- One Piece vol 120"]
    result = extract_watch_entries(lines, ["One Piece"])
    assert result == {"One Piece": [["Lunes, 8 Enero 2026", "- One Piece vol 120"]]}


def test_extract_watch_entries_case_insensitive():
    lines = ["Lunes, 8 Enero 2026", "- ONE PIECE vol 120"]
    result = extract_watch_entries(lines, ["One Piece"])
    assert result == {"One Piece": [["Lunes, 8 Enero 2026", "- ONE PIECE vol 120"]]}


def test_extract_watch_entries_longest_match_wins():
    lines = ["Lunes, 8 Enero 2026", "- Dragon Ball Super vol 5"]
    result = extract_watch_entries(lines, ["Dragon Ball", "Dragon Ball Super"])
    assert result["Dragon Ball Super"] == [["Lunes, 8 Enero 2026", "- Dragon Ball Super vol 5"]]
    assert result["Dragon Ball"] == []


def test_extract_watch_entries_no_match():
    lines = ["Lunes, 8 Enero 2026", "- Naruto vol 1"]
    result = extract_watch_entries(lines, ["One Piece"])
    assert result == {"One Piece": []}


def test_extract_watch_entries_item_before_date_is_skipped():
    lines = ["- One Piece vol 120", "Lunes, 8 Enero 2026", "- One Piece vol 121"]
    result = extract_watch_entries(lines, ["One Piece"])
    assert result == {"One Piece": [["Lunes, 8 Enero 2026", "- One Piece vol 121"]]}


def test_extract_watch_entries_multiple_dates():
    lines = [
        "Lunes, 8 Enero 2026",
        "- One Piece vol 120",
        "Martes, 9 Enero 2026",
        "- One Piece vol 121",
    ]
    result = extract_watch_entries(lines, ["One Piece"])
    assert len(result["One Piece"]) == 2


def test_extract_watch_entries_empty_watch_list():
    lines = ["Lunes, 8 Enero 2026", "- One Piece vol 120"]
    result = extract_watch_entries(lines, [])
    assert result == {}


def _mock_response(html: str, status_code: int = 200, headers: dict | None = None) -> Mock:
    resp = Mock()
    resp.text = html
    resp.status_code = status_code
    resp.headers = headers or {}
    resp.raise_for_status = Mock()
    return resp


SAMPLE_HTML = """
<html><body>
<div class="bloque-dia" id="dia-01">
  <section class="bloque-editorial" id="dia-01-rba">
    <div class="cabecera-editorial">
      <h2><a class="enlace-entidad" href="#">RBA</a></h2>
      <span class="hoja-editorial"><time datetime="2026-12-01"><span class="solo-lectores">1 de diciembre de 2026</span></time></span>
      <p class="fecha-editorial"><time datetime="2026-12-01">Martes, 1 de diciembre de 2026</time></p>
    </div>
    <ul class="rejilla-portadas">
      <li class="tarjeta-portada tarjeta-numero"><a class="zona-portada" aria-label="One Piece n&#xBA; 120"></a></li>
    </ul>
    <section class="grupo-categoria">
      <ul class="lineas-numero">
        <li class="linea-numero"><a class="miniatura-numero" aria-label="One Piece n&#xBA; 120"><img alt="One Piece" /></a><span class="texto-linea"><a class="enlace-entidad" href="#">One Piece</a> n&#xBA; 120 (de 120 y abierta) / <a class="enlace-entidad" href="#">Eiichiro Oda</a> <span class="pildora-estado" data-etiqueta="novedad">NOVEDAD</span></span></li>
        <li class="linea-numero"><span class="texto-linea"><a class="enlace-entidad" href="#">Naruto</a> n&#xBA; 1 (de 72)</span></li>
      </ul>
    </section>
  </section>
</div>
<div class="bloque-dia" id="dia-02">
  <section class="bloque-editorial" id="dia-02-planeta">
    <p class="fecha-editorial"><time datetime="2026-12-02">Mi&#xE9;rcoles, 2 de diciembre de 2026</time></p>
    <ul class="lineas-numero">
      <li class="linea-numero"><span class="texto-linea"><a class="enlace-entidad" href="#">Detective Conan</a> n&#xBA; 105</span></li>
    </ul>
  </section>
</div>
<div class="bloque-dia" id="sin-dia">
  <section class="bloque-editorial" id="sin-dia-gtm">
    <p class="fecha-editorial"><time datetime="2026-12">Diciembre de 2026</time></p>
    <ul class="lineas-numero">
      <li class="linea-numero"><span class="texto-linea">Sin fecha nº 1</span></li>
    </ul>
  </section>
</div>
</body></html>
"""


def _fetch(html: str) -> list[str]:
    with patch("src.scrapping.requests.get", return_value=_mock_response(html)):
        return fetch_calendar_lines("http://example.com")


def test_fetch_calendar_lines_parses_dates_and_items():
    assert _fetch(SAMPLE_HTML) == [
        "Martes, 1 de diciembre de 2026",
        "- One Piece nº 120 (de 120 y abierta) / Eiichiro Oda",
        "- Naruto nº 1 (de 72)",
        "Miércoles, 2 de diciembre de 2026",
        "- Detective Conan nº 105",
    ]


def test_fetch_calendar_lines_ignores_cover_cards():
    lines = _fetch(SAMPLE_HTML)
    assert sum("One Piece" in ln for ln in lines) == 1


def test_fetch_calendar_lines_strips_status_badges():
    assert not any("NOVEDAD" in ln for ln in _fetch(SAMPLE_HTML))


def test_fetch_calendar_lines_skips_month_only_blocks():
    lines = _fetch(SAMPLE_HTML)
    assert "Diciembre de 2026" not in lines
    assert not any("Sin fecha" in ln for ln in lines)


def test_fetch_calendar_lines_end_to_end_with_extract():
    result = extract_watch_entries(_fetch(SAMPLE_HTML), ["One Piece", "Detective Conan"])
    assert result == {
        "One Piece": [["Martes, 1 de diciembre de 2026", "- One Piece nº 120 (de 120 y abierta) / Eiichiro Oda"]],
        "Detective Conan": [["Miércoles, 2 de diciembre de 2026", "- Detective Conan nº 105"]],
    }


def test_fetch_calendar_lines_empty_page():
    assert _fetch("<html><body></body></html>") == []


def test_fetch_calendar_lines_raises_on_redirect():
    resp = _mock_response("", status_code=301, headers={"Location": "/calendario"})
    with patch("src.scrapping.requests.get", return_value=resp):
        with pytest.raises(RuntimeError, match="redirected"):
            fetch_calendar_lines("http://example.com")


def test_fetch_calendar_lines_does_not_follow_redirects():
    with patch("src.scrapping.requests.get", return_value=_mock_response(SAMPLE_HTML)) as get:
        fetch_calendar_lines("http://example.com")
    assert get.call_args.kwargs["allow_redirects"] is False


def test_fetch_calendar_lines_raises_on_http_error():
    resp = Mock()
    resp.raise_for_status.side_effect = requests.HTTPError("404 Not Found")
    with patch("src.scrapping.requests.get", return_value=resp):
        with pytest.raises(requests.HTTPError):
            fetch_calendar_lines("http://example.com")
