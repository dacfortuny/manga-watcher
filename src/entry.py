from typing import NamedTuple


class Entry(NamedTuple):
    """
    A release listed in the calendar. Being a tuple, it is hashable and is
    saved to the state file as a plain JSON list [date, item, key].
    """

    # 'Martes, 1 de diciembre de 2026', or 'Diciembre de 2026' when only the
    # month is known
    date: str
    # '- One Piece nº 120 (de 120 y abierta) / Eiichiro Oda'
    item: str
    # Stable identifier that survives text changes, e.g. 'op1#120' (see
    # src.scrapping.release_key). Empty if the release has none.
    key: str


# Watched title -> its entries, as saved to the state file
State = dict[str, list[list[str]]]
