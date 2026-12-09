from checker import compute_changes, is_legacy_state, match_by_key

FUTURE_DATE = "Lunes, 1 Enero 2099"
FUTURE_DATE_2 = "Martes, 2 de enero de 2099"
PAST_DATE = "Lunes, 1 Enero 2020"
NO_CHANGES = {"entries_added": [], "entries_removed": [], "entries_date_changed": []}


def test_compute_changes_no_changes():
    state = {"One Piece": [[FUTURE_DATE, "- One Piece vol 1", "op#1"]]}
    assert compute_changes(state, state) == NO_CHANGES


def test_compute_changes_added():
    old = {"One Piece": []}
    new = {"One Piece": [[FUTURE_DATE, "- One Piece vol 1", "op#1"]]}
    changes = compute_changes(old, new)
    assert any("One Piece" in s for s in changes["entries_added"])
    assert changes["entries_removed"] == []


def test_compute_changes_removed_future():
    old = {"One Piece": [[FUTURE_DATE, "- One Piece vol 1", "op#1"]]}
    new = {"One Piece": []}
    changes = compute_changes(old, new)
    assert changes["entries_added"] == []
    assert any("One Piece" in s for s in changes["entries_removed"])


def test_compute_changes_removed_past_not_reported():
    old = {"One Piece": [[PAST_DATE, "- One Piece vol 1", "op#1"]]}
    new = {"One Piece": []}
    assert compute_changes(old, new) == NO_CHANGES


def test_compute_changes_date_header_in_added():
    old = {"One Piece": []}
    new = {"One Piece": [[FUTURE_DATE, "- One Piece vol 1", "op#1"]]}
    assert FUTURE_DATE in compute_changes(old, new)["entries_added"][0]


def test_compute_changes_date_header_in_removed():
    old = {"One Piece": [[FUTURE_DATE, "- One Piece vol 1", "op#1"]]}
    new = {"One Piece": []}
    assert FUTURE_DATE in compute_changes(old, new)["entries_removed"][0]


def test_compute_changes_sorted_by_date():
    old = {"One Piece": []}
    new = {"One Piece": [[FUTURE_DATE_2, "- One Piece B", "op#2"], [FUTURE_DATE, "- One Piece A", "op#1"]]}
    added = compute_changes(old, new)["entries_added"]
    pos1 = next(i for i, s in enumerate(added) if FUTURE_DATE in s)
    pos2 = next(i for i, s in enumerate(added) if FUTURE_DATE_2 in s)
    assert pos1 < pos2


def test_compute_changes_title_absent_in_old():
    new = {"One Piece": [[FUTURE_DATE, "- One Piece vol 1", "op#1"]]}
    assert any("One Piece" in s for s in compute_changes({}, new)["entries_added"])


def test_compute_changes_multiple_titles():
    old = {"One Piece": [], "Naruto": []}
    new = {
        "One Piece": [[FUTURE_DATE, "- One Piece vol 1", "op#1"]],
        "Naruto": [[FUTURE_DATE, "- Naruto vol 1", "nar#1"]],
    }
    added_text = " ".join(compute_changes(old, new)["entries_added"])
    assert "One Piece" in added_text
    assert "Naruto" in added_text


def test_compute_changes_text_change_same_date_ignored():
    old = {"One Piece": [[FUTURE_DATE, "- One Piece nº 1 / Eiichiro Odda", "op#1"]]}
    new = {"One Piece": [[FUTURE_DATE, "- One Piece nº 1 / Eiichiro Oda", "op#1"]]}
    assert compute_changes(old, new) == NO_CHANGES


def test_compute_changes_date_change_reported_once():
    old = {"One Piece": [[FUTURE_DATE, "- One Piece nº 1", "op#1"]]}
    new = {"One Piece": [[FUTURE_DATE_2, "- One Piece nº 1", "op#1"]]}
    changes = compute_changes(old, new)
    assert changes["entries_added"] == []
    assert changes["entries_removed"] == []
    assert changes["entries_date_changed"] == [f"- One Piece nº 1\n  {FUTURE_DATE} → {FUTURE_DATE_2}"]


def test_compute_changes_date_and_text_change_shows_new_text():
    old = {"One Piece": [[FUTURE_DATE, "- One Piece nº 1 / Odda", "op#1"]]}
    new = {"One Piece": [[FUTURE_DATE_2, "- One Piece nº 1 / Oda", "op#1"]]}
    [line] = compute_changes(old, new)["entries_date_changed"]
    assert line.startswith("- One Piece nº 1 / Oda")


def test_compute_changes_date_change_from_past_date_reported():
    old = {"One Piece": [[PAST_DATE, "- One Piece nº 1", "op#1"]]}
    new = {"One Piece": [[FUTURE_DATE, "- One Piece nº 1", "op#1"]]}
    assert len(compute_changes(old, new)["entries_date_changed"]) == 1


def test_compute_changes_month_only_to_exact_day():
    old = {"One Piece": [["Enero de 2099", "- One Piece nº 1", "op#1"]]}
    new = {"One Piece": [[FUTURE_DATE_2, "- One Piece nº 1", "op#1"]]}
    [line] = compute_changes(old, new)["entries_date_changed"]
    assert "Enero de 2099 → " in line


def test_compute_changes_month_only_in_current_month_not_past():
    from datetime import date

    from src.dates import SPANISH_MONTHS
    today = date.today()
    month = next(name for name, num in SPANISH_MONTHS.items() if num == today.month)
    old = {"One Piece": [[f"{month.capitalize()} de {today.year}", "- One Piece nº 1", "op#1"]]}
    assert compute_changes(old, {"One Piece": []})["entries_removed"] != []


def test_compute_changes_different_keys_not_paired():
    old = {"One Piece": [[FUTURE_DATE, "- One Piece nº 1", "op#1"]]}
    new = {"One Piece": [[FUTURE_DATE_2, "- One Piece nº 2", "op#2"]]}
    changes = compute_changes(old, new)
    assert changes["entries_date_changed"] == []
    assert changes["entries_added"] and changes["entries_removed"]


def test_compute_changes_empty_key_not_paired():
    old = {"One Piece": [[FUTURE_DATE, "- One Piece A", ""]]}
    new = {"One Piece": [[FUTURE_DATE, "- One Piece B", ""]]}
    changes = compute_changes(old, new)
    assert changes["entries_added"] and changes["entries_removed"]


def test_match_by_key_regular_and_special_edition():
    # Same volume in two editions: both move to a new date and the special
    # one is renamed. Each must be paired with its own edition.
    regular_old = (FUTURE_DATE, "- Boticaria nº 17 (de 17)", "bot#17")
    special_old = (FUTURE_DATE, "- Boticaria nº 17 (de 17) - Edición Especial + Libreta", "bot#17")
    regular_new = (FUTURE_DATE_2, "- Boticaria nº 17 (de 17)", "bot#17")
    special_new = (FUTURE_DATE_2, "- Boticaria nº 17 (de 17) - Edición Especial + Libreta + Lápiz", "bot#17")
    pairs = match_by_key({regular_old, special_old}, {regular_new, special_new})
    assert sorted(pairs) == sorted([(regular_old, regular_new), (special_old, special_new)])


def test_match_by_key_prefers_same_date():
    # A same-date candidate wins over a more similar text on another date
    old_same_date = (FUTURE_DATE, "- Vol nº 1 - Especial", "v#1")
    old_other_date = (FUTURE_DATE_2, "- Vol nº 1 - Especial con extra", "v#1")
    new = (FUTURE_DATE, "- Vol nº 1 - Especial con extra", "v#1")
    assert match_by_key({old_same_date, old_other_date}, {new}) == [(old_same_date, new)]


def test_compute_changes_extra_edition_added():
    old = {"B": [[FUTURE_DATE, "- Boticaria nº 17", "bot#17"]]}
    new = {"B": [
        [FUTURE_DATE, "- Boticaria nº 17", "bot#17"],
        [FUTURE_DATE, "- Boticaria nº 17 - Edición Especial", "bot#17"],
    ]}
    changes = compute_changes(old, new)
    assert any("Edición Especial" in s for s in changes["entries_added"])
    assert changes["entries_removed"] == []


def test_is_legacy_state():
    assert is_legacy_state({"One Piece": [[FUTURE_DATE, "- One Piece vol 1"]]})
    assert not is_legacy_state({"One Piece": [[FUTURE_DATE, "- One Piece vol 1", "op#1"]]})
    assert not is_legacy_state({})


def test_carry_over_failed_months_keeps_old_entries_of_failed_months():
    from checker import carry_over_failed_months
    old = {"One Piece": [
        ["Martes, 2 de enero de 2099", "- One Piece nº 1", "op#1"],
        ["Febrero de 2099", "- One Piece nº 2", "op#2"],
        ["Lunes, 2 de marzo de 2099", "- One Piece nº 3", "op#3"],
    ]}
    new = {"One Piece": [["Lunes, 2 de marzo de 2099", "- One Piece nº 3", "op#3"]]}
    # January and February failed; March was fetched and no longer has nº 1/2
    merged = carry_over_failed_months(old, new, {(1, 2099), (2, 2099)})
    assert len(merged["One Piece"]) == 3
    assert compute_changes(old, merged) == NO_CHANGES


def test_carry_over_failed_months_does_not_touch_fetched_months():
    from checker import carry_over_failed_months
    old = {"One Piece": [["Lunes, 2 de marzo de 2099", "- One Piece nº 3", "op#3"]]}
    new = {"One Piece": []}
    assert carry_over_failed_months(old, new, {(1, 2099)}) == {"One Piece": []}
    assert carry_over_failed_months(old, new, set()) is new


def test_carry_over_failed_months_skips_unwatched_titles():
    from checker import carry_over_failed_months
    old = {"Naruto": [["Martes, 2 de enero de 2099", "- Naruto nº 1", "nar#1"]]}
    assert carry_over_failed_months(old, {"One Piece": []}, {(1, 2099)}) == {"One Piece": []}


def test_main_failed_month_not_reported_as_removed(monkeypatch):
    import checker
    from datetime import date as real_date

    class FakeDate(real_date):
        @classmethod
        def today(cls):
            return real_date(2099, 1, 1)

    old = {"One Piece": [["Martes, 2 de enero de 2099", "- One Piece nº 1", "op#1"]]}
    saved = {}
    monkeypatch.setattr(checker, "date", FakeDate)
    monkeypatch.setattr(checker, "load_watch_list", lambda: ["One Piece"])
    monkeypatch.setattr(checker, "load_state", lambda: old)
    monkeypatch.setattr(checker, "save_state", lambda s: saved.update(s))
    monkeypatch.setattr(checker, "fetch_calendar_entries", lambda url: (_ for _ in ()).throw(OSError("down")))
    sent = []
    monkeypatch.setattr(checker, "send_email", sent.append)
    checker.main()
    assert sent == []
    assert saved == old
