# Plan D: code answers every part, qwen only judges (3 Dec 2026)

Decision record: DL-009 in DECISIONS_LOG.md. This file is the design (A-G), the order of work, and the
fallback ladder. Private repo only: it describes the Test question mix (counts of shapes, never answers).

**Goal.** A submission that scores above zero, then a measured gain with every upload. The leaderboard is the
external feedback loop; tests on made-up data and the 9 Train answers are the engineering loop.

---

## A. Family matrix (score weight, formats, operation cues)

Weights: case-level, from gtke.scoring. Families grouped by the first non-organiser publisher of a question's
sources, so mixed families are approximate (e.g. "Dublin City Council" also holds DCC energy certificates).
Operation cues: how many questions contain each cue phrase (shapes only, counted by code).

| Family | Weight | Q | Formats | Main operation cues | Effort | Order |
|---|---|---|---|---|---|---|
| Dublin trees (DCC + DLR) | ~6.9% + 2.1% | 36+14 | json, md, csv | judgement, count, nulls/blank, percent, compare, record | **low**: card and tools exist | **1** |
| Berlin trees | 5.56% | 32 | gml, geojson, gpkg | count, judgement, distance/area | medium: GML/GPKG readers | 2 |
| Zürich trees | 5.56% | 32 | geojson, json, xml | judgement, count, compare, distance/area | low-medium | 2 |
| Montréal trees | 4.17% | 24 | csv, pdf, json | judgement, count, nulls/blank, distinct | low | 2 |
| Toulouse trees | 0.69% | 6 | json, csv | judgement, count, percent | low | 2 |
| SNCF stations | 4.07% | 5 | xml, csv, json | judgement, count, compare, mean | low | 3 |
| Victoria GTFS | 6.50% | 32 | txt (GTFS) | judgement, date/time, count, distance | medium: timetable ops | 4 |
| PLOS papers | 6.96% | 36 | html, pdf, md | judgement, percent, date/time, count | medium: text tables | 5 |
| UCI bikeshare | 4.88% | 24 | csv | date/time, count, mean | low-medium | 6 |
| STATS19 (UK DfT) | 4.88% | 24 | csv, xlsx | count, compare, date/time | low-medium | 6 |
| Other tables (energy, eThekwini, RNB, UCI) | ~15% | ~160 | xlsx, csv, json | percent, max/min, mean, compare | low-medium each | 7 |
| Hard formats (WorldCover, LiDAR, IFC, 3DBAG, Sanborn, SEPA) | ~25% | ~150 | tif, laz, ifc, jpg | distance/area, judgement | high | last, maybe never |

Rule: next family = highest (weight x expected share answered) / hours. Judgement cues appear in most
families, so the judge (D) is shared work that pays everywhere.

## B. Shared table engine (exists; extended, not replaced)

- `records.read_records(path)` reads CSV / JSON / GeoJSON / XLSX / ODS into DuckDB `Records` (text values
  as written, `_row` numbers for evidence). New readers (GML, GPKG, XML) plug in here, per format, once.
- `cards.load(family)`: what each file, row and column means; `filter_columns`; `bands`; new: `screens`
  (named filters documented in the family's guide, e.g. "Poor-and-tall") and `keys` (record-ID columns).
- `finder.conditions(question, card)`: values named in the question -> conditions (is / is not).

## C. Operation registry (record_ops; new ones marked +)

| Operation | Function | Example sub-ask |
|---|---|---|
| count with conditions | `count_rows` | "how many Poor DCC records" |
| null / blank / nonblank | `rows_where` null, `empty`, `not_empty` | "Street recorded as null", "nonblank Location" |
| + share of total, share among filled | `share` | "its percentage of all rows", "using only rows with a recorded condition" |
| mean / max / min / range | `number_stat`, `band_stat` | "raw Act_height mean", "range we see" |
| + max with its keys | `number_stat(max)` rows -> key column | "which Tree_code records attain it" |
| distinct values | `distinct_values` | "distinct non-null labels" |
| top group | `top_group` | "street with the most records" |
| duplicates | `duplicates` | "ID values that occur more than once" |
| starts with | `rows_where starts_with` | "Species starts with Acer followed by a space" |
| greater / less / equals | `matching_rows` | "Act_height > 0", "Age code 0" |
| + record lookup | `lookup(key column, value, columns)` | "record Tree_code 607: Act_height, Height, Age" |
| + case-insensitive group split | `top_group(ignore_case=True)` + split | "total ignoring letter case, split between spellings" |
| + compare two groups | two facts + difference | "which has more records / higher mean" |
| + best pair under a budget | `best_pair(costs, scores, cap)` | documented scenario on the card |
| + circle area from a band | `circle_area(band)` | documented exercise on the card |
| + column exists | schema check | "does the export contain X/Y columns" |

## Picking the operations: cues, not qwen (the crux)

`asks.py` (new) turns one question into typed sub-asks, by code:
1. spaCy sentences; each asking sentence is cut further at "and" / "," / "then" before a new question word
   or command (how many, what, which, give, compare ...).
2. In each piece: **column** = a card column named in it (exact name, case-insensitive) or the card's
   same-idea list; **operation** = cue phrase (table C); **conditions** = finder values + null / blank / >0 /
   starts-with phrases; **parameters** = numbers and IDs written in the question.
3. A piece with no operation but a judgement cue goes to the judge.
Measured on a fresh made-up multi-part set before trusting it (see ladder).

## D. Judgement policy (evidence-grounded)

- judge_lp: FIND the 3 rule sentences (1 call), DECIDE by calibrated log-probability (3 one-token calls).
- Verdict comes from the documents only: yes when a sentence supports the claim, no when a sentence limits or
  contradicts it, cannot tell when none speaks. **No default "no"**: the two Train judgement answers being "no"
  is not a policy.
- The answer always quotes the limiting / supporting sentence; when not sure it states the rule without a
  firm yes / no (DL-007).
- Later, per family: an audit of judgement claim types (made-up questions, never Test answers).

## E. Typed facts and the renderer

```
Fact(metric="null_count", file="DCC.json", column="Street", filter="Street is null",
     value=0, unit="records", rows=(...), notes=[...])  ->  "DCC.json: Street is null in 0 records."
```
- Every number in an answer comes from a rendered fact sentence. qwen writes only the judgement sentence,
  and the number check rejects any number in it that is not in the facts.
- Evidence lines come from the same Fact (file, field, filter, rows) and the cited passages.

## F. Submission checks (before every upload)

- validator: every Test ID exactly once, format, size (exists).
- coverage report from the run log: sub-asks found vs computed per question; questions with an unanswered
  sub-ask listed.
- every number in an answer is in a rendered fact; every evidence locator points to a real file / line / row.
- unsupported questions get an honest "not established" line, never an invented number.

## G. Testing

- Unit tests on made-up tables for every operation (as now; 209 tests).
- **Liverpool trees (Train) gold answers**: the tree engine must reproduce them before Berlin etc.
- Fresh made-up multi-part questions (by helpers that see only cards) for `asks.py`.
- Never Test answers as labels. The leaderboard is the only Test-level measure.

## Fallback ladder (measure, pass mark, switch)

| Step | Measure | Pass | If it fails |
|---|---|---|---|
| asks.py on fresh made-up multi-part questions | exact sub-asks | >= 70% | 2-hour test of qwen-written pandas over the card (plan B) |
| tree engine on Liverpool Train | gold parts matched | all computed parts | fix the computation before any new family |
| Dublin with typed facts + renderer | leaderboard | > 0 and above S2 | check facts against Train; stop adding families |
| each new family | leaderboard gain that day | > 0.5 x its weight | move on to the next family by weight |

## What could make plan D fail

- Cue parsing misses phrasings (the splitter problem again): measured above; plan B as fallback.
- The marker wants parts we don't compute (explanations, "why smaller"): the judge and the documents cover
  some; the rest stay partial.
- Fresh review cases: the generic layer (records + cards made from guides) remains the fallback.
- Time: 9 days, ~1 family a day at best. Submit daily; partial families still count.
