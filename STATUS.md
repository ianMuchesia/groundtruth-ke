# Status (updated by Claude while Ian is away)

**Wed 09 Dec 08:12**: refresh run started on the laptop (continuing from question 61 of 600).

What it does: for each question, code computes exact numbers where it can (tree cards + automatic cards);
only those questions are re-asked to qwen with the numbers; all others keep their 0.1004 baseline answer.

| Milestone | Time | Note |
|---|---|---|
| started | 08:12 | from 60/600 (Colab did the first 60 overnight) |
| restarted with a fix | 08:13 | it sat 30 min on one question (a 139 MB table); now each question's code step has a 2-minute limit and every answer is saved at once |
| 100/600 | 08:18 | 104 checked, 17 re-asked with facts so far (Colab + laptop); no errors |
| 200/600 | 08:38 | 36 re-asked with facts so far; no errors |
| 300/600 | 08:58 | 53 re-asked with facts so far; no errors; halfway |
| 400/600 | 09:24 | 71 re-asked with facts so far; no errors |
| 500/600 | 09:34 | 80 re-asked with facts so far; no errors |
| **DONE** | 09:51 | 600/600; 94 questions re-asked with code facts (41 automatic cards, 53 tree cards); valid, 243 KB, no fallback lines |

The submission file stays on the laptop (`outputs/baseline_refresh.md`), never on GitHub.

## Ready to submit (when you are at the laptop)

File: `outputs/baseline_refresh.md` (validated, every Test ID once, 243 KB, no fallback lines).

Zindi comment:
```
Baseline + code facts: 94 questions re-asked with exact numbers (tree cards + automatic table cards). All 600 answered.
```

Compare with the baseline's 0.1004: higher = code facts add marks, push them to more families.

What changed vs the 0.1004 file, checked by reading answers:
- Montréal-Nord rows: old "158 rows" (wrong) -> new 11,158 rows, 11,009 distinct key combinations.
- blank vs <= 0 diameters: old "no records" -> new 140 blank, 383 at or below zero.
- DCC Species: new 518 distinct labels, 152 rows with no label.
Known weak spot: qwen sometimes contradicts the fact in its own sentence or flips a verdict; the fact sentence
always comes first and is right.
Bug found and fixed during the check: a distinct count was filtered by its own "no label" condition (1 question redone).
