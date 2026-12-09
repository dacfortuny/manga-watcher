from datetime import date

from src.changes import carry_over_failed_months, compute_changes, is_legacy_state
from src.dates import calendar_url_for, month_year_iter
from src.email import send_email
from src.files import load_state, load_watch_list, merge_states, save_state
from src.scrapping import extract_watch_entries, fetch_calendar_entries

MONTHS_AHEAD = 12


def main():
    watch = load_watch_list()

    new_state = {w: [] for w in watch}
    failed_months = set()

    for month, year in month_year_iter(date.today(), months_ahead=MONTHS_AHEAD):
        url = calendar_url_for(month, year)

        try:
            entries = fetch_calendar_entries(url)
        except Exception as e:
            print(f"Warning: failed to fetch {url}: {e}")
            failed_months.add((month, year))
            continue

        if not entries:
            print(f"Warning: no releases found at {url} (page layout may have changed)")

        new_state = merge_states(new_state, extract_watch_entries(entries, watch))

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
