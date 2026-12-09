import re

import requests
from bs4 import BeautifulSoup, Tag

from src.dates import is_calendar_date
from src.entry import Entry, State
from src.global_variables import UA

VOLUME_RE = re.compile(r"nº\s*(\d+)", re.I)


def _clean_text(tag: Tag) -> str:
    """The tag's text with whitespace collapsed to single spaces."""
    return " ".join(tag.get_text().split())


def release_key(span: Tag, text: str) -> str:
    """
    Build a stable identifier for a release: the collection id plus the
    volume number. It survives changes to the title, author or any other
    text, so renamed entries can be matched with their previous version.
    Args:
        span (Tag): The release's 'texto-linea' element.
        text (str): The release's cleaned text.
    Returns:
        str: e.g. '77khd#17', or just '77khd' for single volumes. Empty if
        the release has no collection link.
    """
    link = span.select_one('a[href^="/coleccion/"]')
    if link is None:
        return ""
    # '/coleccion/los-diarios-de-la-boticaria-devir-77khd': the slug text may
    # change with the title, the trailing id does not
    slug = link["href"].rstrip("/").rsplit("/", 1)[-1]
    collection_id = slug.rsplit("-", 1)[-1]
    volume = VOLUME_RE.search(text)
    return f"{collection_id}#{volume.group(1)}" if volume else collection_id


def fetch_calendar_entries(url: str) -> list[Entry]:
    """
    Fetch and parse the releases listed in the calendar page at the given URL.
    Args:
        url (str): The URL to fetch the calendar from.
    Returns:
        list[Entry]: One entry per release, in page order.
    Raises:
        RuntimeError: If the server redirects (the URL scheme has changed).
    """

    r = requests.get(url, headers={"User-Agent": UA}, timeout=30, allow_redirects=False)
    r.raise_for_status()
    if 300 <= r.status_code < 400:
        # A redirect means the site changed its URLs: fail loudly instead of
        # silently scraping whatever page we were sent to.
        raise RuntimeError(
            f"{url} redirected to {r.headers.get('Location')!r}; calendar URL format may have changed"
        )

    soup = BeautifulSoup(r.text, "html.parser")
    entries: list[Entry] = []

    # One block per (day, publisher), plus blocks for releases with only a month
    for block in soup.select("section.bloque-editorial"):
        time_tag = block.select_one("p.fecha-editorial time")
        if time_tag is None:
            continue
        date_str = _clean_text(time_tag)
        if not is_calendar_date(date_str):
            continue

        # Only the text list: each release also appears as a cover card
        for span in block.select("li.linea-numero span.texto-linea"):
            # Drop status badges (NOVEDAD, SERIE AL DÍA...): they come and go
            # and would otherwise be reported as changes
            for badge in span.select(".pildora-estado"):
                badge.decompose()
            text = _clean_text(span)
            if text:
                entries.append(Entry(date_str, f"- {text}", release_key(span, text)))

    return entries


def extract_watch_entries(entries: list[Entry], watch: list[str]) -> State:
    """
    Keep the calendar entries that belong to the watched titles.
    Args:
        entries (list[Entry]): The calendar entries.
        watch (list[str]): The list of manga titles to watch.
    Returns:
        State: Each watched title mapped to its entries. An entry matching
        several titles goes to the longest one (e.g. 'Dragon Ball Super'
        rather than 'Dragon Ball').
    """
    results = {w: set() for w in watch}

    for entry in entries:
        item_lower = entry.item.lower()
        matches = [w for w in watch if w.lower() in item_lower]
        if matches:
            results[max(matches, key=len)].add(entry)

    # Convert sets to sorted lists so they can be serialized as JSON
    return {k: sorted([list(x) for x in v]) for k, v in results.items()}
