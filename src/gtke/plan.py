"""The plan runner (S1.5).

Desks 2 to 7 joined into one machine. It takes a PLAN (a small list of steps,
written as plain data) and runs it with S1.1 to S1.4:

    {"use": "shown", "places": 2,
     "steps": [
        {"id": "l25", "op": "lookup", "source": "SRC_f9068c4ee468", "sheet": "BUS01a", "row": "2025", "col": "London"},
        {"id": "l19", "op": "lookup", "source": "SRC_f9068c4ee468", "sheet": "BUS01a", "row": "2019", "col": "London"},
        {"id": "pct", "op": "ratio_percent", "args": ["l25", "l19"]}],
     "report": ["pct"]}

Today WE write plans by hand (for Train). Later the LLM writes them (desk 1, D3),
and this runner is the code that checks and runs them. So:
  - a bad plan is REFUSED with a clear message (PlanError), to send back to the
    LLM for one repair,
  - only operations on the list below may be used (the LLM cannot invent maths),
  - a [z] or empty cell stops the sums that need it; the result says
    "not supported" with the cells and the legend line as evidence.
"""

import os
from dataclasses import dataclass, field
from pathlib import Path

from gtke import ops
from gtke.layout import find_tables, parse_legend
from gtke.lookup import lookup
from gtke.tables import read_workbook

# Where the source files are. Default: <project>/data/sources. At code review, Zindi's
# fresh cases may live elsewhere: set GTKE_SOURCES=/path/to/sources to point there.
SOURCES = Path(os.environ.get("GTKE_SOURCES", Path(__file__).resolve().parents[2] / "data" / "sources"))

# The ONLY operations a plan may use: name -> (function, how many inputs).
OPERATIONS = {
    "difference": (ops.difference, 2),
    "percent_change": (ops.percent_change, 2),
    "ratio_percent": (ops.ratio_percent, 2),
    "share": (ops.share, 2),
    "points_difference": (ops.points_difference, 2),
    "divide": (ops.divide, 2),
    "total": (ops.total, None),          # any number of inputs
}
PICKS = ("largest", "smallest")          # choose the winner among labelled results


class PlanError(Exception):
    """The plan itself is wrong (unknown op, missing input...). Send back for repair."""


@dataclass
class Result:
    status: str = "ok"                                 # 'ok' or 'not supported'
    values: dict = field(default_factory=dict)         # step id -> Quantity (unrounded)
    winners: dict = field(default_factory=dict)        # step id -> winning label
    report: dict = field(default_factory=dict)         # step id -> rounded Decimal (ONLY rounding here)
    reasons: list = field(default_factory=list)        # why something was not supported
    evidence: list = field(default_factory=list)       # 'SOURCE_ID | locator | claim' lines


# ---- checking a plan BEFORE running it ------------------------------------------------

def check_plan(plan, sources=SOURCES):
    """Refuse a bad plan with ONE clear message. Nothing is read or calculated yet."""
    if plan.get("use") not in ("stored", "shown"):
        raise PlanError("plan 'use' must be 'stored' or 'shown' (read it from the question's Context)")
    seen = set()
    for i, step in enumerate(plan.get("steps", [])):
        sid, op = step.get("id"), step.get("op")
        where = f"step {i + 1} ({sid!r})"
        if not sid or sid in seen:
            raise PlanError(f"{where}: every step needs a new, unique id")
        if op == "lookup":
            for key in ("source", "sheet", "row", "col"):
                if key not in step:
                    raise PlanError(f"{where}: lookup needs {key!r}")
            if not list(Path(sources).glob(f"{step['source']}__*")):
                raise PlanError(f"{where}: no source file with id {step['source']!r}")
        elif op in OPERATIONS or op in PICKS:
            args = step.get("args")
            names = list(args.values()) if isinstance(args, dict) else (args or [])
            for a in names:
                if a not in seen:
                    raise PlanError(f"{where}: input {a!r} is not an earlier step id")
            _, n = OPERATIONS.get(op, (None, None))
            if n is not None and len(names) != n:
                raise PlanError(f"{where}: {op} needs exactly {n} inputs, got {len(names)}")
            if op in PICKS and not isinstance(args, dict):
                raise PlanError(f"{where}: {op} needs args as {{label: step id}}")
        else:
            allowed = ", ".join(["lookup", *OPERATIONS, *PICKS])
            raise PlanError(f"{where}: unknown operation {op!r}. Allowed: {allowed}")
        seen.add(sid)
    for r in plan.get("report", []):
        if r not in seen:
            raise PlanError(f"report: {r!r} is not a step id")


# ---- running it ------------------------------------------------------------------------

class _Books:
    """Open each workbook once, find each sheet's tables once."""

    def __init__(self, sources):
        self.sources, self.sheets, self.tables = Path(sources), {}, {}

    def get(self, source, sheet_name):
        key = (source, sheet_name)
        if key not in self.sheets:
            path = next(self.sources.glob(f"{source}__*"))
            sheet = read_workbook(path, only_sheet=sheet_name).get(sheet_name)
            if sheet is None:
                raise PlanError(f"{path.name.split('__', 1)[1]} has no sheet {sheet_name!r}")
            self.sheets[key], self.tables[key] = sheet, find_tables(sheet)
        return self.sheets[key], self.tables[key]


def _claim(found, use):
    shown = found.cell.text if found.cell is not None else ""
    unit = f" ({found.unit})" if found.unit else ""
    return f"{found.row_label}, {found.col_label}: {shown}{unit}"


def _legend_line(found):
    """The preamble cell that explains a code like [z]: evidence for 'not supported'."""
    code = found.cell.stored.strip().strip("[]")
    return next((c for c in found.table.preamble if code in parse_legend(c.text)), None)


def run_plan(plan, sources=SOURCES):
    check_plan(plan, sources)
    use, books, result = plan["use"], _Books(sources), Result()
    blocked = set()                              # step ids that could not be calculated
    lines = []                                   # (receipt, claim), in order, no repeats

    def add(receipt, claim):
        if all(r != receipt for r, _ in lines):
            lines.append((receipt, claim))

    for step in plan["steps"]:
        sid, op = step["id"], step["op"]
        if op == "lookup":
            sheet, tables = books.get(step["source"], step["sheet"])
            found = lookup(sheet, step["row"], step["col"], block=step.get("block"),
                           unit=step.get("unit"), has_row=step.get("has_row"), tables=tables)
            add(found.receipt, _claim(found, use))
            try:
                result.values[sid] = ops.from_found(found, step.get("use", use))
            except ops.NotANumber as e:
                blocked.add(sid)
                result.reasons.append(str(e))
                legend = _legend_line(found) if found.kind == "code" else None
                if legend is not None:
                    add(legend.receipt, legend.text.strip())
            continue

        args = step["args"]
        names = list(args.values()) if isinstance(args, dict) else args
        if any(a in blocked for a in names):
            blocked.add(sid)
            continue
        if op in PICKS:
            choose = max if op == "largest" else min
            label = choose(args, key=lambda k: result.values[args[k]].value)
            result.winners[sid] = label
            result.values[sid] = result.values[args[label]]
            continue
        func, _ = OPERATIONS[op]
        inputs = [result.values[a] for a in names]
        try:
            result.values[sid] = func(*inputs, **({"unit": step["unit"]} if op == "divide" and "unit" in step else {}))
        except ops.MathsError as e:
            blocked.add(sid)
            result.reasons.append(f"{sid}: {e}")

    places = plan.get("places", 2)
    for r in plan.get("report", []):
        if r in blocked:
            result.status = "not supported"
        else:
            result.report[r] = ops.round_final(result.values[r], places)   # the ONE rounding
    result.evidence = [f"{rc.source_id} | {rc.locator()} | {claim}" for rc, claim in lines]
    return result
