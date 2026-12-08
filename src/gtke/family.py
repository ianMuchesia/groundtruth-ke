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

TABLES = (".csv", ".geojson", ".json")


_AUTO = {}


def auto_card(source_ids, sources=cards.SOURCES, max_distinct=2000):
    key = json.dumps(sorted(json.loads(source_ids) if isinstance(source_ids, str) else source_ids))
    if key not in _AUTO:                               # one card per set of sources: packs repeat across questions
        _AUTO[key] = _auto_card(json.loads(key), sources, max_distinct)
    return _AUTO[key]


def _auto_card(source_ids, sources=cards.SOURCES, max_distinct=2000):
    """Mode E (8 Dec): a card made from the question's own table files, for families without a hand card.
    Every column is described as '(from the file)'. Filter columns = text columns with at most max_distinct
    different values and short values (not IDs, not free text), so the finder makes few false matches.
    File keys are full SRC names, because original file names repeat across packs."""
    from gtke.records import read_records
    if isinstance(source_ids, str):
        source_ids = json.loads(source_ids)
    files = {}
    for sid in source_ids:
        found = sorted(Path(sources).glob(f"{sid}__*"))
        if not found or found[0].suffix.lower() not in TABLES:
            continue
        p = found[0]
        if p.suffix.lower() == ".json" and any(k in p.name.lower() for k in ("metadata", "catalogue", "manifest")):
            continue
        try:
            rec = read_records(p).get("")
        except Exception:
            continue
        if rec is None:
            continue
        cols = [c for c in rec.columns if c != "_id"]
        filters, keys = [], []
        for c in cols:
            try:
                n, longest = rec.sql(f'SELECT count(DISTINCT "{c}"), max(length(CAST("{c}" AS VARCHAR))) FROM rows')[0]
            except Exception:
                continue
            if n and n <= max_distinct and (longest or 0) <= 60:
                filters.append(c)
            if any(k in c.lower() for k in ("id", "code", "number", "ref", "_no", "key")):
                keys.append(c)
        files[p.name] = {"owner": "", "one_row_is": "one row of " + p.name[18:],
                         "columns": {c: "(from the file)" for c in cols}, "filter_columns": filters}
        if keys:
            files[p.name]["keys"] = keys
    if not files:
        return None
    return {"family": "auto:" + ",".join(sorted(files)), "files": files,
            "keys": {f: i.pop("keys") for f, i in files.items() if "keys" in i}}
