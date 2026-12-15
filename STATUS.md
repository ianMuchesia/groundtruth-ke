# Status

**15 Dec 2026: competition closed.** Best score **0.1223** (NYVwW8rU). Official results: 31 Jan 2027.
The coverage check was stopped at 428/600 on 11 Dec and never submitted.
**Read the lessons: [docs/POSTMORTEM.md](docs/POSTMORTEM.md)**

Everything below is the old log, kept as it was.

---

**Fri 11 Dec 03:15**: coverage check running on the laptop (all 600, about 40 s each, ~7 hours).
One more qwen call per question: "which parts did the answer miss?" A 1-2 sentence addition is appended to the 0.1223
answer only when code accepts it (no new numbers, no Yes/No, not "sources do not show", not a repeat).
In an 8-question try, 6 of 8 found nothing missing or were blocked by the guards. Expect a small change, either way.
The 0.1223 answers are never rewritten. Result file: `outputs/coverage_submission.md` (made when done).


**Thu 10 Dec 15:35**: Colab ran out of credits after **230/600** of the bigger-context run (0 errors).
The other 370 are running on the laptop (smaller prompt: 24 excerpts, 12,000 characters, about 2 min each,
roughly 13 hours). Progress rows are added below.

**Superseded, see DONE row:** `outputs/big230_plus_base.md` (valid, 244 KB, no fallback lines) = 230 bigger-context answers
plus the 0.1004 answers for the other 370. Zindi comment:
```
Bigger context (40 excerpts, 16k tokens, question never cut off) on 230 questions; the other 370 as in the 0.1004 baseline.
```
Higher than 0.1004 = more source text helps; the full file follows when the laptop finishes.

| Laptop run | Time | Note |
|---|---|---|
| started | 15:35 | 370 left |
| 320/600 | 20:39 | laptop was switched off; resumed from 320 (nothing lost). Ready now: `outputs/big320_plus_base.md` (320 new + 280 from 0.1004, valid, 243 KB). Full 600 about 02:00 |
| **DONE** | 02:48 (11 Dec) | 600/600, 0 errors. **`outputs/baseline_big.md`** valid, 246 KB, no fallback lines, no trimming |


**Wed 09 Dec (earlier)**: code-facts upload scored **0.0807** (baseline was **0.1004**). Back to the plain baseline; one change per upload.

## Scores

| Upload | Score | What it was |
|---|---|---|
| zovJMnkN | 0.1004 | plain baseline, 600 answered |
| Lk8ykocF | 0.0807 | baseline + code facts on 94 questions |
| gsFnNejt | **0.1101** | bigger context (question never cut off) on 420 questions + 0.1004 answers for 180. more source text helps |
| NYVwW8rU | **0.1223** | bigger context on all 600. **Best. Selected final 1** (final 2 for now: gsFnNejt) |

## Why the code-facts upload dropped (10 of the 94 checked against the source data)

| Kind of code fact | Questions | Verdict |
|---|---|---|
| Hand cards (Dublin, Montréal, Zürich trees) | 53 | Dublin checked in the data: **right and better** than the baseline (e.g. 15,962 rows, 15,824 distinct IDs, 22 repeated, 138 rows dropped; baseline said "no duplicates") |
| Automatic table cards | 41 (27 buildings_energy, 8 transport, 6 greenery) | **Nonsense** (e.g. "1 of 13 records where column0 is April" replaced a baseline answer that had real numbers from the table) |

Two more things that make the A/B less clean:
- To fit 250 KB, that file also **cut the evidence of 407 of the 506 unchanged answers** to 120 characters ending in "...".
- buildings_energy lost 27 answers to bad facts, and each domain counts equally in the score.

## Bug found in the 0.1004 setup (fixed, commit f21f583)

Some prompts were far longer than qwen's 8,192-token limit; one was 104,000 characters. Ollama cuts the **front** of a
too-long prompt, so qwen never saw the question and answered something else.
Fix: each excerpt is really capped, and excerpts are dropped until the prompt fits. Tests: 222 pass.
How many of the 600 were hit (scan done 10 Dec): **14 questions** had prompts over 32,000 characters (the largest
99,544), so qwen never saw their question. The other 586 fit. The fix gives those 14 a real attempt.

## Next upload: plain baseline with a bigger context (nothing else changed)

The laptop cannot do it: its Ollama stops at 8,192 tokens, and one 8k prompt took 6.5 minutes. It runs on **Kaggle**.

1. Kaggle > Datasets > New, **private**, name `gtke-data`: upload `SourceMaterials.zip`, `Test.csv`, `SourceManifest.csv`.
2. Import `notebooks/kaggle_big_context.ipynb` (File > Import notebook).
3. Settings: GPU T4 x2, Internet On, Add-ons > Secrets `GTKE_TOKEN` on, Add Input `gtke-data`.
4. **Save Version > Save & Run All**. It keeps running when the browser closes; about 2 hours (estimate).
5. Output tab: download `baseline_big.md`, submit with:
```
Plain baseline, bigger context: 40 excerpts, 16k tokens, prompts fitted so the question is never cut off. No code facts.
```

Then: a second "did I answer every part?" call (one change per upload).
Maybe later: the baseline plus **hand-card facts only** (they looked right), with no evidence trimming.
