"""Step 0 of the path: which family (card) does a question belong to? Code only.

A Test row gives Source_IDs, e.g. ["SRC_a9426f7d7b10", "SRC_36c9e32d5795"]. Each card names its data files
(DCC.json ...) and its documents (full SRC names). Code turns every card into its set of SRC ids and picks the
card that shares the most ids with the question. No shared id -> None (no card: Mode E, later).
"""

import json
from pathlib import Path

from gtke import cards


def ids_of(card, sources=cards.SOURCES):
    """The SRC ids a card covers: its documents and its data files (files missing from sources are skipped)."""
    out = {name[:16] for name in card.get("documents", [])}
    for file in card.get("files", {}):
        try:
            out.add(cards.path_of(file, sources).name[:16])
        except FileNotFoundError:
            pass
    return out


def all_cards():
    return [cards.load(p.stem) for p in sorted(Path(cards.__file__).parent.joinpath("cards").glob("*.json"))]


def card_for(source_ids, card_list=None, sources=cards.SOURCES):
    """The card sharing the most SRC ids with the question, or None. source_ids: a list or its JSON text."""
    if isinstance(source_ids, str):
        source_ids = json.loads(source_ids)
    want = set(source_ids)
    best, best_n = None, 0
    for card in (card_list if card_list is not None else all_cards()):
        n = len(want & ids_of(card, sources))
        if n > best_n:
            best, best_n = card, n
    return best