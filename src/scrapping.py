import requests
from bs4 import BeautifulSoup

from src.dates import DATE_RE
from src.global_variables import UA


def fetch_calendar_lines(url: str) -> list[str]:
    """Fetch and parse calendar lines from the given URL.
    Args:
        url (str): The URL to fetch the calendar from.
    Returns:
        list[str]: A flat list where each date header (e.g. 'Martes, 1 de
        diciembre de 2026') is followed by its items, each prefixed with '- '.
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
    lines: list[str] = []

    # One block per (day, publisher): a date header plus its list of releases
    for block in soup.select("section.bloque-editorial"):
        time_tag = block.select_one("p.fecha-editorial time")
        if time_tag is None:
            continue
        date_str = " ".join(time_tag.get_text().split())
        if not DATE_RE.search(date_str):
            continue
        lines.append(date_str)

        # Only the text list: each release also appears as a cover card
        for span in block.select("li.linea-numero span.texto-linea"):
            # Drop status badges (NOVEDAD, SERIE AL DÍA...): they come and go
            # and would otherwise be reported as changes
            for badge in span.select(".pildora-estado"):
                badge.decompose()
            text = " ".join(span.get_text().split())
            if text:
                lines.append(f"- {text}")

    return lines


def extract_watch_entries(lines: list[str], watch: list[str]) -> dict[str, list[list[str]]]:
    """
    Extract watch entries from calendar lines.
    Args:
        lines (list[str]): The calendar lines.
        watch (list[str]): The list of manga titles to watch.
    Returns:
        dict[str, list[list[str]]]: A dictionary mapping manga titles to their release entries.
    """
    current_date = None
    results = {w: set() for w in watch}

    for ln in lines:

        # Detect date headers
        if DATE_RE.search(ln):
            current_date = ln
            continue

        # Detect items
        item = ln.strip()
        if current_date and item.startswith("-"):
            item_lower = item.strip().lower()
            matches = [w for w in watch if w.strip().lower() in item_lower]
            if matches:
                best = max(matches, key=len)
                results[best].add((current_date, item))

    # Convert sets to sorted lists so they can be serialized as JSON
    return {k: sorted([list(x) for x in v]) for k, v in results.items()}