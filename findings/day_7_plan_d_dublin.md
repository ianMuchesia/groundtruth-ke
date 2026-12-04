# 3-4 Dec 2026: plan D on Dublin, submission 3 ready (written while Ian was away)

## What to submit

`outputs/submission_3.md` (validated: every Test ID once, 115 KB). Dublin only; the other 564 questions keep the
fallback. Suggested Zindi comment:

```
S3 plan D: Dublin 36, every part computed by code, rule quotes without Yes/No. Rest fallback.
```

Kept for comparison (all in outputs/, git-ignored):
- `submission_3_with_verdicts.md`: the same file WITH firm "Yes:" / "No:" on 9 judgement parts.
- `submission_3_first.md`, `submission_3_second.md`: the two earlier runs of the night.
- `submission_2.md`: the version that scored 0.

## What changed since submission 2 (scored 0)

| | submission 2 | submission 3 |
|---|---|---|
| parts of a question answered | one (or none) | every part the parser finds (67 facts on 36 questions; 3 sub-asks failed; 2 questions with no fact) |
| who writes numbers | qwen (rejected 14 times by the checker) | code only (typed facts, DL-009) |
| judgement | qwen's sentence | quoted documentation rules (top 2), no firm Yes/No |
| qwen calls per question | 1-7 | 0-4 |

Examples of parts now answered (checked by reading the facts, against what each question asks):
- a count and its percentage of all rows, then the percentage among rows with a recorded value (both
  denominators named);
- a raw mean and the mean after a positive-only filter, and the number of rows removed;
- trim-aware blank count vs JSON-null count ("give both counts");
- one count per excluded group plus the records left;
- per-place counts and means when two places are compared;
- record lookups by Tree_code; columns of an export; duplicate IDs and rows a dedup would discard.

## What is still weak

- **Judgement on real questions.** FIND picked a fitting rule for about half of the 23 judgement parts (it was
  83% on made-up single questions). Firm verdicts were sometimes plainly wrong (e.g. "Yes" to silently changing
  a stored value), so verdict words are switched off (`run.VERDICT_WORDS = False`) until the judge is measured on
  realistic multi-part questions.
- Not computed yet: the 2-street budget optimisation, the circle-area exercise, the case-split explanation
  ("why searching one spelling gives fewer"), band upper bounds.

## How to read the score

All other families score 0, so: **Dublin share of marks ~ score / 0.0625**. Submission 2 was 0.
If submission 3 is still ~0: the problem is the answer form or the marker's expectations, not missing parts;
next step would be checking our answers against the 9 Train gold answers (DL-009 fallback ladder).

## Commits of the night (branch evals)

DL-009 + docs/PLAN_D.md; asks.py + facts.py (+ tests); runner on plan D; judge gets the full question; columns
standalone; each/compare per value; no headings in the rule library; top-2 rule quotes; verdict words off.

## 4 Dec: submission 4 (Dublin + Montréal + Zürich) — the one to submit

`outputs/submission_4.md` (validated, 79 questions answered, the rest fallback). Suggested Zindi comment:

```
S4 plan D: Dublin 36 + Montréal 24 + Zürich 32; every part by code, rule quotes, no Yes/No; no guessed numbers.
```

| Family | Answered | Facts by code | Judged | Max qwen calls |
|---|---|---|---|---|
| Dublin | 36 | 65 | 23 | 4 |
| Montréal | 24 (some honest "not analysed") | 14 | 19 | 5 |
| Zürich | 32 (13 honest "not analysed": geometry, ID prefixes) | 16 | 20 | 9 |

- New since submission 3: Montréal and Zürich cards; operations for column pairs, <= 0, splits, complete pairs,
  thresholds; pypdf (Montréal dictionary read by the judge).
- Removed: the old fallback path. It answered 13 questions it could not compute with wrong-meaning numbers
  ("max of objid" for a crown area). Those now get the honest fallback line. Kept for comparison:
  `submission_4_old_path.md`.
- Reading the score: Dublin 6.25% + Montréal 4.17% + Zürich 5.56% = 16% of the total is in play.
