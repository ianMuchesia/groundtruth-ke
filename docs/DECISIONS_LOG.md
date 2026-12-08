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

---

## DL-004 (24 Nov 2026): Read the question in three small steps (agreed in principle, details to review)

**Status:** Ian agreed to the three steps on 24 Nov. The menu, the pass marks and the time limit below
are proposals until Ian has read them. No code has been written.

### What we saw
- On 20 Nov we gave qwen3.5:2b one form with ten boxes, for the 9 Train questions (laptop CPU).
  Right answers: years 6/6, grid 1/1, things 6/7, compare 8/9, decimals 6/7, files 2/3, precision 5/7,
  ids 1/2, **calculation 4/9**. "Measure" was never marked.
- The prompt was poor. It asked for ten things at once, used names from our code (`ratio_percent`,
  `points_difference`), and listed the same sum under several names: share, ratio_percent and divide
  are all one number divided by another.
- The model was asked to copy codes and file names. D3 says code does that first. We had skipped it.
- On 24 Nov we tried asking for "parts" with one calculation each. It was stopped after 4 of 9
  questions, all 4 wrong. It kept the same long list of names, so it says nothing about a better menu.
- Two of the 9 are not clear-cut. Q2 is a claim to check, and we had marked it "share". Q6 can fairly
  be read as 82.85% of 2019 or 17.15% down.

### Proposal
1. **Code first, no model.** Find years, file names, codes and grid names in the question and Context,
   and match them to the files (D3, step 1).
2. **What is it about?** One model call: which places or things, and what is being measured.
3. **What do we need to do?** One model call, with the question shown again so that a mistake in
   step 2 does not carry over. Menu: look_up, count, repeats, missing, days, area, distance, add,
   compare, divide, check.
   - If it picks `compare`, one more small call: say the answer as a number, a percent, or both?
   - Code has the two numbers and does the sum. Part of a whole: the share. Same thing at two times or
     places: "X% of the other, up or down Y%". Two percentages: percentage points.

Decimals and precision come from the Context and are handled apart (method still open).

### Calls per question
The architecture allows 2 to 7 calls in the normal path, with one for the plan. This makes the plan up
to three, so 2 to 9. Our cap stays 12 calls and 9,000 tokens.

### What this does not solve
- Q7 needs two steps: each city's share, then the gap between them. The menu has no way to say that yet.
- A double question can still lose a part.
- Giving both readings adds a number the marker may not want.
- The model may pick the wrong two numbers.

### How we test it (proposed)
- We answer the 9 Train questions by hand with the menu first. If we find it confusing, we fix the menu.
- Then 20 new questions that we write ourselves on the Train files. No Test questions. Right answers
  written down before the run.
- Same model, run once, old prompt against new prompt on the same 20. Each box marked on its own.
- The 9 Train questions are reported too, but they do not decide: we have looked at them too much.
- **Rule for "what do we need to do":** 80% or more, continue. 50 to 80%, one round of fixes, then 20
  fresh questions. Under 50%, or no better than the old prompt, stop and review.
- **Time limit:** one day.

**Changes agreed on 24 Nov, before the run:**
- 30 new questions, not 20: 10 to practise on while we fix the prompt, and 20 for the exam, which is
  run once the prompt is final.
- Ian reviewed the 30 questions and their right answers. That, and reading the marks for the 9, replaces
  filling in the menu by hand.
- Only "what do we need to do" is measured first. The exam has 5 counting questions out of 20, so a
  model that always says "count" gets 5/20.

### Rejected
- **Better wording in the same ten-box form.** Still too much at once. The old form is in the test, as
  the one to beat.
- **More examples in the prompt.** Test is worded differently, and small models copy examples.
- **The label-only classifier now.** It would choose from the same confusing menu. Stays in IDEAS.md.

### What would change this decision
- The test rule above.
- The calls or the time per question turn out too high on the review GPU.

### Still open
- How to say a two-step sum (Q7).
- Decimals when the Context gives none (Q8).
- Finding the right table among many (78 in the London bus files).

### Result (25 Nov)
- About 50 ways tried; full report in `evals/REPORT_25_NOV.md`. Best: W3 (three shuffled menus, two must agree)
  plus SetFit for claims: Train 8/9, practice 13/16, fresh 32/40. Kept as the way for now, to revisit later.
- The locked 20 has not been opened.

---

## DL-005 (30 Nov 2026): Finish one Test family first, from question to answer (Dublin trees)

**Status:** agreed by Ian on 25 Nov (spoken), written down on 30 Nov.

### Why
- 25 days in, and no question is answered from start to finish. Our only score is 0.
- The Train families (London buses, Helsinki energy, Liverpool trees) are not in Test.
- Building one stage at a time for every family means nothing is usable until the very end.
  Like building the walls of every room before any room has a roof.

### Decision
- Build **one Test family completely**, then the next. Like finishing one room of a house before the next.
- **First family: Dublin trees** (6.25% of the score, 36 questions). Then the other tree families
  (Berlin, Zürich, Montréal): together the four are about 21.6%.
- Each family gets a **card** (decision D2, "Mode S"): what each file, row and column means, from its guide.
  Never answers. Code checks every card against the real files.
- We may read a family's Test questions to see **what shapes of questions exist** (staff, 13 Nov).
  We write down shapes only, never numbers or answers.
- The stages (S1, S3, S4) stay the same. For each family we do the parts of them it needs.

### What the Dublin questions need (shape table, 30 Nov)
- 20 of 36 have a judgement part ("should we...", "does that prove..."): stage S4.
- Counting with one condition: we have it. Missing: several conditions at once; empty vs blank;
  mean, largest and range of a number column; how many different values; grouping with conditions.

### Order
1. Counting with several conditions (the biggest gap).
2. Mean, largest, range, different values.
3. Grouping with conditions.
4. Judgement parts, using the sentences in Analysis.md.
5. Submission 2 as soon as Dublin answers anything from start to finish.

### Kept from the old plan
- The 9 Train questions stay as a check: whatever we build must not break them.
- No answers in code, no Test IDs in code, no training on Test.

### What would change this decision
- Dublin is not answering anything from start to finish by 4 Dec: stop and review.
- A family turns out to need much more than its card and our general functions.


## DL-006 (30 Nov 2026): The way to calculate is picked by a trained SetFit, with qwen as second opinion

**Problem.** After the job is known, code must know HOW to calculate: count, distinct, mean, max, min,
range, top_group or other. A word list cannot know every way people say "average" or "tallest".

**Measured** (evals/ways.py, evals/ways_colab.py; 120 Gemini + 112 ChatGPT made-up questions, no Test):

| Picker | Gemini 120 | ChatGPT 112 (other writer) |
|---|---|---|
| word list | 64 | 34 |
| MiniLM, not trained + small classifier | 59 | 89 (trained on Gemini) |
| qwen W3 (3 shuffled menus, 2 of 3) | 107 | 79 |
| SetFit (MiniLM trained) | 90 (5-fold) | 93 (trained on Gemini) |
| qwen and SetFit agree | | agree on 77, right on 71 (92%) |

**Decision.**
- SetFit trained on all 232 questions picks the way (evals/train_ways.py, model in outputs/models, not in git).
- qwen W3 gives a second opinion when the path is joined. Agree: confident. Disagree: use SetFit, log "unsure".
- The word list stays only as a cross-check. We stop measuring the way picker here and move on.

**Review if** submission 2 shows many wrong ways, or a family's questions use ways outside these 8.

**Follow-up (30 Nov): direction.** top_group needs "most or fewest". Measured on 87 made-up questions
(evals/direction.py): qwen W3 83/87 (top_group 29/29), SetFit cross-writer 78/87. qwen W3 picks the
direction (`ask.pick_direction`). Its 4 misses were all "oldest / longest" on dates: high for an age column,
low for a date column. Fix when the path is joined: ask with the column named ("sorted by InstallDate, which end?").

**Follow-up (30 Nov): the 12-call cap.** Each qwen W3 choice costs 3 calls, so they must be few.
Changes to the decision above:
- The qwen second opinion on the way is **dropped**. SetFit alone picks the way (0 qwen calls).
- Direction and ignore_case are asked **in the same 3 calls**, and only when they are needed
  (top_group, or max / min on a date column).

| Step | qwen calls |
|---|---|
| jobs (W3) | 3 |
| way (SetFit, a classifier) | 0 |
| direction + ignore_case, only when needed | 0 or 3 |
| judgement part (claim check) | at most 3 |
| sentence + one retry | 1 or 2 |
| **worst case** | **11 (cap 12)** |

**Still open:** ignore_case test questions (1 Dec); which column (steps 3/4, by 3 Dec).

**Follow-up to DL-005 (2 Dec): the "card hidden" check.** O4's answer (17 Nov) says fresh review cases may use
different records or datasets, so every Dublin result must also be tried WITHOUT its hand-made card.
On the 4 Dec review, run Dublin with the card hidden and list what breaks. Fallbacks today: filter_columns -> all
columns (built). Still card-only: column descriptions, bands, same-idea columns, documents list, row_key.
Cheap ones first (documents from Source_IDs + pack guides, row_key = the all-unique column), then the ones that
need qwen reading the guide (bands, which column).

## DL-007 (2 Dec 2026): Judge = FIND, then DECIDE with written reasoning (v3.2, style "reason")

**Problem.** 20 of 36 Dublin questions have a judgement part. qwen must say yes / no / cannot_tell and
point to the rule (numbered passages from Analysis.md, SourceGuide.md and the two metadata records).

**Measured** (evals/judge_colab.py; 3 sets of 40 made-up questions, each by a fresh helper that opened only
the passages; file logs checked; sets live in outputs/, not in git):

| Version | Set | Verdicts | Passages |
|---|---|---|---|
| v1 one call, 4 verdicts + passages | judge40 | 22/40 | 26/30 |
| v2 one call, verdict + caveat + passages | judge40b (fresh) | 24/40 | 11/30 |
| v3 FIND call, then 2 DECIDE calls, plain | judge40c (fresh) | strict 16-17/30, SURE 13/30 | **25/30** |
| v3.2 yesno (DECIDE: yes / no only) | judge40c | strict 6/30 (32 of 40 disagree: picks the first option) | 25/30 |
| **v3.2 reason** (writes the rule and the deed before the verdict) | judge40c | **strict 19/30**, only 5 disagree | 25/30 |
| v3.2 think (thinking mode) | judge40c | not finished (30-45 min on a T4); run later in the background | |

**Decision.**
- FIND as its own call works (83% on a fresh set): kept.
- DECIDE uses style **reason** for now: steady, almost free. Not yet at the 21/30 pass mark.
- Known weakness: qwen agrees with confident claims ("...that's allowed, correct?"): "no" is 2/10.
- Time box reached: we move on to joining the path. Next judge ideas, only if time allows:
  think (background run), and DECIDE as a comparison ("rule says" vs "they did": same or different?).
- judge40c has now been looked at; a later final check needs a fresh set (judge40d).

**Follow-up to DL-007 (2 Dec, late): claim rewrite + NLI tested, rejected.** evals/judge_nli.py, threshold 0.5
fixed before the run, cross-encoder/nli-deberta-v3-base. STRICT on judge40c: gold A/B 12/30, found A/B 13/30;
judge40b: gold 16, found 10-11; judge40: gold 15, found 12. All below v3.2 reason (19/30 on judge40c).
Why it fails: (1) most rules are procedures ("average only records with a supplied band") and the claims are
about deeds ("the script skips rows with no band"): applying a rule is not entailment, so NLI says neutral
(E and C near 0) for most; (2) it gives confident contradictions (C 1.00) between unrelated sentences;
(3) qwen's rewrite sometimes flips or garbles the meaning ("You do not have to credit..."). This answers the
open question: a 3-way NLI model cannot tell a reporting restriction from a contradiction on our rules.
**Decision:** keep FIND + DECIDE "reason". Because FIND is right 83% of the time and DECIDE is not reliable,
the answer sentence (step 7) must always state what the found rule says, and give a firm yes / no only when
the two DECIDE calls agree; when they do not, it reports the rule without a firm verdict.
Not tried (later, if time): log-probability scoring of the verdicts; thinking mode in a background run.

**Follow-up to DL-007 (2 Dec, night): DECIDE by calibrated log-probability.** evals/judge_logprob.py (rules
fixed before the run). qwen writes one token after "Answer:"; the odds of yes / no / unclear are averaged over
3 option orders and divided by qwen's lean on an empty question. STRICT calibrated: judge40c 22/30 (raw 18,
reason 19), judge40b 18/30 (raw 16), judge40 23/30 (raw 21). Calibration helped on all three sets; "no" rose.
Cost: FIND 1 call + 3 calls of 1 generated token (cheaper than "reason").
**Decision:** DECIDE = calibrated logprob. Firm verdict only when its probability >= 0.5; otherwise the answer
states the found rule with both halves. Honest limit: 22 vs 19 is inside the noise of 30 items; it is chosen
because it is at least as good, cheaper, and shows its own uncertainty. The leaderboard decides the rest.
Full story of the night: findings/night_2dec_judge_findings.md. Idea saved there: classify each rule sentence
once per family as statement or instruction, and use NLI only for statements.

**Note (2 Dec, night): the judge must not depend on Analysis.md.** SourceManifest: Analysis.md exists for only
5 Test families; SourceGuide for 16 Test + 3 Train; other families have metadata (.json / .xml), ReadingGuide,
Readme, ProductNotes, a data dictionary (.pdf) and a data guide (.xlsx). Train families have no Analysis.md.
Fresh review cases may have none (O4). gtke.passages already takes any listed documents, but reads only
.md / .txt / .json today: .xml, .xlsx and .pdf guides are needed when we reach those families. LEAN (qwen's
lean on an empty question) is re-measured on a second family before trusting it beyond Dublin.
A trained classifier for DECIDE may NOT be trained on our judge sets (written from Test sources; rule of
24 Nov, thread 36229); a legal version would train on questions written from Train families' guides.

**Follow-up (2 Dec, night): hybrid (NLI on statement rules, else logprob) rejected.** evals/judge_hybrid.py:
judge40c 20 vs 22, judge40b 18 vs 18, judge40 20 vs 23 (logprob alone). Final: DECIDE = gtke.judge_lp.
Details: findings/night_2dec_judge_findings.md.

## DL-008 (3 Dec 2026): The column to calculate on is picked by qwen from a filtered menu

**Problem.** The runner must pick ONE file:column for mean / max / min / range / distinct / top group. The first
real dry run picked DCC Street for a "max" (no numbers), so nothing was computed.

**Fix 1 (code).** For number ways the menu shows only columns that hold numbers or are bands on the card
(gtke.run.numeric). **Fix 2 (code).** compose makes no qwen call when there are no facts and no rules.

**Measured** (evals/column_colab.py; questions by fresh helpers that opened only the card; rules fixed before
the run on the fresh set):

| Method | columns40 (seen) | **columns40b (fresh, decides)** |
|---|---|---|
| qwen, closed menu (1 call) | 31 (numbers 19, groups 12) | **34 (20, 14)** |
| qwen + file hint (card words) | 33 | 34 |
| ms-marco-MiniLM reranker (0 calls) | 27 | 24 |
| split: qwen for numbers, reranker for groups | 34 | 31 |
| bge-reranker-base | 20 | (dropped) |

**Decision.** qwen alone, no file hint (tie with the hint; simpler; the hint is a word list). This is what
gtke.run already does. Lesson: the reranker's lead on group questions in the seen set (15 vs 12) vanished on the
fresh set (11 vs 14): a 40-question set can mislead; decide on unseen questions.
**Known weak spot:** group questions with similar-sounding columns (Condition vs Area, Site_name vs Location).
**Possible later:** drop ID-like columns (nearly all values different) from group menus; a finder false find
can narrow the menu to the wrong file (one question in columns40).

## DL-009 (3 Dec 2026): Plan D: code answers every part; qwen only writes judgement; families by score per hour

**Why.** Submission 2 (Dublin only, 36 answered) scored 0. The answers sat under the right IDs, but most
Dublin questions ask 2-4 things and the path answered one (or none), and qwen attached a true number to the
wrong words (total rows reported as "Street null"). Leaders score 0.89-0.97 with <= 3B models, which points to
code doing nearly all the work. Two attempts to let qwen split questions failed (divide.py, 25 Nov: one piece
for 56 of 60; split_colab.py, 3 Dec: 15/40 exact, single words as parts). Case-level weights (gtke.scoring):
tree families ~22%, PLOS 7.0%, Victoria GTFS 6.5%, SNCF 4.1% for 5 questions.

**Decision.**
1. Every sub-ask of a question is found by CODE: column names from the card, cue phrases for the operation
   (how many / distinct / mean / maximum / percentage / record ...), values from the finder, numbers from the
   question as parameters. Each sub-ask becomes a typed operation on the shared table engine (records.py +
   record_ops.py: count, nulls, blanks, one_of, starts_with, greater, distinct, mean, max with rows, lookup...).
2. Facts are TYPED (metric, column, filter, value, unit, evidence) and the numeric sentences are RENDERED BY
   CODE. qwen never writes a number. qwen only answers judgement parts (judge_lp), citing a document sentence.
3. Documented family rules go on the card (height bands, named screens such as Analysis.md's screening rules,
   optimisation scenarios), never in code.
4. Order of work by score per engineering hour: tree families (Dublin first, it has the tools), then SNCF,
   Victoria GTFS, PLOS, the other tables. Submit every day; the leaderboard is the real evaluation.
5. Splitter and planner experiments stop (kept in the log as rejected).

**Compliance line (thread 35998 #1; O1).** Allowed: operations that compute from the sources at run time with
parameters taken from the question (a record ID, a field name, a filter, a budget). Not allowed: anything that
returns a stored answer string, keys on a Test ID, or fires only on one exact Test sentence. Every judgement
sentence comes from a documentation sentence found at run time. Cue phrases are general English phrasings.

**Fallback ladder.** Tree engine checked against Liverpool trees (Train, gold answers). If a submission still
scores ~0: stop adding families and check the computation against the Train answers. If cue parsing misses many
sub-asks on a fresh made-up set: try qwen-written pandas over the card (plan B) for 2 hours.

## Score record (8 Dec 2026): first non-zero score

| Submission | Public score | What it was |
|---|---|---|
| 6G3dKwrn (17 Nov) | 0 | format probe, all fallback |
| cSdFbzY4 (3 Dec) | 0 | Dublin only (36), rest fallback |
| u9FrBtg9 (4 Dec) | 0 | plan D: Dublin + Montréal + Zürich (79), rest fallback |
| **zovJMnkN (8 Dec)** | **0.1004** | **baseline: all 600 answered** (MiniLM excerpts + 1 qwen call, verdict first, cited evidence) |

**Lesson.** Coverage was the problem: the public score uses a hidden sample, there is no negative marking, and a
fallback line is a guaranteed zero. Same model and readers, answering all 600 instead of 79: 0 -> 0.10.
**Next.** Add code facts to every table question (automatic cards, `python -m gtke.baseline --refresh-facts`, GPU)
and submit that; compare with 0.1004 to measure what code facts add.
