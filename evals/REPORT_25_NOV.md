# Report: choosing the jobs (S3), 24 to 25 November 2026

For Ian. Everything we tried, what worked, what did not, and what you need to decide.
The locked 20 and E1 to E26 have not been run or read.

## In short

1. **The best way so far: qwen lists the jobs (three shuffled menus, two must agree), and a small trained sorter
   (SetFit) catches the claims.** Train 8/9, practice 13/16, fresh 32/40. It gets the main job right in 38 of 40.
2. **9/9 on Train was reached (X5, XV, Y7), but it proves nothing.** Y7 gets 9/9 on Train and 25/40 on fresh questions.
3. **Claims were the biggest hole, and they are mostly closed.** W3 missed 5 of 10. With SetFit, 1 of 10.
4. **What is left is second parts.** Of the 8 fresh questions still wrong, 6 ask for two or three things and one is
   lost or added.
5. **Two things to settle before we build on it:** is training data written by an AI allowed, and does it still work on
   questions nobody has tuned on?

## How we marked

A question is right only if every job is right **and** there is nothing extra. In brackets: the main job is right.

| Set | What it is | How far to trust it |
|---|---|---|
| Train 9 | Zindi's own | Little. We have looked at them too much |
| Practice 16 | Ours, used to fix prompts | Little |
| Fresh 40 | Written by a separate AI agent that had not seen the prompts | Medium. It has now compared about 40 ways, so the best score is partly luck |
| Locked 20 | Written the same way, never run | The judge. One run only |

**Luck:** with 40 questions, a score moves about 6 either way by chance. So 27 and 29 are the same.
32 against 25 (A1) is probably real (9 won, 2 lost: about a 7% chance of luck). 32 against 29 (W3) is not proven
(3 won, 0 lost: 25%).

## All the scores

Model: qwen3.5:2b on the laptop, no thinking, except where it says so. "-" means not run.

| Way | What it is | Calls | Train 9 | Practice 16 | Fresh 40 |
|---|---|---|---|---|---|
| **F4 on W3** | W3, and SetFit: if it says claim, only the claim | 3 | 8 | 13 | **32 (38)** |
| **F4 on S1** | the same on S1 | 1 | 8 | 12 | **32 (36)** |
| M4 on S1 / W3 | the same with a simpler sorter (frozen MiniLM) | 1 / 3 | 8 / 8 | 12 / 13 | 32 / 31 |
| M5 on S1 / W3 | MiniLM or the downloaded sorter says claim | 1 / 3 | 8 / 8 | 11 / 12 | 32 / 31 |
| F3, M3 on W3 | the claim is added to the other jobs | 3 | 8, 8 | 13, 13 | 28, 29 |
| Z4 / Z3 | downloaded sorter for claims, on W3 | 3 | 8 / 8 | 12 / 13 | 30 / 30 |
| **W3** | three shuffles, two must agree (your idea) | 3 | 8 | 13 | 29 (34) |
| **S1** | one shuffle | 1 | 8 | 12 | 29 (32) |
| S2, S3, S4, S5 | other shuffles | 1 | 7, 7, 8, 6 | 12, 14, 11, 13 | 27, 23, 23, 26 |
| XV | three menus with shop examples, two agree | 3 | 9 | 14 | 29 (33) |
| X1 / X5 / X7 | one menu with shop examples | 1 | 6 / 9 / 8 | 13 / 13 / 13 | - / 26 / - |
| A4 / A5 / A6 / A7 | claim job called "judge"; judge first; extra rule; upside down | 1 | 7 / 7 / 7 / 8 | 11 / 13 / 10 / 12 | 27 / 26 / 27 / 27 |
| V1 | A4, A5, A7, two agree | 3 | 8 | 14 | 27 (32) |
| W5 / W5b / Y7 | five or seven menus | 5, 5, 7 | 8 / 7 / 9 | 12 / 12 / 13 | 26 / 24 / 25 |
| V2 / V3 | two menus: either / both | 2 | 6 / 7 | 11 / 11 | 23 / 25 |
| A1 | what they want, how, job | 1 | 7 | 11 | 25 (30) |
| A2 / A3 | no "how" / says how many first | 1 | 6 / 5 | 11 / 13 | - |
| H1 / HV | some randomness / three votes | 1 / 3 | 6 / 8 | 9 / 10 | 24 / 26 |
| GV (G1) | plain sentences instead of job names | 3 (1) | 3 (1) | 8 (8) | 22 (16) |
| J1 to J4 | claim asked first, on its own | 2 to 5 | 2 to 5 | 2 to 6 | 12 to 20 |
| Z5 | downloaded sorter reads qwen's own sentences | 3 | 6 | 7 | 19 |
| Z1 / Z2 | downloaded sorter alone | 0 | 5 / 4 | 5 / 5 | 13 / 10 |
| L4 (L1 to L6) | letters, by probability | 1 | 3 (2 to 5) | 6 (5 to 7) | 12 |
| K1 | the model's own tool calling | 1 | 1 | 5 | 8 |
| B1 / B2 | first word, by probability | 1 | 5 / 5 | 6 / 6 | - |
| C1 / C2 | function calls as JSON / as a line | 1 | 3 / 1 | 7 / 5 | - |
| D1 | sentence with blanks | up to 5 | 5 | 4 | - |
| smolW3 | SmolLM3-3B, three shuffles | 3 | 7 | 11 | 17 |
| smolX5 | SmolLM3-3B, shop examples | 1 | 4 | 15 | 24 |
| smolS3 (best without examples) | SmolLM3-3B, one shuffle | 1 | 3 | 7 | 22 |
| smolA4, A5, A7, S1, S2, V1 | SmolLM3-3B, the rest | 1 to 3 | 3 to 6 | 7 to 11 | 15 to 18 |
| T1 | qwen with thinking | 1 | 0 | 3 | - |

**Train with the Context shown too:** A5 7, A7 8, V1 8, W5 9. Almost the same as without.

Earlier: embedder (EmbeddingGemma) 5/9 against the model's 6/9 on the same sentences. List first, then choose: 7/16.

## SetFit and the other sorters

Trained on 220 short examples (20 for each job) written by a separate AI agent, with nothing from our cities, Train or
Test. Tested on the 38 practice and fresh questions that have one job.

| Sorter | Right job | Claims found | False alarms |
|---|---|---|---|
| qwen's own first choice (A5) | 29/38 | 3/8 | - |
| MiniLM, not adjusted, on the question | 21/38 | 6/8 | 0 |
| MiniLM, not adjusted, on qwen's sentence | 27/38 | 5/8 | 0 |
| **SetFit on the question** | **29/38** | **8/8** | **0** |
| SetFit on qwen's sentence | 30/38 | 5/8 | 0 |

- SetFit trains in about 2 minutes on the laptop. The first run failed (a package was missing); this is the second.
- SetFit alone, with no qwen: the main job is right in 8/9 Train, 14/16 practice, 29/40 fresh. It can name one job only.
- All three sets together: 14 claim questions. **9 of 9** that ask only for a claim are found. Of the 5 that also ask for
  something else, it finds 1. It called a claim on 0 of the 51 other questions.
- The downloaded sorter (deberta zero-shot, MIT) finds 4 of 10 fresh claims, with no training and no false alarms.

## Claims: the story

| Who | Claims right, out of 8 |
|---|---|
| qwen | 3 |
| Second reader (an AI agent, not Phestus) given only qwen's sentence | 3 |
| SetFit, given the question | 8 |

When qwen gets a claim wrong, **its own sentence is already wrong**. It hears "can we print that London is just under
half?" and plans a sum. So asking qwen again did not help (J1 to J4 made it worse). Reading the question itself did.

## Which jobs get mixed up (fresh 40)

| Job | Wanted | W3 misses | F4 on W3 misses |
|---|---|---|---|
| count | 13 | 1 | 1 |
| compare | 11 | 1 | 1 |
| claim | 10 | 5 | 1 |
| look_up | 9 | 3 | 3 |
| divide, add | 5 | 0 | 0 |
| days, distance, area, repeats, missing | 5 | 0 | 0 |

Jobs with only one question say very little.

**The 8 still wrong:** B2, B3 (one job, wrong one) and B17, B18, B33, B35, B36, B38 (a second part lost or added).
B17 "the tally and the share" and B18 "are they right? ... and the percentage change" are typical.

## What we learned

| Finding | Why we say so |
|---|---|
| Ask for the list, the sentence and the job in one call | A1 beat listing first (7/16) and leaving out the sentence |
| The menu order moves the score a lot | Five shuffles: 23 to 29 out of 40 |
| Three votes is enough | W5 and Y7 are worse than W3. So are two menus |
| A vote is not better than a lucky single menu | S1 and W3 both get 29. But we could not know S1 was lucky beforehand, so W3 is safer |
| Code-like ways do badly on this model | Tool calling, function calls and letters are the worst |
| Shop examples do not help overall | Same 29. They help claims (2 missed, not 5) and hurt other jobs. Left out, as you asked |
| A different model is not the answer | SmolLM3 without examples is far behind qwen, and is over 3.00B |
| Asking the claim alone first is harmful | J1 to J4 |

**Thinking was not really tested.** It stopped at the 1,500-token limit on 22 of 25 questions, before answering.
That needs a GPU and more room, and 1,500 tokens is already a sixth of our 9,000.

**SmolLM3, fair warning:** we used prompts shaped on qwen. It mostly fails on counting (misses 10 of 13). Better prompts
might help it. But a bigger limit question (O3) stands in the way.

## Mistakes to know about

- T1's 0/9 is a token limit, not a bad model. Do not read it as "thinking fails".
- SetFit failed the first time, and the plain sorter's numbers were printed first.
- **F4 was built after we saw SetFit find 8 of 8 claims, most of them in these same fresh 40.** So its 32 is flattered. F6 (keep
  qwen's list if it already has the claim) was also thought of after. It scores the same.
- Both the fresh 40 and SetFit's 220 examples were written by AI agents (different ones, blind). They may sound alike,
  which could flatter SetFit.
- The labels were not checked by Phestus. The second reader was an AI agent standing in.

## Where DL-004's rule puts us

The rule: 80% or more, continue. 50 to 80%, one round of fixes and 20 new questions. Under 50%, stop.

F4 on W3 has 32/40 = **80%**, right on the line, on a set we have compared about 40 ways on. I would not call that a pass
yet. The locked 20 decides it.

## My recommendation

1. **Pick F4 on W3 as the way to continue with.** Open nothing yet.
2. **You and Phestus write about 100 training examples yourselves** (claims first), so that the training data is ours and
   not an AI's. If you do this, point 3 no longer matters.
3. **Ask Zindi** if training a label-only sorter on sentences written with an AI assistant is allowed. O15 allows the
   sorter and asks for its training data to be documented; it does not say this.
4. **Retrain, then run the locked 20 once.** 16 or more out of 20: continue to the next piece. 10 to 15: one round of fixes.
5. **Do not polish this further.** Two questions in 40 is worth less than the stages not started: which file, field and
   condition, then claims (S4), then writing the answer. We still have no question answered end to end. 18 days left.
6. **Second parts:** leave them. A wrong list can also be caught later by code, because a job that the files cannot do is refused.

## For you to decide

- F4 on W3, or F4 on S1 (1 call instead of 3, same 32, slightly worse main job)?
- The training data: yours, or the AI's, after asking Zindi?
- Do you want the sorter to be part of the plan? If yes, it needs a DECISIONS_LOG entry and a line in DEPENDENCIES
  (MiniLM, Apache 2.0; setfit, Apache 2.0). Nothing has been added yet.

## How to see it yourself

```bash
.venv/bin/python evals/confusion.py all
.venv/bin/python evals/confusion.py F4onW3 blind
outputs/setfit_env/bin/python evals/setfit_claims.py      # trains SetFit (2 minutes) and prints the claim table
```
