# Day 3 findings and decisions (2026-11-14)

Rule for this folder: Train facts and design decisions only, with no Test values.

## Stage S0 complete
| Step | File | Tests | Notes |
|---|---|---|---|
| 1 | `src/gtke/submission.py` validator | 12 | Errors = do not upload; warnings = look at it. Splits blocks on lines starting `## ` (two hashes + space), so `### Evidence` and `# Submission` are not mistaken for questions |
| 2 | `src/gtke/writer.py` writer | 9 | Always Test.csv order; missing/blank → honest fallback; a line starting `#` inside an answer is escaped with a backslash (`\## 42`), since a leading space would still be a Markdown heading; evidence flattened to one line; refuses to save if the validator finds errors |
| 3 | `src/gtke/scoring.py` scorer + weights | 11 | Reproduces the notebook's 5 toy scores (1.0, 0.9, 0.8, 0.5, 0). Switch for mixed-domain cases (U13) |
| 4 | `src/gtke/budget.py` budget guard | 8 | Checks the **worst case** (max_new_tokens) before each call; charges what was really used; shared calls charged in full to every question (staff rule) |
| 5 | `tests/test_train.py` | 9 | All 9 Train answers, units read from the sheets, labels checked before every number |

`pytest -q` → 49 passed, about 1 second.
Paperwork done: RULES.md, OPEN_QUESTIONS.md, DEPENDENCIES.md, requirements + lock file, README.

## What we learned
- **Score weights work like the Kenyan Senate:** every case is one vote inside its domain, whatever its number of questions. A family's share = number of cases × value of one case in its domain (transport 0.81%, greenery 0.69%, buildings 0.46%). Example: SNCF has 5 questions in 5 cases = 4.1%; NEED has 12 questions in 1 case = 0.5%. **Plan work by weight, not question count.**
- **Fallback file size:** 600 fallback answers = 88,813 bytes. Under a 250,000-byte limit that leaves roughly 270 bytes per question for real answers + evidence.
- **Helsinki sheet layout** (`Tulokset`, rows 1–66): five areas (PKS region, Helsinki, Espoo, Vantaa, Kauniainen), each with two blocks: by energy type, then by sector. Each block starts with a header row (area name in column A + years) and ends with its own `Yhteensä` (total); both totals of an area are equal. Blocks repeat every 13 rows (15, 28, 41, 54). Years in row 2: B = 1990, C = 2000, … Z = 2023, AA = 2024 (no 1991–1999). Column AB holds the publisher's own % change; a second table (per resident) starts at column AE. Cell D1 notes that heating is smoothed with a 5-year moving average.
- **How code can find "Espoo's total" by itself:** find the header row with the area name → the block is the rows below it → find the row by its label → find the column by the year in the header row.
- **Units sit on a line above ODS tables:** e.g. "Passenger journeys (millions)", "Passenger kilometres (billions)". Read them, never hard-code them.

## Decisions
- **Asking the organisers:** only when something is about to block us, one question at a time, in our own words. O7 → a dataset-proposal email by ~25 Nov. O12 (AI assistants) → not asked; stated honestly in the README.
- **O7 dataset:** one public GTFS feed from a city NOT in Test, with a clearly open licence (idea: Nairobi Digital Matatus; check its licence first).
- **Python:** the laptop has 3.11; the review machine (Ubuntu 24.04) defaults to 3.12. Test on 3.12 before the final run.
- **Way of working:** Claude writes the code in the chat; the developer pastes it, runs it, reviews it and commits. One small step at a time.

## Next
1. Developer tasks: team of ≥2 members; LICENSE file; upload submission 1 (the probe).
2. Stage S1: the table reader with receipts (finding blocks, rows by label, columns by year), plus the architect's requests 4 (operations per Train question), 5 (first practice questions) and 6 (XLSX displayed-value renderer).
3. Whenever convenient: pull the 3 candidate models for the bake-off.
