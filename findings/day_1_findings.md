# Day 1 findings and decisions (2026-11-12)

A running record of what we learned and decided, so we remember why things are the way they are.
Rule for this folder: **Train facts and design decisions only, with no Test values** (see `review/` for the quarantine list).

## What we did today
- Set up the project skeleton: `src/gtke/`, `tests/`, `docs/`, plus a `.gitignore` keeping `data/`, `.venv/`, `review/` and the investigation report out of git. First commit made.
- Explored `Train.csv` by hand in `explore/` (01–06), reproducing Train answers with plain pandas and no AI.

## What the 9 Train questions taught us
| Row | Topic | Type | Lesson |
|---|---|---|---|
| 1 | UK bus revenue, `[z]` | Premise check (yes/no + explain) | A code like `[z]` means "not applicable", **not zero**. Read the sheet's own legend (row 3) before answering |
| 2 | Helsinki total vs homes energy | Calculation | Use **stored** values here (Context says so); the shown values lose marks. Many "Yhteensä" (total) rows, one per city block |
| 3 | Liverpool CSV vs GeoPackage IDs | Integrity check | "No problems found" is a valid answer. Use sets for only-in-one / duplicates. A GeoPackage is a SQLite map file |
| 4 | TPO453 made/confirmed dates | Lookup + date maths | Use the **exact named file**. "Excluding the starting day" = plain subtraction. Check the lookup found exactly 1 row |
| 5 | London vs rest of England, 2025 vs 2019 | Comparison | Use **shown** values here (opposite of Helsinki). Stored values give 82.88%, which is wrong |
| 6 | Helsinki vs Espoo homes share | Share + percentage points | Points = subtract shares; percent = divide. Different measures |
| 7 | km per bus journey + survey year | Calculation + document fact | Units differ (billions vs millions); read the unit rows. Method caveats come from the source's notes, not from the AI |
| 8 | Helsinki/Espoo/Vantaa growth | Multi-entity comparison | One question can hold 6 calculations + 2 rankings |
| 9 | Liverpool zone area | GIS | Not yet explored |

## Key ideas
- **Context is a rulebook per pack**, and the rules can be opposite: shown vs stored, rounding.
- **Source_IDs = the whole pack, not the answer file.** At Test time there is no Evidence, so we must locate the file → sheet → row → column ourselves.
- **Three skills:** find the data, calculate correctly, explain honestly with evidence.
- **This is mostly software and data engineering,** with ML in specific places: question planning, retrieval, model choice and evaluation.

## Design decisions so far (may change after evals)
1. **LLM = planner + writer; Python = finder + calculator + evidence.** The LLM never does arithmetic.
2. **Route per part of a question, not per question.** Most questions mix types.
3. **Phase 1 ("understand") is too big for one step.** Split it and let evals decide:
   - 1a. split the question into parts;
   - 1b. type of each part;
   - 1c. slots: place, time, measure, entities;
   - 1d. rules from Context: parsed by code where possible, not the LLM.
4. **Multi-entity questions use one "compare" operation over a list of entities.** Not one plan step per calculation; Python loops.
5. **Locating evidence is bottleneck #1.** It gets its own eval: is the right file/sheet/cell in the top k (recall@k)?
6. **Failure ladder:** plan → run → check → repair with the error → fallback SQL → honest partial answer. Never blank.
7. **Caveats only when the source says them** (notes and guides). Unsupported extra claims can cost marks.
8. **Evals before cleverness:** grow the practice set from Train files (allowed), never from Test.

## Loophole raised (2026-11-13): a calculation we have no tool for
If a question needs a calculation that no operation in our library covers, the LLM must be able to describe the **steps**.
- **Idea:** the LLM writes a short **chain of primitive steps** (filter rows, pick a column, add, divide, round, rank…). Each step is from a fixed list, so code can check every step before running it, and Python does the maths.
- This sits between "pick one ready-made tool" (D3) and "free-form code" (rejected in D1).
- **Cost:** extra calls and tokens, so it must fit the budget guard.
- **Eval:** keep a set of Train-pack questions whose operation is deliberately missing from the library, and measure how often the step chain is right.
- **Status:** to decide when we design the operation library (S1/S3).

## Open questions / to decide later
- How to find a city's block in the Helsinki sheet without being told the row (look for the city name above the block?).
- How to read **shown** values from `.ods` (XML `text:p`) and `.xlsx` (number format) in one reader.
- LLM-as-judge for local evals: which model, and how much to trust it versus exact number checks.
- `ARCHITECTURE_DECISIONS.md` from ChatGPT: not on this laptop yet; compare it with these decisions.

## Next
- Explore row 9 (the GIS area question) and the bus01 "shown numbers" exercise.
- Then back to the S0 steps: QUARANTINE.md (no values), submission checker, scoring, budget guard.
