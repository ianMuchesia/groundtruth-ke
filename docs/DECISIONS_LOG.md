# Decisions log

Decisions that change the build order or scope. Each entry: evidence, decision,
rejected alternatives, time limit, and what would change it.

---

## DL-001 (18 Nov 2026): Finish S1 first, with one bounded planner experiment

### Repository state at the time of the decision
- Committed: S0 (validator, writer, scoring, budget) and the spreadsheet half of S1:
  tables.py (ODS/XLSX + receipts), layout.py, lookup.py, ops.py, plan.py. 107 tests passed at d95d8cc.
- **Mislabelled:** commit 5949014 and findings/day_4 say "S1 complete". Per ARCHITECTURE_DECISIONS
  section 6, S1 = CSV, JSON, XLSX, ODS readers + operation core, passing on 8 non-spatial Train answers.
  Only 6 of 8 pass through S1 components. **S1 is not complete.**
- CSV/GPKG logic for the 2 remaining Train answers exists only as one-off code in tests/test_train.py.
- Uncommitted experiments: a one-call planner (planner.py, incomplete in the working tree),
  a check_plan hardening in plan.py, extraction and EmbeddingGemma experiments (outside the repo).

### Evidence
- **Score weight by family pack** (scoring.question_weights, case-level): CSV families ~34%,
  GeoJSON/GPKG/GML attribute families ~15%, XLSX/ODS families ~8-12%.
- **Score weight by wording:** counting questions 33.2% (187 q), judgement 20.7% (116 q).
  Train-style sums are rare (e.g. "percentage points": 3 questions).
- **The Train spreadsheet families (DfT bus, HSY) are not Test families.**
- **Planner experiments (17-18 Nov, qwen3.5:2b, CPU):** valid JSON once the output form is forced;
  reads facts well (years 6/6, shown/stored 6/6); names the calculation badly (1/6 questions,
  7/16 phrases). EmbeddingGemma similarity named 10/16 phrases in 5 s. Thinking mode on CPU:
  245 s for one call, empty answer.
- **The Train-fitted shown/stored rule fires on 16 of 600 Test contexts** (0 "stored"): discarded as a rule.

### Decision
1. **Main track: finish S1 as defined in section 6.**
   - Records reader for CSV, JSON/GeoJSON properties and GeoPackage attribute tables (read-only),
     with receipts (file, row or feature number, field).
   - Operations: count, count where (equals, empty, contains, compare, date range), count by group,
     distinct and duplicates, set difference between two files, date difference, min/max, average.
   - Plan runner accepts record steps.
   - **Acceptance: 8 of 8 non-spatial Train answers through S1 components only, evidence locators
     resolve, invariants hold (group counts sum to the total; a filter and its complement partition the set).**
   - **Time box: until end of 22 Nov.** Estimate 3-3.5 days (reader 1, operations 1-1.5, runner + tests 1).
2. **One bounded experiment, at most 1 hour, run once, on the laptop:**
   - Sample: 20 original questions written by us against Train-pack schemas (Liverpool tpo-trees.csv,
     trees-dataset CSV, zones GeoJSON). Types: count where, count empty, count by group, duplicates,
     date difference, average, value lookup. **No Test questions in the labelled set.**
   - Expected output per question: operation, file, field(s), condition (field, operator, value).
   - Model: qwen3.5:2b, forced output form, thinking off, no other model.
   - Scoring: each part right or wrong, by exact match after normalising case and spaces.
   - **Decision rule:**
     - operation >= 80% and field + condition >= 70%: continue the S1 -> S2 -> S3 order;
     - 50-80%: S3 will give the model choices (field picked from the schema list); plan that design now;
     - < 50%: the planner design is in question; stop and review before S2.
3. Parked in docs/IDEAS.md (not approved): EmbeddingGemma calculation-namer, staged planner,
   strong-word rules, NLI classifier, Colab GPU evals with thinking mode.

### Rejected alternatives
- **Planner first (5 days).** Adds no answerable questions; tunes on a sample unlike Test;
  the operation list still lacks count/filter.
- **Readers only, no experiment.** Leaves the riskiest assumption (can the model express a count plan?)
  untested until ~23 Nov.

### Assumptions
- The 3-3.5 day estimate holds; encodings and multilingual field names (French, German) do not
  add more than half a day.
- Pack file types are a fair proxy for which reader a family needs.

### What would change this decision
- The experiment scores < 50%: review the planner design before S2.
- S1 is not done by end of 22 Nov: stop, ship what passes, review the order.
- Staff rule that label-only classifiers count as a second generative model: changes S3 design, not this order.

### Housekeeping
- Correct the "S1 complete" wording in the next findings file.
- Working tree: incomplete planner files are removed from src/ and tests/ until S3 (parked, not deleted).

---

## DL-002 (20 Nov 2026): Webinar of 19 Nov: O12 and O5 closed (facts only, no plan change)

### Source
IEEE / ITU webinar, 19 Nov 2026 (we did not attend; facts passed on by Fable, 20 Nov).

### What changed
- **O12 closed.** AI coding assistants are allowed, if we verify the output (Roman, ITU).
  We keep the README line: "code written with AI assistance and reviewed by the team".
- **O5 closed for the Zindi task.** IEEE says the open-source licence rule applies to the
  proposal, not to Zindi. Zindi's own rules page still says open-source tools only and no paid
  services, so **we keep following Zindi's rules**. GEOS (LGPL, inside shapely) and Poppler
  are no longer a concern for the exam.
- GENIE.AI is not required for the Zindi task, only for the proposal.

### Still open (not answered at the webinar)
- **O3** model size: strict 3.00B or the "3B class" (~3.2B)?
- **O15** non-generative helper models (label-only classifiers), thread 36229.

### Context at the time
- Leaderboard: rank 100 needs 0.081 (it was 0 on 17 Nov). We are 127th (probe only, score 0).

### Effect on the plan
None. Build order and S3 work continue as before.

---

## DL-003 (24 Nov 2026): Label-only classifiers are allowed, O15 closed (facts only, no plan change)

### Source
Zindi staff (daniil_zindi), forum thread 36229, read on 24 Nov.

### What changed
- **O15 closed.** A non-generative classifier that outputs labels or scores is allowed next to our one
  generative model.
- Conditions: it does not generate text; it is not trained or adapted on Test questions, Test sources or
  their derivatives; the repo documents the model, its purpose and any training data.

### Not said in the reply
- Whether a classifier call counts towards the 15-call budget.

### Effect on the plan
None. S3 continues as written in D3. Using a classifier (to name the calculation in S3, or to check
claims in S4) stays in IDEAS.md until it is tested and agreed.

### Still open
- **O3** model size: strict 3.00B or the "3B class" (~3.2B)?
