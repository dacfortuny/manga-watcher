import json
import os

from src.entry import State
from src.global_variables import STATE_FILE, WATCH_FILE


def load_watch_list(path: str = WATCH_FILE) -> list[str]:
    """
    Load the watch list from watch file.
    Args:
        path (str): Path to the watch file.
    Returns:
        list[str]: A list of manga titles to watch.
    """
    if not os.path.exists(path):
        raise FileNotFoundError(
            f"{path} not found (it must be in the same directory as checker.py)."
        )

    watch: list[str] = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            watch.append(line)

    if not watch:
        raise ValueError(f"{path} is empty (add at least one manga title).")

    return watch


def load_state() -> State:
    """
    Load the previous execution state from state file.
    Returns:
        State: The previous state, or an empty one on the first run.
    """
    if not os.path.exists(STATE_FILE):
        return {}
    with open(STATE_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def save_state(state: State):
    """
    Save the current execution state to state file.
    Args:
        state (State): The state to save.
    """
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)


def merge_states(total: State, part: State) -> State:
    """
    Merge two states, removing duplicated entries.
    Args:
        total (State): The state to merge into.
        part (State): The state to add.
    Returns:
        State: A new state with the titles and entries of both.
    """
    merged = {}
    all_titles = set(total.keys()) | set(part.keys())
    for t in all_titles:
        a = set(tuple(x) for x in total.get(t, []))
        b = set(tuple(x) for x in part.get(t, []))
        merged[t] = sorted([list(x) for x in (a | b)])
    return merged