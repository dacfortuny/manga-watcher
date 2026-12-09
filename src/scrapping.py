import re

import requests
from bs4 import BeautifulSoup, Tag

from src.dates import is_calendar_date
from src.global_variables import UA

VOLUME_RE = re.compile(r"nº\s*(\d+)", re.I)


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


def fetch_calendar_entries(url: str) -> list[tuple[str, str, str]]:
    """Fetch and parse the releases listed in the calendar page at the given URL.
    Args:
        url (str): The URL to fetch the calendar from.
    Returns:
        list[tuple[str, str, str]]: (date, item, key) for each release, where
        date is e.g. 'Martes, 1 de diciembre de 2026' or, when only the month
        is known, 'Diciembre de 2026'; item is the release text prefixed with
        '- '; and key is its stable identifier (see release_key).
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
    entries: list[tuple[str, str, str]] = []

    # One block per (day, publisher), plus blocks for releases with only a month
    for block in soup.select("section.bloque-editorial"):
        time_tag = block.select_one("p.fecha-editorial time")
        if time_tag is None:
            continue
        date_str = " ".join(time_tag.get_text().split())
        if not is_calendar_date(date_str):
            continue

        # Only the text list: each release also appears as a cover card
        for span in block.select("li.linea-numero span.texto-linea"):
            # Drop status badges (NOVEDAD, SERIE AL DÍA...): they come and go
            # and would otherwise be reported as changes
            for badge in span.select(".pildora-estado"):
                badge.decompose()
            text = " ".join(span.get_text().split())
            if text:
                entries.append((date_str, f"- {text}", release_key(span, text)))

    return entries


def extract_watch_entries(
    entries: list[tuple[str, str, str]], watch: list[str]
) -> dict[str, list[list[str]]]:
    """
    Keep the calendar entries that belong to the watched titles.
    Args:
        entries (list[tuple[str, str, str]]): (date, item, key) calendar entries.
        watch (list[str]): The list of manga titles to watch.
    Returns:
        dict[str, list[list[str]]]: A dictionary mapping each manga title to
        its [date, item, key] entries.
    """
    results = {w: set() for w in watch}

    for entry in entries:
        item_lower = entry[1].lower()
        matches = [w for w in watch if w.strip().lower() in item_lower]
        if matches:
            best = max(matches, key=len)
            results[best].add(tuple(entry))

    # Convert sets to sorted lists so they can be serialized as JSON
    return {k: sorted([list(x) for x in v]) for k, v in results.items()}
