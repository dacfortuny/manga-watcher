from collections import defaultdict
from datetime import date
from difflib import SequenceMatcher

from src.dates import calendar_url_for, month_year_iter, parse_spanish_date
from src.email import send_email
from src.files import load_state, load_watch_list, merge_states, save_state
from src.scrapping import extract_watch_entries, fetch_calendar_entries


def _flatten(state: dict) -> set[tuple[str, ...]]:
    """All the entries of a state, across titles, as hashable tuples."""
    return {tuple(entry) for entries in state.values() for entry in entries}


def is_legacy_state(state: dict) -> bool:
    """Whether a state was saved by a version without release keys."""
    return any(len(entry) != 3 for entries in state.values() for entry in entries)


def match_by_key(removed: set[tuple], added: set[tuple]) -> list[tuple[tuple, tuple]]:
    """
    Pair removed and added entries that are the same release (same key),
    i.e. whose text and/or date changed.
    When a key has several candidates (e.g. a regular and a special edition
    of the same volume), entries on the same date are paired first and then
    the most similar texts.
    Args:
        removed (set[tuple]): (date, item, key) entries no longer listed.
        added (set[tuple]): (date, item, key) entries newly listed.
    Returns:
        list[tuple[tuple, tuple]]: (old entry, new entry) pairs.
    """
    removed_by_key, added_by_key = defaultdict(list), defaultdict(list)
    for entry in removed:
        removed_by_key[entry[2]].append(entry)
    for entry in added:
        added_by_key[entry[2]].append(entry)

    pairs = []
    for key in sorted(removed_by_key.keys() & added_by_key.keys()):
        if not key:
            continue
        candidates = sorted(
            (
                (old[0] == new[0], SequenceMatcher(None, old[1], new[1]).ratio(), old, new)
                for old in removed_by_key[key]
                for new in added_by_key[key]
            ),
            reverse=True,
        )
        used_old, used_new = set(), set()
        for _, _, old, new in candidates:
            if old not in used_old and new not in used_new:
                pairs.append((old, new))
                used_old.add(old)
                used_new.add(new)
    return pairs


def _format_by_date(entries: set[tuple]) -> list[str]:
    """Format entries as lines grouped under date headers, sorted by date."""
    lines = []
    previous_date = None
    for date_str, item, *_ in sorted(entries, key=lambda e: (parse_spanish_date(e[0]), e[1])):
        if date_str != previous_date:
            lines.append(f"\n{date_str}")
            previous_date = date_str
        lines.append(item)
    return lines


def compute_changes(old: dict, new: dict) -> dict[str, list[str]]:
    """Compute the changes between the old and new state.
    An entry whose text changed but which keeps its date (e.g. a fixed author
    or title) is not reported. One whose date changed is reported as a date
    change, not as removed + added.
    Args:
        old (dict): The old state of the calendar.
        new (dict): The new state of the calendar.
    Returns:
        dict[str, list[str]]: Formatted lines for the added, removed and
        rescheduled entries.
    """
    old_entries, new_entries = _flatten(old), _flatten(new)
    removed = old_entries - new_entries
    added = new_entries - old_entries

    date_changes = []
    for old_entry, new_entry in match_by_key(removed, added):
        removed.discard(old_entry)
        added.discard(new_entry)
        if old_entry[0] != new_entry[0]:
            date_changes.append((old_entry, new_entry))

    # Ignore removals for dates already in the past: they fell off the scrape
    # window, they were not cancelled
    today = date.today()
    removed = {e for e in removed if parse_spanish_date(e[0]) >= today}

    date_changes.sort(key=lambda p: (parse_spanish_date(p[1][0]), p[1][1]))
    entries_date_changed = [
        f"{new_entry[1]}\n  {old_entry[0]} → {new_entry[0]}"
        for old_entry, new_entry in date_changes
    ]

    return {
        "entries_added": _format_by_date(added),
        "entries_removed": _format_by_date(removed),
        "entries_date_changed": entries_date_changed,
    }


def carry_over_failed_months(old: dict, new: dict, failed_months: set[tuple[int, int]]) -> dict:
    """
    Keep the old entries of the months whose page could not be fetched, so a
    temporary failure is not reported as removals (and as additions on the
    next successful run).
    Args:
        old (dict): The previous state.
        new (dict): The state built from the pages that were fetched.
        failed_months (set[tuple[int, int]]): (month, year) of the failed pages.
    Returns:
        dict: The new state plus the old entries of the failed months, for
        the titles still being watched.
    """
    if not failed_months:
        return new
    kept = {}
    for title, entries in old.items():
        if title not in new:
            continue
        kept[title] = []
        for entry in entries:
            entry_date = parse_spanish_date(entry[0])
            if (entry_date.month, entry_date.year) in failed_months:
                kept[title].append(entry)
    return merge_states(new, kept)


def main():
    watch = load_watch_list()

    new_state = {w: [] for w in watch}

    start = date.today()
    checked_urls = []
    failed_months = set()

    for month, year in month_year_iter(start, months_ahead=12):
        url = calendar_url_for(month, year)
        checked_urls.append(url)

        try:
            entries = fetch_calendar_entries(url)
        except Exception as e:
            print(f"Warning: failed to fetch {url}: {e}")
            failed_months.add((month, year))
            continue

        if not entries:
            print(f"Warning: no releases found at {url} (page layout may have changed)")

        month_state = extract_watch_entries(entries, watch)
        new_state = merge_states(new_state, month_state)

    old_state = load_state()
    if is_legacy_state(old_state):
        # Saved by an older version, in a format that can't be compared:
        # start over from the current calendar without notifying
        print("Info: state file has an old format; saving a fresh state without sending email")
        save_state(new_state)
        return

    new_state = carry_over_failed_months(old_state, new_state, failed_months)
    changes = compute_changes(old_state, new_state)

    if any(changes.values()):
        try:
            send_email(changes)
        except Exception as e:
            print(f"Warning: failed to send email: {e}")

    save_state(new_state)


if __name__ == "__main__":
    main()
