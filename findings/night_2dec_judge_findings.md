# Night of 2 Dec 2026: the judge struggle

A long night. Six designs for one small step: deciding yes / no / cannot tell on the judgement half of a
question. Recorded so we remember what failed, why, and what finally worked a little.

## The problem

20 of the 36 Dublin Test questions have a judgement part ("can we call this...?", "does that prove...?").
The rule that answers it sits in the family's documents (Analysis.md, SourceGuide.md, two metadata records),
cut into 86 numbered sentences. The judge must say yes / no / cannot tell, and point to the sentence.

Two jobs inside: **FIND** the right sentence, and **DECIDE** the verdict.

## Test sets

Three sets of 40 made-up questions (judge40, judge40b, judge40c), each written by a fresh helper that opened
only the numbered passages; file logs checked. 10 each of yes / no / partly / cannot tell. Kept in outputs/
(made from competition files, never in git). STRICT = right on the 30 yes / no / cannot tell items.
Warning from the Opus review: with 30 items, about +-5 questions is noise.

## What we tried, in order

| # | Design | Result | What we learned |
|---|---|---|---|
| v1 | one call: all 86 sentences, 4 verdicts + sentence numbers, 3 votes | 22/40 verdicts, sentences 26/30 | finding works; my prompt "is it supported?" confused "we did X, ok?" questions |
| v2 | one call: verdict + caveat box + sentences | fresh set 24/40, sentences **11/30** | three jobs in one reply is too much for a 2B model; the caveat box was ticked almost always |
| v3 | split: call 1 FIND, calls 2-3 DECIDE from only those 3 sentences | FIND **25/30** on a fresh set (solved); DECIDE 16/30 | the trace showed qwen flipping its verdict when only the option order changed: guessing |
| v3.1 reason | DECIDE writes "rule" and "did" before the verdict | **19/30**, disagreements 23 -> 5 | thinking on paper makes it steady, but it says "yes" to confident wrong claims (sycophancy) |
| v3.2 yesno | DECIDE with only yes / no | 6/30, 32 of 40 calls disagree | with two options it just picks the first one listed |
| think | qwen thinking mode | unfinished: 30-45 min on a T4 | too slow to test tonight; run in the background some day |
| NLI | qwen rewrites the question as a statement; DeBERTa-v3 NLI cross-encoder decides | 13/30 (gold rules: 12-16) | **task mismatch**: most rules are instructions ("average only records with a band"); NLI checks if one statement states another, not if an action follows a rule. Also shortcuts on shared words, and rewrites that flipped the meaning |
| **logprob** | qwen writes ONE token; we read the odds of yes / no / unclear, average 3 option orders, divide out its lean on an empty question (calibration, Zhao et al. 2021) | **judge40c 22/30**, judge40b 18/30, judge40 23/30 | best so far; calibration helped on every set (+4, +2, +2) and lifted "no" (1->5, 1->4, 4->6); cheapest too (3 calls of 1 token) |

## Lessons

1. **A 2B model extracts well and chooses badly.** FIND (point at a sentence) reached 83%. Choosing a verdict
   under a confident question did not. Same lesson as SetFit beating qwen at catching claims (Nov).
2. **One job per call.** Splitting FIND from DECIDE took FIND from 11/30 to 25/30.
3. **A pick hides uncertainty; odds show it.** Reading log-probabilities lets us see when qwen does not know,
   and cancel the option-order bias with arithmetic instead of hope.
4. **Check that a model's training task matches yours.** NLI is built for statement vs statement. Analysis.md
   is mostly instructions. Rule application is not entailment.
5. **Measure fast, explain the failure, decide.** NLI was built, measured and dropped in about an hour.
6. **Small test sets lie.** 19 vs 22 out of 30 is inside the noise. Prefer cheap checks that need no labels
   (order flip rate: 13-17 of 40 here) and, in the end, the leaderboard.
7. **Write the answer so a shaky verdict costs less.** When unsure, state the found rule and give both halves
   ("can be reported as recorded entries, not as living trees, because [3]") instead of betting on one word.

## New idea from tonight (Ian)

Analysis.md has two kinds of sentences: **instructions** ("average only records with a band") and
**statements** about what the data is ("not a census of living trees"). NLI fits statements, not instructions.
So: classify each RULE sentence once per family (statement or instruction; the rules are fixed, so this costs
0 calls at answer time; code can do much of it from limiting words like "only", "exactly", "not"), and use
NLI only where the rule is a statement. Instructions go to logprob DECIDE, or to code when the action can be
checked exactly (Opus idea: procedure questions settled by code against the card).

## Decision at the end of the night

DECIDE = **logprob, calibrated** (DL-007 follow-up). FIND unchanged. Firm verdict only when its probability is
0.5 or more; otherwise the answer states the found rule with both halves. Next: join the path and submit, so
the leaderboard (the only measure on the real question mix) can judge the judge.

## Last test of the night: Ian's statement / instruction hybrid

evals/judge_hybrid.py (rules fixed before the run). Rules tagged by spaCy grammar (0 qwen calls; a qwen call
per rule would be charged to every question, O9): 77 statements, 9 instructions (all 40 metadata lines count
as statements; Count / Average / Report / Attribute were misread as nouns). NLI decided only when a found rule
was a statement and NLI was strong (>= 0.8); otherwise the calibrated logprob verdict.

| Set | logprob alone | hybrid |
|---|---|---|
| judge40c | 22 | 20 |
| judge40b | 18 | 18 |
| judge40 | 23 | 20 |

NLI fixed 12 verdicts and broke 14. It turns almost everything into "no" (false contradictions, e.g. "How
many trees did DCC plant in 2024?" -> no). But it caught the date / scope traps logprob missed ("metadata
modified 1 May, so all trees surveyed that day?" -> no). Lesson: the idea is right in spirit (statements and
instructions need different tools), but NLI is a "no"-happy detector, not a judge. Rejected; logprob stays.
Possible later: NLI only as a date / scope trap detector, measured on a NEW set (these three are now seen).
