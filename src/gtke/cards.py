"""Settings cards (D2, Mode S): one hand-written card per family of files, made from its guide and the files.

A card says what each file is, what one row is, and what each column means, in plain words.
It never holds answers. Code checks every card against the real files before it is used.
"""

import json
import os
from pathlib import Path

from gtke.records import read_records

CARDS = Path(__file__).resolve().parent / "cards"
SOURCES = Path(os.environ.get("GTKE_SOURCES", Path(__file__).resolve().parents[2] / "data" / "sources"))


def load(family):
    return json.loads((CARDS / f"{family}.json").read_text(encoding="utf-8"))


def path_of(file, sources=SOURCES):
    """'DCC.json' -> data/sources/SRC_a9426f7d7b10__DCC.json (the only file with that original name)."""
    if file.startswith("SRC_") and (Path(sources) / file).exists():      # full name: file names repeat across packs
        return Path(sources) / file
    found = sorted(Path(sources).glob(f"SRC_*__{file}"))
    if len(found) != 1:
        raise FileNotFoundError(f"{len(found)} files called {file} in {sources}")
    return found[0]


def check(card, sources=SOURCES):
    """Every problem in the card, in plain words. An empty list means the card matches the files."""
    problems = []
    for file, info in card["files"].items():
        try:
            path = path_of(file, sources)
        except FileNotFoundError as e:
            problems.append(str(e))
            continue
        if not info.get("columns"):
            continue
        recs = read_records(path)[""]
        real = set(recs.columns)
        for col in info["columns"]:
            if col not in real:
                problems.append(f"{file}: the card describes '{col}', but the file has no such column")
        for col in sorted(real - set(info["columns"]) - {info.get("row_key"), "_id"}):
            problems.append(f"{file}: the file has '{col}', but the card does not describe it")
        if info.get("row_key") and info["row_key"] not in real:
            problems.append(f"{file}: row_key '{info['row_key']}' is not a column")
            
        for col, band in card.get("bands", {}).get(file, {}).items():
            have = {v for v, in recs.sql(f'SELECT DISTINCT "{col}" FROM rows')}
            for label in band["lower_edge"]:
                if label not in have:
                    problems.append(f"{file}: band '{label}' is not a value of {col}")
            
    for file, info in card["files"].items():
            for col in info.get("filter_columns", []):
                if col not in info.get("columns", {}):
                    problems.append(f"{file}: filter column '{col}' is not described on the card")
    for idea, where in card.get("same_idea_different_column", {}).items():
        for file, cols in where.items():
            for col in cols:
                if file not in card["files"] or col not in card["files"][file].get("columns", {}):
                    problems.append(f"same idea '{idea}': {file} / {col} is not described on the card")
                    
                    
    for name in card.get("documents", []):
        if not (Path(sources) / name).exists():
            problems.append(f"document {name} is not in {sources}")
    return problems


def describe(card):
    """The card as short plain lines, the way qwen will see it."""
    lines = [card["about"]]
    for file, info in card["files"].items():
        lines.append(f"\n{file} ({info['owner']}): one row is {info['one_row_is']}.")
        lines += [f"  {col}: {text}" for col, text in info.get("columns", {}).items()]
    return "\n".join(lines)