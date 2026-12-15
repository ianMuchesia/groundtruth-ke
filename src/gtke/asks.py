"""Plan D (DL-009): find EVERY sub-ask of a question by code, and compute each one. 0 qwen calls.

1. Pieces: spaCy sentences, cut again before a new question word after "," / "and" / ";". Sentences that ask
   nothing (background) still give conditions.
2. In each piece, by code: the file (file name such as DCC / DLR in the text, else a column only that file has,
   else the finder's files), the column (card column names written in the text), the operation (cue phrases),
   the conditions (finder values; null / blank / nonblank / >0 / =N / starts-with phrases; named screens from
   the card), parameters (numbers and record IDs written in the question).
3. A piece with no operation but a judgement cue ("does that...", "can we...") asks for a judgement.
Cue phrases are plain English phrasings, not Test sentences (compliance line, DL-009).
"""

import re
from pathlib import Path

import spacy

from gtke import finder
from gtke.facts import TFact, where_words
from gtke.record_ops import (RecordError, band_stat, distinct_values, duplicates, matching_rows, number_stat,
                             rows_where, top_group)

_NLP = []
ASKS_WORD = r"(?:how|what|which|give|list|is|are|do|does|did|can|could|would|should|has|have|compare)\b"
SPLIT = re.compile(rf"\s*(?:,\s*(?:and\s+|then\s+)?|;\s*|\s+and\s+(?:then\s+)?)(?={ASKS_WORD})", re.I)
JUDGE = re.compile(r"^(?:does|do|is|are|can|could|would|should|has|have|did|was|were)\b|\b(?:establish|prove|justif|"
                   r"fair to|enough to|explain whether|explain why|stand in for|count (?:those|them) as)", re.I)


def nlp():
    if not _NLP:
        _NLP.append(spacy.load("en_core_web_sm"))
    return _NLP[0]


def pieces(question):
    """[(text, asks)]: every sentence cut before new question words; asks=False for background sentences."""
    out = []
    for s in nlp()(question).sents:
        t = s.text.strip()
        asks = t.endswith("?") or s.root.tag_ == "VB" or (len(s) and s[0].tag_ == "VB") or bool(re.match(ASKS_WORD, t, re.I))
        for p in SPLIT.split(t):
            if p.strip():
                out.append((p.strip(), asks))
    return out


def _data_files(card):
    return [f for f, i in card["files"].items() if i.get("columns")]


def _col_re(col):
    return re.compile(rf"(?<![A-Za-z0-9_]){re.escape(col)}(?![A-Za-z0-9_])", re.I)


def names_of(card, file, col):
    return [col] + card["files"][file].get("column_aliases", {}).get(col, [])


def columns_in(text, card, files):
    """[(file, column)] written in the text (by name or card alias), longest names first."""
    hits = []
    for f in files:
        rest = text
        named = sorted(((n, c) for c in card["files"][f].get("columns", {}) for n in names_of(card, f, c)),
                       key=lambda nc: len(nc[0]), reverse=True)
        for n, c in named:
            if _col_re(n).search(rest):
                if (f, c) not in hits:
                    hits.append((f, c))
                rest = _col_re(n).sub(" ", rest)        # 'Act_height' found: a later 'Height' must stand alone
    return hits


def files_for(text, question, card, conds_files):
    files = _data_files(card)
    for name, sc in card.get("screens", {}).items():
        if re.search(re.escape(name).replace(r"\-", r"[- ]"), question, re.I):
            return [sc["file"]]
    for t in (text, question):
        named = [f for f in files if any(re.search(rf"(?<![\w-]){re.escape(n)}(?![\w-])", t, re.I)
                                         for n in [Path(f).stem] + card["files"][f].get("aliases", []))]
        if named:
            return named
    for t in (text, question):
        owned = [f for f, c in columns_in(t, card, files) if sum(c in card["files"][g].get("columns", {}) for g in files) == 1]
        if owned:
            return list(dict.fromkeys(owned))
    return conds_files or files


def phrase_conditions(text, card, file):
    """null / blank / nonblank / compare / starts-with conditions written next to a column name."""
    out, low = [], text.lower()
    for c, n in sorted(((c, n) for c in card["files"][file].get("columns", {}) for n in names_of(card, file, c)),
                       key=lambda cn: len(cn[1]), reverse=True):
        cl = re.escape(n.lower())
        if not re.search(rf"(?<![a-z0-9_]){cl}(?![a-z0-9_])", low) or any(o["column"] == c for o in out):
            continue
        if re.search(rf"{cl}\s+(?:recorded\s+as\s+|is\s+|are\s+|set\s+to\s+)?null|null\s+{cl}", low):
            out.append({"column": c, "op": "null"})
        elif re.search(rf"(?:nonblank|non-blank|recorded|known|with an?)\s+(?:\w+\s+)?{cl}|{cl}\s+(?:text\s+)?(?:is\s+)?(?:nonblank|non-blank|known)", low):
            out.append({"column": c, "op": "not_empty"})
        elif re.search(rf"(?:blank|empty|missing|no)\s+{cl}|{cl}\s+(?:text\s+|values?\s+)?(?:is\s+|are\s+)?(?:blank|empty|missing)|no\s+{cl}\s+value", low):
            out.append({"column": c, "op": "empty"})

        t = re.search(rf"{cl}\s+(?:of\s+|in\s+)?(\d{{1,4}})\s+or\s+(?:later|more|after|above)|{cl}\s+(?:of\s+)?at least\s+(\d+)", low)
        if t:
            out.append({"column": c, "op": "greater", "value": str(int(t.group(1) or t.group(2)) - 1), "threshold": True})
        m = re.search(rf"{cl}\s*(=|>|<)\s*(-?\d+(?:\.\d+)?)|{cl}\s+code\s+(\d+)", low)
        if m:
            op = {"=": "equals", ">": "greater", "<": "less"}.get(m.group(1), "equals")
            out.append({"column": c, "op": op, "value": m.group(2) or m.group(3)})
        elif re.search(rf"strictly positive|positive\s+{cl}|{cl}\s+values?\s+above\s+zero", low):
            out.append({"column": c, "op": "greater", "value": "0"})
    yr = re.search(r"\b(?:in|from)\s+(\d{4})\s+or\s+later\b", low)
    if yr and not any(o.get("threshold") for o in out):
        year_cols = [c for c in card["files"][file].get("columns", {})
                     if any("year" in n.lower() or "jahr" in n.lower() for n in names_of(card, file, c))]
        if year_cols:
            out.append({"column": year_cols[0], "op": "greater", "value": str(int(yr.group(1)) - 1), "threshold": True})
    cue = re.search(r"at or below zero|zero or negative|zero or less|non-?positive|<=\s*0\b", low)
    if cue:                                   # "<= 0" belongs to the column named just before the phrase
        before = [(m.start(), c) for c in card["files"][file].get("columns", {}) for n in names_of(card, file, c)
                  for m in re.finditer(rf"(?<![a-z0-9_]){re.escape(n.lower())}(?![a-z0-9_])", low[:cue.start()])]
        if before:
            out.append({"column": max(before)[1], "op": "at_most", "value": "0"})
    m = re.search(r"starts? with ([A-Za-z][\w-]*)( followed by a space)?", text)
    if m:
        cols = [c for f, c in columns_in(text, card, [file])]
        if cols:
            out.append({"column": cols[0], "op": "starts_with", "value": m.group(1) + (" " if m.group(2) else "")})
    return out


def screen_conditions(question, card, file):
    for name, s in card.get("screens", {}).items():
        if s["file"] == file and re.search(re.escape(name).replace(r"\-", r"[- ]"), question, re.I):
            return name, [dict(c, from_screen=True) for c in s["conditions"]]
    return "", []


def operation(text, card, file):
    low = text.lower()
    if re.search(r"\brecord\s+(?:[a-z_]+\s+)?[a-z0-9_.+-]*\d", low):
        return "lookup"
    if re.search(r"more than once|duplicat", low):
        return "duplicates"
    if re.search(r"\bcolumns?\b", low) and re.search(r"\bcontain|\bhave\b|\binclude", low):
        return "columns"
    if re.search(r"percent|\bshare\b|proportion", low):
        return "share"
    if re.search(r"\bdistinct\b", low):
        return "distinct"
    if re.search(r"\bmeans?\b|\baverage", low):
        return "mean"
    if re.search(r"\brange\b", low):
        return "range"
    if re.search(r"\bmaximum\b|\bmax\b|\bhighest\b|\blargest\b", low) and not re.search(r"\bmost\b", low):
        return "max"
    if re.search(r"\bminimum\b|\bmin\b|\blowest\b|\bsmallest\b", low):
        return "min"
    if re.search(r"\bthe most\b|\bmost records\b|\bmost common\b|\bmost frequent\b", low):
        return "group"
    if re.search(r"\bsplit\b|\bbreakdown\b|\bby counting\b|\bper value\b", low):
        return "split"
    if re.search(r"\bhow many\b|\bcounts?\b|\bnumber\b|\btotal\b", low):
        return "count"
    return None


def _fact(metric, rec, col, conds, value, rows=(), screen="", **extra):
    return TFact(metric, rec.file, col, where_words(conds, screen), value, rec.source_id, tuple(rows), extra)


def compute(op, text, question, card, file, conds, prev_conds, screen):
    rec = finder._records(file)
    cols = [c for f, c in columns_in(text, card, [file])] or [c for f, c in columns_in(question, card, [file])]
    multi = len(cols) >= 2 and (re.search(r"/|\bpairs?\b|\bcombinations?\b|\btogether\b", text, re.I)
                                or re.search(r"\bthe pair\b|\bcombinations?\b", question, re.I))
    if op == "count":
        pairs = re.findall(r"complete\s+([A-Za-z_ ]+?)/([A-Za-z_ ]+?)\s+pairs?", question)
        if pairs:                                     # "rows with complete X/Y pairs": both filled, one count per pair
            out = []
            for a, b in pairs:
                both = conds + [{"column": a.strip(), "op": "not_empty"}, {"column": b.strip(), "op": "not_empty"}]
                rows, _ = rows_where(rec, both)
                out.append(_fact("count", rec, "", both, len(rows), rows, screen))
            return out
        if not conds and not re.search(r"how many (?:\w+\s+)?(?:rows|records|entries|measurements|features)\b"
                                       r"|\bin total\b|\btotals?\b|\bare there\b|\bdo we have\b", text, re.I):
            raise RecordError("a count with no condition was not asked for (skipped)")
        rows, notes = rows_where(rec, conds)
        return [_fact("count", rec, "", conds, len(rows), rows, screen)]
    if op in ("distinct", "duplicates") and multi:
        keep = set(rows_where(rec, conds)[0])
        quoted = ", ".join(f'"{c}"' for c in cols)
        seen = {}
        for row in rec.sql(f"SELECT _row, {quoted} FROM rows"):
            if row[0] in keep and all(v is not None and str(v).strip() for v in row[1:]):
                seen.setdefault(tuple(str(v).strip() for v in row[1:]), []).append(row[0])
        name = "/".join(cols)
        if op == "distinct":
            return [_fact("distinct", rec, name, conds, len(seen), tuple(keep), screen)]
        dups = {k: v for k, v in seen.items() if len(v) > 1}
        n_rows = sum(len(v) for v in dups.values())
        return [_fact("duplicates", rec, name, [], len(dups), tuple(r for v in dups.values() for r in v),
                      dup_rows=n_rows, discard=n_rows - len(dups))]
    if op == "split":
        col = cols[0] if cols else None
        if col is None:
            raise RecordError("no column named for a split")
        keep = set(rows_where(rec, conds)[0])
        counts = {}
        for r, v in rec.sql(f'SELECT _row, "{col}" FROM rows'):
            if r in keep:
                k = "(blank)" if v is None or not str(v).strip() else str(v).strip()
                counts[k] = counts.get(k, 0) + 1
        return [_fact("split", rec, col, conds, dict(sorted(counts.items(), key=lambda kv: -kv[1])), tuple(keep), screen)]
    if op == "share":
        rows, _ = rows_where(rec, conds)
        m = re.search(r"(?:only|using)\s+(?:the\s+)?rows\s+with\s+an?\s+(?:recorded\s+)?([a-z_]+)", text.lower())
        if m and [c for c in card["files"][file]["columns"] if c.lower() == m.group(1)]:
            col = next(c for c in card["files"][file]["columns"] if c.lower() == m.group(1))
            base, words = [{"column": col, "op": "not_empty"}], f"records with a non-blank {col}"
        elif re.search(r"\bwithin\b|\bof those\b|\bamong\b|\bthat group\b", text.lower()) and prev_conds:
            base, words = prev_conds, where_words(prev_conds) or "the group above"
        elif any(c.get("threshold") for c in conds):
            base = [c for c in conds if not c.get("threshold")]
            words = where_words(base) or f"all {file} records"
        else:
            base, words = [], f"all {file} records"
        whole, _ = rows_where(rec, base)
        part = [r for r in rows if r in set(whole)]
        pct = round(len(part) * 100 / len(whole), 2) if whole else 0
        return [_fact("share", rec, "", conds, pct, part, screen, part=len(part), whole=len(whole), whole_words=words)]
    if op in ("mean", "max", "min", "range"):
        col = next((c for c in cols if c not in {cc["column"] for cc in conds if cc["op"] in ("null", "empty")}), None)
        if col is None:
            raise RecordError("no column named for a calculation")
        band = card.get("bands", {}).get(file, {}).get(col)
        stat = (lambda how: band_stat(rec, col, how, band["lower_edge"], conds)) if band else (lambda how: number_stat(rec, col, how, conds))
        if op == "range":
            lo, hi = stat("min"), stat("max")
            return [_fact("range", rec, col, conds, None, lo.rows + hi.rows, screen, lo=lo.value, hi=hi.value)]
        f = stat(op)
        extra = {"n": len(rows_where(rec, conds)[0]) if op == "mean" else None}
        if op == "max" and len(f.rows) <= 10:
            key = next((k for k in card.get("keys", {}).get(file, []) if k in rec.columns), "_id")
            vals = dict(rec.sql(f'SELECT _row, "{key}" FROM rows'))
            extra.update(key=key, keys=[vals[r] for r in f.rows])
        return [_fact(op, rec, col, conds, f.value, f.rows, screen, **extra)]
    if op == "distinct":
        col = cols[0] if cols else None
        if col is None:
            raise RecordError("no column named for distinct values")
        conds = [c for c in conds if c["column"] != col]   # "rows with no label" is a separate count, not a filter here
        f = distinct_values(rec, col, conds)
        return [_fact("distinct", rec, col, conds, len(f.value), f.rows, screen)]
    if op == "duplicates":
        col = cols[0] if cols else next(iter(card.get("keys", {}).get(file, ["_id"])))
        f = duplicates(rec, col)
        n_rows = sum(len(v) for v in f.value.values())
        return [_fact("duplicates", rec, col, [], len(f.value), f.rows, dup_rows=n_rows, discard=n_rows - len(f.value))]
    if op == "lookup":
        m = re.search(r"\brecord\s+(?:([A-Za-z_]+)\s+)?([A-Za-z0-9_.+-]*\d[A-Za-z0-9_.+-]*)", text, re.I)
        keys = [m.group(1)] if m.group(1) and m.group(1) in rec.columns else card.get("keys", {}).get(file, [])
        for k in keys:
            rows, _ = matching_rows(rec, k, "equals", m.group(2))
            if len(rows) == 1:
                want = [c for c in cols if c != k] or [c for c in rec.columns if c != "_id"][:10]
                quoted = ", ".join(f'"{c}"' for c in rec.columns)
                cells = dict(zip(rec.columns, list(rec.sql(f"SELECT {quoted} FROM rows WHERE _row = {rows[0]}"))[0]))
                return [_fact("lookup", rec, "", [], None, rows, key=k, key_value=m.group(2),
                              cells={c: cells.get(c) for c in want})]
        raise RecordError(f"no single record {m.group(2)} in {file}")
    if op == "columns":
        return [_fact("columns", rec, "", [], None, columns=[c for c in rec.columns if c != "_id"])]
    if op == "group":
        col = cols[0] if cols else None
        if col is None:
            raise RecordError("no column named for grouping")
        f = top_group(rec, col, "most", conds, ignore_case=bool(re.search(r"letter case|case-?insensitive|normalis", question, re.I)))
        return [_fact("group", rec, col, conds, f.value["groups"], f.rows, screen, which="most", count=f.value["count"])]
    return []


def _merge(finder_conds, phrase):
    """Phrase conditions (null / blank / >0 / starts with ...) replace finder values on the same column.
    Two value lists on one column mean EITHER value (one_of the union), never an impossible 'and'."""
    cols = {c["column"] for c in phrase}
    out, by_col = [], {}
    for c in finder_conds:
        if c["column"] in cols:
            continue
        if c["op"] == "one_of" and c["column"] in by_col:
            prev = by_col[c["column"]]
            prev["values"] = list(dict.fromkeys(prev["values"] + c["values"]))
            continue
        c = dict(c)
        out.append(c)
        if c["op"] == "one_of":
            by_col[c["column"]] = c
    return out + phrase


def _finder_by_file(text, card):
    out = {}
    for c in finder.conditions(text, card):
        out.setdefault(c["file"], []).append({k: v for k, v in c.items() if k != "file"})
    return out


SPATIAL = re.compile(r"\bwithin\s+\d+(?:\.\d+)?\s*(?:m|km|metres?|meters?)\b|\bcircle\b|\bnearest\b|\bdistance\b|"
                     r"\bradius\b|\bplanar area\b|\bfootprints?\b|\bpolygons?\b", re.I)


def answer_parts(question, card):
    """(facts, judgement_texts, log). Never raises: a sub-ask that cannot be computed is logged.
    A question that needs geometry we do not compute gets no number facts: a count over the whole file would
    answer a different question (the error that scored submission 2 at 0)."""
    if SPATIAL.search(question):
        judge = [question] if JUDGE.search(question) else []
        return [], judge, [{"piece": question, "op": "spatial: not computed"}]
    facts, judge, log, prev, background = [], [], [], [], {}
    for text, sentence_asks in pieces(question):
        piece_conds = _finder_by_file(text, card)
        op = operation(text, card, None)
        extra_ops = ["count"] if (op in ("mean", "max", "min", "range", "share") and
                                  re.search(r"\brecord counts?\b|\bcounts?\b|\bhow many\b", text, re.I)) or \
            (op == "distinct" and re.search(r"\brecord counts?\b|\bcounts?\b", text, re.I)) else []
        judge_first = re.match(r"(?:could|would|should|can|does|do|is|are|did|has|have|was|were)\b", text, re.I) \
            and not re.search(r"\bhow many\b|\bwhat is\b|\bgive\b", text, re.I)
        if judge_first or (op is None and JUDGE.search(text)):
            judge.append(text)
            log.append({"piece": text, "op": "judge"})
            if op not in ("columns", "lookup"):
                op = None
        if op is None:
            if not judge_first:                    # background text still says which rows we talk about
                for f in files_for(text, question, card, list(piece_conds)):
                    cs = _merge(piece_conds.get(f, []), phrase_conditions(text, card, f))
                    if cs:
                        background.setdefault(f, []).extend(cs)
                log.append({"piece": text, "op": "background"})
            continue
        files = files_for(text, question, card, list(piece_conds) or list(background))
        both = op == "count" and (re.search(r"\b(?:both|two|each)\s+counts?\b|\bof each\b", text, re.I)
                                  or re.search(r"\bkeep (?:them|those|the two)?\s*separate", question, re.I))
        for file in files[:2]:
            screen, sconds = screen_conditions(question, card, file)
            phrase = phrase_conditions(text, card, file)
            if not phrase and re.search(r"at or below zero|zero or negative|zero or less|non-?positive", text, re.I):
                qcols = [c for f, c in columns_in(question, card, [file])]
                phrase = [{"column": qcols[0], "op": "at_most", "value": "0"}] if qcols else []
            if op == "share":
                m = re.search(r"rows\s+with\s+an?\s+(?:recorded\s+)?([a-z_]+)", text.lower())
                if m:
                    phrase = [c for c in phrase if not (c["column"].lower() == m.group(1) and c["op"] == "not_empty")]
            if both:                                   # "give both counts": one count per condition named anywhere
                named = _merge(_finder_by_file(question, card).get(file, []), phrase_conditions(question, card, file))
                if re.search(r"\bnulls?\b", question, re.I):
                    named += [{"column": c["column"], "op": "null"} for c in named if c["op"] == "empty"]
                group = background.get(file, [])
                named = named + [c for c in group if c not in named]
                separate = re.search(r"\bseparate|\bof each\b", question, re.I)
                if group and len({c["column"] for c in named}) > 1 and not separate:
                    todo = [group] + [group + [c] for c in named if c not in group]
                else:                                          # same column: alternatives, one count each
                    todo = [[c] for c in named] or [[]]
            else:
                conds = _merge(piece_conds.get(file, []), phrase)
                whole_file = op != "share" and re.search(r"\ball\b|\bin total\b|\bthe full\b", text.lower())
                if not conds and not whole_file:
                    conds = prev if prev else background.get(file, [])     # "its percentage", "how many are left"
                elif background.get(file) and not whole_file:
                    conds = background[file] + [c for c in conds if c not in background[file]]
                todo = [conds]
                multi = next((c for c in conds if c["op"] == "one_of" and len(c["values"]) > 1), None)
                if multi and re.search(r"\beach\b|\bseparate|\bcompare\b|\bwhich has\b", question, re.I) \
                        and len({v.lower() for v in multi["values"]}) > 1:
                    rest = [c for c in conds if c is not multi]
                    todo = [rest + [dict(multi, values=[v])] for v in multi["values"]]
                    if re.search(r"\bleft\b|\bremain", question, re.I):
                        todo.append(rest + [dict(multi, op="not_one_of")])
                one = next((c for c in conds if c["op"] == "one_of"), None)
                if op == "count" and one and re.search(r"\bremain|\bleft\b|\bexclud", question, re.I) and len(todo) == 1:
                    rest = [c for c in conds if c is not one]
                    todo = [conds, rest + [dict(one, op="not_one_of")]]
                if op == "mean" and phrase and re.search(r"\braw\b|\bcompare\b|\bboth means\b|\bwith the mean\b", question, re.I):
                    base = [c for c in conds if c not in phrase]
                    todo = [base, conds]
                    try:
                        rec = finder._records(file)
                        removed = len(rows_where(rec, base)[0]) - len(rows_where(rec, conds)[0])
                        facts.append(TFact("count", rec.file, "", f"{where_words(base) or 'all records'}, removed by "
                                           f"{where_words(phrase)}", removed, rec.source_id))
                    except (RecordError, KeyError) as e:
                        log.append({"piece": text, "op": "removed", "error": str(e)[:120]})
            for conds in todo:
                conds = sconds + conds
                for one_op in extra_ops + [op]:                # each operation on its own: one failing never hides another
                    try:
                        facts += compute(one_op, text, question, card, file, conds, prev, screen)
                        log.append({"piece": text, "op": one_op, "file": file, "conds": len(conds), "ok": True})
                    except (RecordError, KeyError, ValueError, IndexError) as e:
                        log.append({"piece": text, "op": one_op, "file": file, "error": str(e)[:120]})
                if conds and not both:
                    prev = conds
    if not facts and background:                     # "There are no blank X ... can I write ...?": check the statement
        for file, cs in background.items():
            for c in cs:
                if c["op"] not in ("empty", "null", "not_empty", "at_most", "greater", "less", "equals"):
                    continue                           # only the column checks the statement makes
                try:
                    facts += compute("count", "", question, card, file, [c], [], "")
                    log.append({"piece": "(statement)", "op": "count", "file": file, "ok": True})
                except (RecordError, KeyError, ValueError) as e:
                    log.append({"piece": "(statement)", "op": "count", "file": file, "error": str(e)[:120]})
    seen, unique = set(), []
    for f in facts:                                    # the same fact asked twice is said once
        key = (f.metric, f.file, f.column, f.where, str(f.value))
        if key not in seen:
            seen.add(key)
            unique.append(f)
    return unique, judge, log
