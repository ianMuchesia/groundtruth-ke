"""The maths desk (S1.4).

Takes the cells found by lookup (S1.3) and calculates, avoiding 4 traps:

  1. STORED vs SHOWN: the question's Context says which one. We obey it.
  2. UNITS: "22.3 (billions)" / "3,672 (millions)" must be scaled before dividing.
  3. ROUND ONCE, AT THE END: every step stays unrounded; round_final() is the last step.
  4. EXACT MATHS: Decimal, not float (float says 0.1 + 0.2 = 0.30000000000000004).

Every result keeps its WORKING (inputs, receipts, steps), for two reasons:
evidence lines are built from the receipts, and code can check that the LLM's
sentence uses the same number (D7).

Refuses instead of guessing: a [z] or empty cell is never 0, units must match,
no dividing by zero.
"""



import re
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal, localcontext

from gtke.layout import MULTIPLIERS

PRECISION = 50   # digits Decimal keeps while calculating (far more than needed)


class MathsError(Exception):
    """The calculation cannot be done honestly."""


class NotANumber(MathsError):
    pass


class UnitMismatch(MathsError):
    pass


# ---- a number with its unit and its working ---------------------------------------

def base_unit(unit):
    """Unit without the size word: 'millions' -> '', '£ millions' -> '£', 'GWh' -> 'GWh'."""
    if not unit:
        return ""
    words = [w for w in unit.split() if w.lower() not in MULTIPLIERS]
    return " ".join(words).strip()


@dataclass(frozen=True)
class Quantity:
    value: Decimal
    unit: str = ""              # as the table says it: 'millions', 'GWh', '%'
    multiplier: int = 1         # 'millions' -> 1,000,000
    receipts: tuple = ()        # where every input came from
    steps: tuple = ()           # the working, one line per step

    @property
    def base(self):
        """The value in real units: 2,198 (millions) -> 2,198,000,000."""
        return self.value * self.multiplier

    @property
    def base_unit(self):
        return base_unit(self.unit)

    def working(self):
        return "\n".join(self.steps)


def from_found(found, use="stored"):
    """Turn a lookup result into a Quantity. use='stored' or 'shown', as the Context says."""
    value = found.value(use)
    loc = found.receipt.locator()
    if value is None:
        what = f"{found.cell.stored} = {found.code_meaning}" if found.kind == "code" else found.kind
        raise NotANumber(f"{loc} is not a number ({what}); it must not be treated as 0")
    step = f"{found.receipt.cell} = {value} ({use} value; {found.row_label} / {found.col_label}; unit {found.unit})"
    return Quantity(value, found.unit or "", found.multiplier, (found.receipt,), (step,))


def _same_scale(a, b, op):
    """Make two quantities comparable. Same unit -> keep. Same base unit -> scale both to base."""
    if a.unit == b.unit:
        return a.value, b.value, a.unit, a.multiplier
    if a.base_unit == b.base_unit:
        return a.base, b.base, a.base_unit, 1
    raise UnitMismatch(f"cannot {op} {a.unit!r} and {b.unit!r}")


def _join(a, b, value, unit, multiplier, step):
    return Quantity(value, unit, multiplier, a.receipts + b.receipts, a.steps + b.steps + (step,))


# ---- the operations ---------------------------------------------------------------

def difference(new, old):
    """new - old, same unit. E.g. 2024 total - 2023 total = 1,964.06 GWh."""
    with localcontext() as ctx:
        ctx.prec = PRECISION
        x, y, unit, mult = _same_scale(new, old, "subtract")
        result = x - y
    return _join(new, old, result, unit, mult, f"difference = {x} - {y} = {result} {unit}".rstrip())


def percent_change(new, old):
    """(new - old) / old x 100. E.g. 2023 -> 2024 total = 8.07%."""
    with localcontext() as ctx:
        ctx.prec = PRECISION
        x, y, _, _ = _same_scale(new, old, "compare")
        if y == 0:
            raise MathsError("percent change from 0 is undefined")
        result = (x - y) / y * 100
    return _join(new, old, result, "%", 1, f"percent change = ({x} - {y}) / {y} x 100 = {result} %")


def ratio_percent(a, b):
    """a / b x 100. E.g. London 2025 as a % of 2019 = 82.85%; a share of a total."""
    with localcontext() as ctx:
        ctx.prec = PRECISION
        x, y, _, _ = _same_scale(a, b, "divide")
        if y == 0:
            raise MathsError("cannot divide by 0")
        result = x / y * 100
    return _join(a, b, result, "%", 1, f"ratio = {x} / {y} x 100 = {result} %")


share = ratio_percent   # a share of a total is the same sum: part / total x 100


def points_difference(a, b):
    """a - b where both are percentages. The answer is in percentage POINTS, not %."""
    if a.unit != "%" or b.unit != "%":
        raise UnitMismatch(f"percentage points need two percentages, got {a.unit!r} and {b.unit!r}")
    with localcontext() as ctx:
        ctx.prec = PRECISION
        result = a.value - b.value
    return _join(a, b, result, "percentage points", 1,
                 f"points difference = {a.value} - {b.value} = {result} percentage points")


def divide(a, b, unit=None):
    """a / b in REAL units (sizes applied first). E.g. 22.3 billion km / 3,672 million journeys = 6.07 km.

    The tables often do not say the full unit (bus03 says only 'billions'), so the caller
    may name the result's unit, e.g. unit='km per journey'.
    """
    with localcontext() as ctx:
        ctx.prec = PRECISION
        x, y = a.base, b.base
        if y == 0:
            raise MathsError("cannot divide by 0")
        result = x / y
    unit = unit or (f"{a.base_unit} per {b.base_unit}".strip() if a.base_unit or b.base_unit else "")
    return _join(a, b, result, unit, 1, f"divide = {x} / {y} = {result} {unit}".rstrip())


def total(*quantities):
    """Sum of several quantities with the same unit."""
    if not quantities:
        raise MathsError("nothing to add")
    result = quantities[0]
    for q in quantities[1:]:
        with localcontext() as ctx:
            ctx.prec = PRECISION
            x, y, unit, mult = _same_scale(result, q, "add")
            s = x + y
        result = _join(result, q, s, unit, mult, f"sum = {x} + {y} = {s} {unit}".rstrip())
    return result


# ---- rounding: ONCE, at the end ---------------------------------------------------

def round_final(q, places=2):
    """Round half up (school rounding: 2.345 -> 2.35). Only ever call this as the LAST step."""
    exp = Decimal(1).scaleb(-places)          # places=2 -> Decimal('0.01')
    return q.value.quantize(exp, rounding=ROUND_HALF_UP)


def fmt(d):
    """Decimal('1964.06') -> '1,964.06' (thousands separator, keeps the decimals given)."""
    return f"{d:,}"


def numbers_in(text):
    """All numbers written in a sentence: 'rose by 1,964.06 GWh, or 8.07%' -> [1964.06, 8.07].

    Used to check that the LLM's sentence carries the numbers we calculated (D7).
    """
    return [Decimal(m.replace(",", "")) for m in re.findall(r"-?\d[\d,]*(?:\.\d+)?", text)]