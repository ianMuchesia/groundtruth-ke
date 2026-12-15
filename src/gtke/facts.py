"""Typed facts and the sentences code writes from them (plan D, 3 Dec). qwen never writes a number.

A TFact keeps WHAT was measured (metric, file, column, conditions in words) next to the value, so a number can
never be attached to the wrong words. render(fact) gives one plain sentence; evidence(fact) one evidence line.
"""

from dataclasses import dataclass, field

from gtke.compose import fmt


@dataclass
class TFact:
    metric: str                 # count, share, mean, max, min, range, distinct, duplicates, lookup, columns, group
    file: str
    column: str = ""
    where: str = ""             # the conditions in words, e.g. "Street is null"
    value: object = None
    source_id: str = ""
    rows: tuple = ()
    extra: dict = field(default_factory=dict)
    notes: list = field(default_factory=list)


def _cond_words(c):
    col, op = c["column"], c["op"]
    vals = c.get("values", [c.get("value", "")])
    shown = " or ".join(f"'{v}'" for v in vals)
    return {"one_of": f"{col} is {shown}", "not_one_of": f"{col} is not {shown}", "null": f"{col} is null (JSON null)",
            "empty": f"{col} is blank after trimming spaces", "not_empty": f"{col} is not blank",
            "equals": f"{col} = {shown}", "greater": f"{col} > {c.get('value')}", "less": f"{col} < {c.get('value')}", "at_most": f"{col} is at or below {c.get('value')}",
            "starts_with": f"{col} starts with '{c.get('value')}'", "contains": f"{col} contains {shown}"}.get(op, f"{col} {op} {shown}")


def where_words(conditions, screen=""):
    parts = ([f"the {screen} screen"] if screen else []) + [_cond_words(c) for c in conditions if not c.get("from_screen")]
    return " and ".join(parts)


def render(f):
    w = f" where {f.where}" if f.where else ""
    v, e = f.value, f.extra
    if f.metric == "count":
        return f"{f.file}: {fmt(v)} records{w}."
    if f.metric == "share":
        return (f"{f.file}: {fmt(e['part'])} of {fmt(e['whole'])} records ({fmt(v)}%){w}; "
                f"denominator: {e['whole_words']}.")
    if f.metric in ("mean", "max", "min"):
        name = {"mean": "mean", "max": "maximum", "min": "minimum"}[f.metric]
        keys = f" (reached by {e['key']} {', '.join(map(str, e['keys']))})" if e.get("keys") else ""
        used = f", over {fmt(e['n'])} records with a value" if e.get("n") is not None else ""
        return f"{f.file}: the {name} of {f.column}{w} is {fmt(v)}{used}{keys}."
    if f.metric == "range":
        return f"{f.file}: {f.column}{w} ranges from {fmt(e['lo'])} to {fmt(e['hi'])}."
    if f.metric == "distinct":
        return f"{f.file}: {fmt(v)} distinct non-null {f.column} values{w}."
    if f.metric == "duplicates":
        return (f"{f.file}: {fmt(v)} {f.column} values occur more than once, on {fmt(e['dup_rows'])} rows; "
                f"keeping one row per {f.column} would discard {fmt(e['discard'])} rows.")
    if f.metric == "lookup":
        cells = "; ".join(f"{k} = {'(null)' if x is None else x}" for k, x in e["cells"].items())
        return f"{f.file}: the record with {e['key']} {e['key_value']} has {cells}."
    if f.metric == "columns":
        return f"{f.file}: its columns are {', '.join(e['columns'])}."
    if f.metric == "split":
        parts = ", ".join(f"{k}: {fmt(n)}" for k, n in list(v.items())[:12])
        return f"{f.file}: records by {f.column}{w}: {parts} (total {fmt(sum(v.values()))})."
    if f.metric == "group":
        return f"{f.file}: {e['which']} records by {f.column}{w}: {' and '.join(v)}, {fmt(e['count'])} records each."
    return f"{f.file}: {f.metric} = {v}{w}."


def evidence(f):
    loc = [f.file]
    if f.column:
        loc.append(f"field {f.column}")
    if f.where:
        loc.append(f"filter {f.where}")
    if 0 < len(f.rows) <= 3:
        loc.append("row " + ", ".join(map(str, f.rows)))
    elif f.rows:
        loc.append(f"{len(f.rows):,} rows")
    return f"{f.source_id} | {', '.join(loc)} | {render(f).split(': ', 1)[-1]}"
