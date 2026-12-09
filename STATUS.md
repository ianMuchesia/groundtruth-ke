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

The submission file stays on the laptop (`outputs/baseline_refresh.md`), never on GitHub.
