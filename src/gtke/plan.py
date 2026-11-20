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

Two kinds of reading step:
  - "lookup": one cell of a spreadsheet table (S1.1 to S1.4).
  - record steps: count, count_where, count_by_group, duplicates, set_difference,
    value, earliest, latest, date_difference on CSV / GeoJSON / GeoPackage rows.
    A count can feed the sums, e.g. share(count_where, count) = percent of records.
  - map steps (S2): area, count_inside, count_within, distance. Each must name the
    measuring grid ("grid": "EPSG:27700"); a CSV with WKT must also name its own grid.

"""

import os
from dataclasses import dataclass, field
from pathlib import Path

from decimal import Decimal

from gtke import geo, ops, record_ops
from gtke.layout import find_tables, parse_legend
from gtke.lookup import lookup
from gtke.records import read_records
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

# Record steps: name -> the fields the step must have ("layer" is optional, for GeoPackages).
RECORD_OPS = {
    "count": ("source",),
    "count_where": ("source", "column", "operator"),
    "count_by_group": ("source", "column"),
    "duplicates": ("source", "column"),
    "set_difference": ("source", "column", "other_source", "other_column"),
    "value": ("source", "column", "key_column", "key"),
    "earliest": ("source", "column"),
    "latest": ("source", "column"),
    "date_difference": ("source", "key_column", "key", "from_column", "to_column"),
}
# Map steps (S2): name -> required fields. Optional: layer / zone_layer / target_layer / other_layer,
# wkt_column + source_crs for a CSV with a WKT column, unit ("m2" or "ha") for area.
GEO_OPS = {
    "area": ("source", "key_field", "key", "grid"),
    "count_inside": ("source", "zone_source", "key_field", "key", "grid"),
    "count_within": ("source", "target_source", "key_field", "key", "metres", "grid"),
    "distance": ("source", "key_field", "key", "other_source", "other_key_field", "other_key", "grid"),
}
ALL_OPS = ["lookup", *RECORD_OPS, *GEO_OPS, *OPERATIONS, *PICKS]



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
    facts: dict = field(default_factory=dict)          # step id -> record Fact(s), for the answer writer


# ---- checking a plan BEFORE running it ------------------------------------------------

def check_plan(plan, sources=SOURCES):
    """Refuse a bad plan with ONE clear message. Nothing is read or calculated yet."""
    # Shapes first: a model can send anything, and a crash (TypeError) cannot be
    # sent back for repair. Every wrong shape must become ONE clear PlanError.
    if not isinstance(plan, dict):
        raise PlanError("the plan must be a JSON object with 'use', 'steps' and 'report'")
    if plan.get("use") not in ("stored", "shown"):
        raise PlanError("plan 'use' must be 'stored' or 'shown' (read it from the question's Context)")
    steps, report = plan.get("steps", []), plan.get("report", [])
    if not isinstance(steps, list) or not all(isinstance(s, dict) for s in steps):
        raise PlanError("'steps' must be a list of objects")
    if not isinstance(report, list) or not all(isinstance(r, str) for r in report):
        raise PlanError("'report' must be a list of step ids (strings)")
    seen = set()
    for i, step in enumerate(steps):
        sid, op = step.get("id"), step.get("op")
        where = f"step {i + 1} ({sid!r})"
        if not isinstance(sid, str) or not sid or sid in seen:
            raise PlanError(f"{where}: every step needs a new, unique id (a string)")
        if op == "lookup":
            for key in ("source", "sheet", "row", "col"):
                if key not in step:
                    raise PlanError(f"{where}: lookup needs {key!r}")
                if not isinstance(step[key], (str, int)) or isinstance(step[key], bool):
                    raise PlanError(f"{where}: lookup {key!r} must be text, e.g. \"2019\" or \"London\"")
            if not list(Path(sources).glob(f"{step['source']}__*")):
                raise PlanError(f"{where}: no source file with id {step['source']!r}")
        elif op in RECORD_OPS or op in GEO_OPS:
            for key in (RECORD_OPS.get(op) or GEO_OPS[op]):
                if key not in step:
                    raise PlanError(f"{where}: {op} needs {key!r} "
                                    f"(it needs: {', '.join(RECORD_OPS.get(op) or GEO_OPS[op])})")

                if not isinstance(step[key], (str, int)) or isinstance(step[key], bool):
                    raise PlanError(f"{where}: {op} {key!r} must be text")
            if op == "count_where" and step["operator"] not in record_ops.OPERATORS:
                raise PlanError(f"{where}: unknown operator {step['operator']!r}. "
                                f"Allowed: {', '.join(record_ops.OPERATORS)}")
            for key in ("source", "other_source", "zone_source", "target_source"):
                if key in step and not list(Path(sources).glob(f"{step[key]}__*")):
                    raise PlanError(f"{where}: no source file with id {step[key]!r}")
        elif op in OPERATIONS or op in PICKS:
            args = step.get("args")
            if op in PICKS:
                if not isinstance(args, dict) or not args:
                    raise PlanError(f"{where}: {op} needs args as {{label: step id}}, "
                                    'e.g. {"London": "london_pct", "Wales": "wales_pct"}')
                names = list(args.values())
            else:
                if not isinstance(args, list):
                    raise PlanError(f"{where}: {op} needs args as a list of earlier step ids, e.g. [\"a\", \"b\"]")
                names = args
            if not all(isinstance(a, str) for a in names):
                raise PlanError(f"{where}: each input must be a step id (a string), "
                                f"e.g. [\"a\", \"b\"], not {names!r}"[:300])
            for a in names:
                if a not in seen:
                    raise PlanError(f"{where}: input {a!r} is not an earlier step id")
            _, n = OPERATIONS.get(op, (None, None))
            if n is not None and len(names) != n:
                raise PlanError(f"{where}: {op} needs exactly {n} inputs, got {len(names)}")
        else:
            allowed = ", ".join(ALL_OPS)
            raise PlanError(f"{where}: unknown operation {op!r}. Allowed: {allowed}")
        seen.add(sid)
    for r in report:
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
    
    
    def geo(self, source, layer="", wkt_column="", source_crs=""):
        """A map layer, read once per run. A CSV needs its WKT column and its grid."""
        key = ("geo", source, wkt_column, source_crs)
        if key not in self.sheets:
            path = next(self.sources.glob(f"{source}__*"))
            if path.suffix.lower() == ".csv":
                if not wkt_column:
                    raise PlanError(f"{source} is a CSV: say which column holds the shapes (wkt_column)")
                self.sheets[key] = {"": geo.read_wkt_csv(self.records(source), wkt_column, source_crs)}
            else:
                self.sheets[key] = geo.read_geo(path)
        layers = self.sheets[key]
        if layer not in layers:
            if layer == "" and len(layers) == 1:
                return next(iter(layers.values()))
            raise PlanError(f"{source}: choose a layer: {', '.join(l for l in layers if l)}")
        return layers[layer]



    def records(self, source, layer=""):
        """CSV / GeoJSON / GeoPackage rows, read once per run."""
        key = ("records", source)
        if key not in self.sheets:
            self.sheets[key] = read_records(next(self.sources.glob(f"{source}__*")))
        layers = self.sheets[key]
        if layer not in layers:
            if layer == "" and len(layers) == 1:
                return next(iter(layers.values()))
            raise PlanError(f"{source}: choose a layer: {', '.join(l for l in layers if l)}")
        return layers[layer]


def _claim(found, use):
    shown = found.cell.text if found.cell is not None else ""
    unit = f" ({found.unit})" if found.unit else ""
    return f"{found.row_label}, {found.col_label}: {shown}{unit}"


def _legend_line(found):
    """The preamble cell that explains a code like [z]: evidence for 'not supported'."""
    code = found.cell.stored.strip().strip("[]")
    return next((c for c in found.table.preamble if code in parse_legend(c.text)), None)


def _fact_claim(op, step, fact):
    v = fact.value
    if op in ("count", "count_where"):
        return f"{v:,} records" + (f" where {fact.where}" if fact.where else "")
    if op == "count_by_group":
        shown = ", ".join(f"{k}: {n:,}" for k, n in list(v.items())[:6])
        return f"{step['column']} counts: {shown}" + (" ..." if len(v) > 6 else "")
    if op == "duplicates":
        return f"no duplicate {step['column']} values" if not v else f"{len(v):,} {step['column']} values appear more than once"
    if op == "set_difference":
        return f"{len(v):,} {fact.columns[0]} values {fact.where}" if v else f"every {fact.columns[0]} value is also in the other file"
    if op == "value":
        return f"{fact.columns[-1]} = {v}"
    if op in ("earliest", "latest"):
        return f"{op} {fact.columns[0]}: {v.isoformat()}"
    if op == "date_difference":
        return f"{v['from'].isoformat()} to {v['to'].isoformat()}: {v['days']} days"
    return str(v)


def _run_record_step(step, books):
    """One record step -> list of Facts (two for set_difference)."""
    op = step["op"]
    rec = books.records(step["source"], step.get("layer", ""))
    try:
        if op == "count":
            return [record_ops.count(rec)]
        if op == "count_where":
            return [record_ops.count_where(rec, step["column"], step["operator"], step.get("value", ""))]
        if op == "count_by_group":
            return [record_ops.count_by_group(rec, step["column"])]
        if op == "duplicates":
            return [record_ops.duplicates(rec, step["column"])]
        if op == "set_difference":
            other = books.records(step["other_source"], step.get("other_layer", ""))
            return list(record_ops.set_difference(rec, step["column"], other, step["other_column"]))
        if op == "value":
            return [record_ops.value(rec, step["column"], step["key_column"], step["key"])]
        if op in ("earliest", "latest"):
            return [record_ops.earliest_latest(rec, step["column"], "min" if op == "earliest" else "max")]
        if op == "date_difference":
            return [record_ops.date_difference(rec, step["key_column"], step["key"],
                                               step["from_column"], step["to_column"])]
    except record_ops.RecordError as e:
        if "has no column" in str(e) or "unknown operator" in str(e):
            raise PlanError(f"step {step['id']!r}: {e}")        # the plan is wrong: send back for repair
        raise
    
    
def _run_geo_step(step, books):
    """One map step -> (Fact, Quantity for the sums, claim text)."""
    op, grid = step["op"], step["grid"]
    main = books.geo(step["source"], step.get("layer", ""), step.get("wkt_column", ""), step.get("source_crs", ""))
    if op == "area":
        f = geo.area(main, step["key_field"], step["key"], grid)
        unit = step.get("unit", "m2")
        v = f.value["ha"] if unit == "ha" else f.value["m2"]
        return f, ops.Quantity(Decimal(repr(v)), unit), f"area {v:,.4f} {unit} on {grid}, as published"
    if op == "count_inside":
        zones = books.geo(step["zone_source"], step.get("zone_layer", ""))
        f = geo.count_inside(main, zones, step["key_field"], step["key"], grid)
        return f, ops.Quantity(Decimal(f.value), "records"), f"{f.value:,} features {f.where}"
    if op == "count_within":
        target = books.geo(step["target_source"], step.get("target_layer", ""))
        f = geo.count_within(main, target, step["key_field"], step["key"], step["metres"], grid)
        return f, ops.Quantity(Decimal(f.value), "records"), f"{f.value:,} features {f.where}"
    other = books.geo(step["other_source"], step.get("other_layer", ""))
    f = geo.distance(main, step["key_field"], step["key"], other, step["other_key_field"], step["other_key"], grid)
    return f, ops.Quantity(Decimal(repr(f.value)), "m"), f"distance {f.value:,.2f} m on {grid}"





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

        if op in RECORD_OPS:
            try:
                facts = _run_record_step(step, books)
            except record_ops.RecordError as e:               # the data cannot answer: say why
                blocked.add(sid)
                result.reasons.append(f"{sid}: {e}")
                continue
            result.facts[sid] = facts if len(facts) > 1 else facts[0]
            for f in facts:
                lines.append((f, _fact_claim(op, step, f)))
                result.reasons += f.notes
            main = facts[0].value if len(facts) == 1 else [f.value for f in facts]
            # A count can feed the sums (share, ratio, difference...): store it as a Quantity.
            if isinstance(main, int):
                result.values[sid] = ops.Quantity(Decimal(main), "records")
            else:
                result.values[sid] = main
            continue
        
        
        if op in GEO_OPS:
            try:
                fact, quantity, claim = _run_geo_step(step, books)
            except geo.GeoError as e:                         # cannot be answered honestly: say why
                blocked.add(sid)
                result.reasons.append(f"{sid}: {e}")
                continue
            result.facts[sid], result.values[sid] = fact, quantity
            lines.append((fact, claim))
            result.reasons += fact.notes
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
        elif isinstance(result.values[r], ops.Quantity) and result.values[r].unit == "records":
            result.report[r] = int(result.values[r].value)                 # a count is exact
        elif isinstance(result.values[r], ops.Quantity):
            result.report[r] = ops.round_final(result.values[r], places)   # the ONE rounding
        else:
            result.report[r] = result.values[r]                            # dates, lists, groups
    result.evidence = [(f"{rc.source_id} | {rc.locator()} | {claim}" if not isinstance(rc, record_ops.Fact)
                        else rc.evidence(claim)) for rc, claim in lines]
    return result
