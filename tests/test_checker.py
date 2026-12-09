from datetime import date

import pytest

import checker
from src.entry import Entry

JAN = "Martes, 2 de enero de 2099"
FEB = "Lunes, 2 de febrero de 2099"
VOL_1 = ["- One Piece nº 1", "op#1"]
VOL_2 = ["- One Piece nº 2", "op#2"]


@pytest.fixture
def run(monkeypatch):
    """
    Run checker.main() on 1 Jan 2099 against a fake calendar and state, with
    no network, files or email.
    The calendar is a dict {month number: entries, or an exception to raise};
    missing months are empty. Returns (emails sent, state saved).
    """

    class FakeDate(date):
        @classmethod
        def today(cls):
            return date(2099, 1, 1)

    def _run(old_state, calendar):
        def fetch(url):
            # URLs end in '/2099/01'
            page = calendar.get(int(url.rsplit("/", 1)[-1]), [])
            if isinstance(page, Exception):
                raise page
            return page

        sent, saved = [], {}
        monkeypatch.setattr(checker, "date", FakeDate)
        monkeypatch.setattr(checker, "load_watch_list", lambda: ["One Piece"])
        monkeypatch.setattr(checker, "load_state", lambda: old_state)
        monkeypatch.setattr(checker, "save_state", saved.update)
        monkeypatch.setattr(checker, "fetch_calendar_entries", fetch)
        monkeypatch.setattr(checker, "send_email", sent.append)
        checker.main()
        return sent, saved

    return _run


def test_main_no_changes_sends_nothing(run):
    old = {"One Piece": [[JAN, *VOL_1]]}
    sent, saved = run(old, {1: [Entry(JAN, *VOL_1)]})
    assert sent == []
    assert saved == old


def test_main_sends_changes_and_saves_new_state(run):
    old = {"One Piece": [[JAN, *VOL_1]]}
    sent, saved = run(old, {1: [Entry(JAN, *VOL_1)], 2: [Entry(FEB, *VOL_2)]})
    [changes] = sent
    assert "- One Piece nº 2" in changes["entries_added"]
    assert sorted(saved["One Piece"]) == sorted([[JAN, *VOL_1], [FEB, *VOL_2]])


def test_main_failed_month_not_reported_as_removed(run):
    old = {"One Piece": [[JAN, *VOL_1], [FEB, *VOL_2]]}
    sent, saved = run(old, {1: OSError("down"), 2: [Entry(FEB, *VOL_2)]})
    assert sent == []
    assert sorted(saved["One Piece"]) == sorted(old["One Piece"])


def test_main_legacy_state_is_replaced_without_email(run):
    legacy = {"One Piece": [["Lunes, 8 Enero 2099", "- One Piece vol 1"]]}
    sent, saved = run(legacy, {2: [Entry(FEB, *VOL_2)]})
    assert sent == []
    assert saved == {"One Piece": [[FEB, *VOL_2]]}
