from unittest.mock import Mock, patch

import pytest
import requests

from src.entry import Entry
from src.scrapping import extract_watch_entries, fetch_calendar_entries

DATE = "Martes, 1 de diciembre de 2026"


def test_extract_watch_entries_basic():
    entries = [Entry(DATE, "- One Piece nº 120", "op1#120")]
    result = extract_watch_entries(entries, ["One Piece"])
    assert result == {"One Piece": [[DATE, "- One Piece nº 120", "op1#120"]]}


def test_extract_watch_entries_case_insensitive():
    entries = [Entry(DATE, "- ONE PIECE nº 120", "op1#120")]
    result = extract_watch_entries(entries, ["One Piece"])
    assert result == {"One Piece": [[DATE, "- ONE PIECE nº 120", "op1#120"]]}


def test_extract_watch_entries_longest_match_wins():
    entries = [Entry(DATE, "- Dragon Ball Super nº 5", "dbs1#5")]
    result = extract_watch_entries(entries, ["Dragon Ball", "Dragon Ball Super"])
    assert result["Dragon Ball Super"] == [[DATE, "- Dragon Ball Super nº 5", "dbs1#5"]]
    assert result["Dragon Ball"] == []


def test_extract_watch_entries_no_match():
    entries = [Entry(DATE, "- Naruto nº 1", "nar1#1")]
    assert extract_watch_entries(entries, ["One Piece"]) == {"One Piece": []}


def test_extract_watch_entries_multiple_dates():
    entries = [
        Entry(DATE, "- One Piece nº 120", "op1#120"),
        Entry("Miércoles, 2 de diciembre de 2026", "- One Piece nº 121", "op1#121"),
    ]
    assert len(extract_watch_entries(entries, ["One Piece"])["One Piece"]) == 2


def test_extract_watch_entries_empty_watch_list():
    assert extract_watch_entries([Entry(DATE, "- One Piece nº 120", "op1#120")], []) == {}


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
      <h2><a class="enlace-entidad" href="/calendario?editorial=rba">RBA</a></h2>
      <span class="hoja-editorial"><time datetime="2026-12-01"><span class="solo-lectores">1 de diciembre de 2026</span></time></span>
      <p class="fecha-editorial"><time datetime="2026-12-01">Martes, 1 de diciembre de 2026</time></p>
    </div>
    <ul class="rejilla-portadas">
      <li class="tarjeta-portada tarjeta-numero"><a class="zona-portada" href="/coleccion/one-piece-op1" aria-label="One Piece n&#xBA; 120"></a></li>
    </ul>
    <section class="grupo-categoria">
      <ul class="lineas-numero">
        <li class="linea-numero"><a class="miniatura-numero" href="/coleccion/one-piece-op1" aria-label="One Piece n&#xBA; 120"><img alt="One Piece" /></a><span class="texto-linea"><a class="enlace-entidad" href="/coleccion/one-piece-op1">One Piece</a> n&#xBA; 120 (de 120 y abierta) / <a class="enlace-entidad" href="/autor/eiichiro-oda-x1">Eiichiro Oda</a> <span class="pildora-estado" data-etiqueta="novedad">NOVEDAD</span></span></li>
        <li class="linea-numero"><span class="texto-linea"><a class="enlace-entidad" href="/coleccion/naruto-nar1">Naruto</a> n&#xBA; 1 (de 72)</span></li>
      </ul>
    </section>
  </section>
</div>
<div class="bloque-dia" id="dia-02">
  <section class="bloque-editorial" id="dia-02-planeta">
    <p class="fecha-editorial"><time datetime="2026-12-02">Mi&#xE9;rcoles, 2 de diciembre de 2026</time></p>
    <ul class="lineas-numero">
      <li class="linea-numero"><span class="texto-linea"><a class="enlace-entidad" href="/coleccion/detective-conan-ilustraciones-dc9">Detective Conan: Ilustraciones</a> / Gosho Aoyama <span class="pildora-estado">N&#xDA;MERO &#xDA;NICO</span></span></li>
    </ul>
  </section>
</div>
<div class="bloque-dia" id="sin-dia">
  <section class="bloque-editorial" id="sin-dia-gtm">
    <p class="fecha-editorial"><time datetime="2026-12">Diciembre de 2026</time></p>
    <ul class="lineas-numero">
      <li class="linea-numero"><span class="texto-linea"><a class="enlace-entidad" href="/coleccion/kinnikuman-kn7">Kinnikuman</a> n&#xBA; 5</span></li>
    </ul>
  </section>
</div>
</body></html>
"""


def _fetch(html: str) -> list[tuple[str, str, str]]:
    with patch("src.scrapping.requests.get", return_value=_mock_response(html)):
        return fetch_calendar_entries("http://example.com")


def test_fetch_calendar_entries_parses_dates_items_and_keys():
    assert _fetch(SAMPLE_HTML) == [
        (DATE, "- One Piece nº 120 (de 120 y abierta) / Eiichiro Oda", "op1#120"),
        (DATE, "- Naruto nº 1 (de 72)", "nar1#1"),
        ("Miércoles, 2 de diciembre de 2026", "- Detective Conan: Ilustraciones / Gosho Aoyama", "dc9"),
        ("Diciembre de 2026", "- Kinnikuman nº 5", "kn7#5"),
    ]


def test_fetch_calendar_entries_ignores_cover_cards():
    assert sum("One Piece" in e[1] for e in _fetch(SAMPLE_HTML)) == 1


def test_fetch_calendar_entries_strips_status_badges():
    texts = " ".join(e[1] for e in _fetch(SAMPLE_HTML))
    assert "NOVEDAD" not in texts
    assert "NÚMERO ÚNICO" not in texts


def test_fetch_calendar_entries_includes_month_only_blocks():
    assert ("Diciembre de 2026", "- Kinnikuman nº 5", "kn7#5") in _fetch(SAMPLE_HTML)


def test_fetch_calendar_entries_key_ignores_slug_text():
    # The slug text follows the title; only the trailing id identifies the collection
    renamed = SAMPLE_HTML.replace("/coleccion/one-piece-op1", "/coleccion/one-piece-edicion-nueva-op1")
    assert _fetch(renamed)[0][2] == "op1#120"


def test_fetch_calendar_entries_without_collection_link_has_empty_key():
    html = """<section class="bloque-editorial">
      <p class="fecha-editorial"><time>Martes, 1 de diciembre de 2026</time></p>
      <ul><li class="linea-numero"><span class="texto-linea">Sin enlace nº 3</span></li></ul>
    </section>"""
    assert _fetch(html) == [(DATE, "- Sin enlace nº 3", "")]


def test_fetch_calendar_entries_skips_blocks_with_unknown_date():
    html = """<section class="bloque-editorial">
      <p class="fecha-editorial"><time>Próximamente</time></p>
      <ul><li class="linea-numero"><span class="texto-linea">Algo nº 1</span></li></ul>
    </section>"""
    assert _fetch(html) == []


def test_fetch_calendar_entries_end_to_end_with_extract():
    result = extract_watch_entries(_fetch(SAMPLE_HTML), ["One Piece", "Kinnikuman"])
    assert result == {
        "One Piece": [[DATE, "- One Piece nº 120 (de 120 y abierta) / Eiichiro Oda", "op1#120"]],
        "Kinnikuman": [["Diciembre de 2026", "- Kinnikuman nº 5", "kn7#5"]],
    }


def test_fetch_calendar_entries_empty_page():
    assert _fetch("<html><body></body></html>") == []


def test_fetch_calendar_entries_raises_on_redirect():
    resp = _mock_response("", status_code=301, headers={"Location": "/calendario"})
    with patch("src.scrapping.requests.get", return_value=resp):
        with pytest.raises(RuntimeError, match="redirected"):
            fetch_calendar_entries("http://example.com")


def test_fetch_calendar_entries_does_not_follow_redirects():
    with patch("src.scrapping.requests.get", return_value=_mock_response(SAMPLE_HTML)) as get:
        fetch_calendar_entries("http://example.com")
    assert get.call_args.kwargs["allow_redirects"] is False


def test_fetch_calendar_entries_raises_on_http_error():
    resp = Mock()
    resp.raise_for_status.side_effect = requests.HTTPError("404 Not Found")
    with patch("src.scrapping.requests.get", return_value=resp):
        with pytest.raises(requests.HTTPError):
            fetch_calendar_entries("http://example.com")
