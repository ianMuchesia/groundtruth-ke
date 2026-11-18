# Day 4 findings (17 Nov 2026): S1 complete

## What we built (S1: spreadsheets, desks 2 to 7)

| Step | File | What it does | Commit |
|---|---|---|---|
| S1.1 | src/gtke/tables.py | Reads every cell of ODS/XLSX, stored + shown value, with a receipt | 4a2226e |
| S1.2 | src/gtke/layout.py | Finds tables in a sheet: header row, row labels, unit, [z] legend, [note N] | 07d1e79 |
| S1.3 | src/gtke/lookup.py | Finds "London" x "2019" -> H23. Exact first, loose second, never guesses (Ambiguous / NotFound) | d929e87 |
| S1.4 | src/gtke/ops.py | Maths with Decimal, units scaled, round ONCE at the end, keeps the working | c78a48f |
| S1.5 | src/gtke/plan.py | Runs a plan (list of steps). Refuses bad plans with a clear message for the LLM | d95d8cc |

107 tests pass. The 6 spreadsheet Train questions are answered through S1 only, with the
same numbers and the same evidence cells as the published answers.

## Things we learned

- **Stored vs shown is a per-question setting, not a rule.** London 2025/2019: shown gives 82.85% (right), stored gives 82.88% (wrong). Helsinki questions say "use stored". The Context decides.
- **Units:** 22.3 (billions) / 3,672 (millions) = 6.07 km only after scaling. Without it: 0.006.
- **Round once, at the end.** Rounding early can move the last digit (5.64 vs 5.65).
- **[z] is never 0.** Code spots it, refuses the sum, cites the legend line (A3).
- **Clues are not always attached.** Note 4 explains the [z] cells, but no cell says [note 4]. Finding it needs search + the LLM (claim check, S4).
- **Helsinki has 20 tables on one sheet.** The same "total 2023" sits in 4 places per area. Filters (block, unit, has_row) narrow it the way a person would.
- **Messages for the LLM must be clean.** The first NotFound message suggested years when only the column failed. Fixed.

## Staff answers today (17 Nov)

- **O4 closed:** we may read any guide file in the pack, even if not in Source_IDs. Cite exact locations.
- **Fresh review cases may use different datasets.** So: no code written for one file; Mode E (system fills settings itself) must really work. S1 has no file-specific code.
- **Evidence format:** one bullet per location, exact locator, the specific fact. Matches D6.
- **Probe:** submission 6G3dKwrn accepted, score 0. Format confirmed. Size limit untested.

## Known gaps (and which stage fixes them)

| Gap | Stage |
|---|---|
| 3 Liverpool Train questions (GeoJSON, CSV, GeoPackage) | S2: other readers |
| Notes not linked by a marker (bus04ii note 4, bus03 note 1) | S4: claim check |
| Extra evidence line (E26) in a "not supported" answer | D6: evidence trimming |
| NEED tables: unit hidden in a long title; sub-title not used as title | Settings card / Mode E |
| XLSX shown values (number formats) | Architect request 6 |
| Plans are hand-written | LLM planner (desk 1) |

## Also fixed today
- docs/OPEN_QUESTIONS.md and requirements-lock.txt had been committed EMPTY. Restored. Habit: `wc -c` before every docs commit.
- LICENSE (Apache 2.0) added.
