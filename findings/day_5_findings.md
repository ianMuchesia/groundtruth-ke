# Day 5 findings (18 Nov 2026): S1 really complete, first model tests

## Correction to day 4

Day 4 (commit 5949014) said "S1 complete". That was wrong. In the architecture plan
(section 6), S1 = readers for CSV, JSON, XLSX and ODS + core operations, passing on
**8 non-spatial Train answers**. On day 4 only the spreadsheet half was done (6 of 8).
Lesson: a stage is complete only when its written acceptance test passes.

## What we built (commit 94def3d)

| File | What it does |
|---|---|
| src/gtke/records.py | Reads CSV, GeoJSON and GeoPackage as rows, with receipts (file, row, field). Builds an **ID card** for every file from the file itself |
| src/gtke/record_ops.py | count, count where, count by group, duplicates, set difference between files, value, earliest/latest, date difference. Each returns a Fact (answer + receipt) |
| src/gtke/plan.py | The plan runner now accepts record steps. A count can feed the sums (e.g. share of records) |
| docs/TOOLS.md | Every tool: what for, what we decided NOT to use, and why |
| docs/DECISIONS_LOG.md, docs/IDEAS.md | Decisions that change the order (DL-001); new ideas wait there first |

**8 of 8 non-spatial Train answers** now come out of our components. 130 tests pass,
also in a clean environment built only from requirements.txt.

## Edge cases found in the real files

| Edge case | Where | What we do |
|---|---|---|
| Three date styles from ONE council | Liverpool: 2018-04-20, 20/04/2018, 20/04/2018 00:00:00 | ID card records the style; day-first is PROVEN (25/05/2018) or flagged "assumed" |
| Decimal comma | Montreal outremont.csv: "295649,90" | Read as 295649.90, not 29,564,990 |
| Not UTF-8 | Montreal outremont.csv is Windows-1252 | Read, but flagged "guessed" on the ID card |
| Wrong encoding gives wrong letters, no error | e.g. Polish "Lodz" read with the wrong codebook | One-byte encodings are never trusted silently: always "guessed" |
| Hidden BOM mark, even twice | SNCF station-hours.csv | Removed and noted |
| Map file with no locations | Dublin certificates GeoJSON (22 and 42 features, no geometry) | Noted on the ID card |
| Always-empty columns | Liverpool orders: notes, document_url | Reported as "always empty", never crash |
| One order without a reference | Liverpool trees-dataset: reference filled 449/450 | Visible on the ID card |
| Empty is not zero | everywhere | Empty cells never match a number or date test |
| Lock file polluted by other projects | pip freeze picked up shared torch + 15 NVIDIA packages | Lock now built from a clean env (recipe in TOOLS.md) |

## The Test questions, by score weight (case-level weights, not raw counts)

- Counting questions: 33.2% of the score. Judgement: 20.7%. Maps: 16.7%. Dates/times: 11.8%.
- Families whose main files are CSV: ~34%. GeoJSON/GPKG/GML: ~15%. XLSX/ODS: ~8-12%.
- The Train spreadsheet families (DfT bus, Helsinki) are NOT in Test.
- 503 questions have 2+ data files in their pack; only 160 name the file. Choosing the file is a real problem.

## Model tests (qwen3.5:2b, laptop CPU, thinking off)

| Test | Result | Lesson |
|---|---|---|
| One big call: write the whole plan (Train sums) | Valid JSON once the form is forced; wrong meaning (wrong column, years swapped) | Format is fixable; meaning is not, in one call |
| Read details from the question (6 Train) | Years 6/6, shown/stored 6/6, decimals 5/6; which sum 1/6 | Good at facts written in the text, bad at classifying |
| Name the sum, two steps | 0/6 | Splitting the question works; naming does not |
| EmbeddingGemma similarity names the sum | 10/16 phrases vs 7/16 for the model, 5 s | Matches topic more than operation (parked in IDEAS.md) |
| Thinking mode on CPU | 245 s for one call, empty answer | Needs a GPU (Colab) |
| **DL-001 experiment: 20 original count questions** | **operation 20/20, column + condition 15/20 (75%)** | Passed the rule (>=80% / >=70%): continue S1 -> S2 -> S3 |

The 5 misses were 2 problems: **which file** (the model knew only file names) and
**made-up filters** (the form forced it to fill a condition box). Better ideas than
"write a description per file" (that would not work on fresh datasets):
- check the question's clues against each file's ID card (values, columns, what one row is);
- if still a tie, run both files; ask the model only with the evidence in front of it;
- give each operation its own form, so "duplicates" has no condition box at all.

## Other decisions and facts

- The Train-fitted shown/stored word rule works on only 16 of 600 Test contexts: dropped as a rule.
- Examples in prompts teach the easy pattern; the exam tests edge cases. Safety comes from code checking against the data.
- Embedders are allowed by the rules (vectors only). Label-only classifiers: still to ask.
- Colab: secret `GTKE_TOKEN` saved (read-only, this repo only).
- Webinar 19 Nov: missed. O3 (3.00B strict or ~3.2B?) and the classifier question are still open.

## Next

S2: maps. Test = the 9th Train answer (Liverpool zone 1912/A1 area: 3.48 ha, British National Grid, no repair).
