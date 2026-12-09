from collections import defaultdict
from datetime import date
from difflib import SequenceMatcher

from src.dates import parse_spanish_date
from src.entry import Entry, State
from src.files import merge_states


def is_legacy_state(state: State) -> bool:
    """Whether a state was saved by an older version, without release keys."""
    return any(len(entry) != 3 for entries in state.values() for entry in entries)


def carry_over_failed_months(old: State, new: State, failed_months: set[tuple[int, int]]) -> State:
    """
    Keep the old entries of the months whose page could not be fetched, so a
    temporary failure is not reported as removals (and as additions on the
    next successful run).
    Args:
        old (State): The previous state.
        new (State): The state built from the pages that were fetched.
        failed_months (set[tuple[int, int]]): (month, year) of the failed pages.
    Returns:
        State: The new state plus the old entries of the failed months, for
        the titles still being watched.
    """
    if not failed_months:
        return new

    def in_failed_month(entry: list[str]) -> bool:
        entry_date = parse_spanish_date(entry[0])
        return (entry_date.month, entry_date.year) in failed_months

    kept = {
        title: [entry for entry in entries if in_failed_month(entry)]
        for title, entries in old.items()
        if title in new
    }
    return merge_states(new, kept)


def match_by_key(removed: set[Entry], added: set[Entry]) -> list[tuple[Entry, Entry]]:
    """
    Pair removed and added entries that are the same release (same key),
    i.e. whose text and/or date changed.
    When a key has several candidates (e.g. a regular and a special edition
    of the same volume), entries on the same date are paired first and then
    the most similar texts.
    Args:
        removed (set[Entry]): Entries no longer listed.
        added (set[Entry]): Entries newly listed.
    Returns:
        list[tuple[Entry, Entry]]: (old entry, new entry) pairs.
    """
    removed_by_key, added_by_key = defaultdict(list), defaultdict(list)
    for entry in removed:
        removed_by_key[entry.key].append(entry)
    for entry in added:
        added_by_key[entry.key].append(entry)

    pairs = []
    for key in sorted(removed_by_key.keys() & added_by_key.keys()):
        if not key:
            continue
        candidates = sorted(
            (
                (old.date == new.date, SequenceMatcher(None, old.item, new.item).ratio(), old, new)
                for old in removed_by_key[key]
                for new in added_by_key[key]
            ),
            reverse=True,
        )
        used = set()
        for _, _, old, new in candidates:
            if old not in used and new not in used:
                pairs.append((old, new))
                used.update((old, new))
    return pairs


def _sort_key(entry: Entry) -> tuple[date, str]:
    return parse_spanish_date(entry.date), entry.item


def _format_by_date(entries: set[Entry]) -> list[str]:
    """Format entries as lines grouped under date headers, sorted by date."""
    lines = []
    previous_date = None
    for entry in sorted(entries, key=_sort_key):
        if entry.date != previous_date:
            lines.append(f"\n{entry.date}")
            previous_date = entry.date
        lines.append(entry.item)
    return lines


def compute_changes(old: State, new: State) -> dict[str, list[str]]:
    """
    Compute the changes between the old and new state.
    An entry whose text changed but which keeps its date (e.g. a fixed author
    or title) is not reported. One whose date changed is reported as a date
    change, not as removed + added.
    Args:
        old (State): The old state of the calendar.
        new (State): The new state of the calendar.
    Returns:
        dict[str, list[str]]: Formatted lines for the added, removed and
        rescheduled entries.
    """
    old_entries = {Entry(*e) for entries in old.values() for e in entries}
    new_entries = {Entry(*e) for entries in new.values() for e in entries}
    removed = old_entries - new_entries
    added = new_entries - old_entries

    date_changes = []
    for old_entry, new_entry in match_by_key(removed, added):
        removed.discard(old_entry)
        added.discard(new_entry)
        if old_entry.date != new_entry.date:
            date_changes.append((old_entry, new_entry))

    # Ignore removals for dates already in the past: they fell off the scrape
    # window, they were not cancelled
    today = date.today()
    removed = {e for e in removed if parse_spanish_date(e.date) >= today}

    date_changes.sort(key=lambda pair: _sort_key(pair[1]))

    return {
        "entries_added": _format_by_date(added),
        "entries_removed": _format_by_date(removed),
        "entries_date_changed": [
            f"{new_entry.item}\n  {old_entry.date} → {new_entry.date}"
            for old_entry, new_entry in date_changes
        ],
    }
