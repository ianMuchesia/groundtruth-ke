# Evals: where we are, and how to continue from another laptop

Written 25 Nov 2026. For Ian, Phestus, or a new Claude session on another machine.

**The queue is done. The full results are in [REPORT_25_NOV.md](REPORT_25_NOV.md). Read that first.** The short version:
W3 plus a small trained sorter (SetFit) for claims gets 8/9, 13/16 and 32/40. The main job is right in 38 of 40.

## The one thing we are testing

The model reads a question and says which **jobs** it needs: look_up, count, repeats, missing, days, area,
distance, add, compare, divide, true_or_false. It does not answer anything. Code does the work afterwards.

## Where to look

| What | Where |
|---|---|
| Scores as they come in from the home laptop | branch `home-progress`, file `PROGRESS.md` (final, 25 Nov) |
| Every result, question by question (Train: marks only) | branch `home-progress`, folder `results/` |
| All the ways of asking | `evals/lab.py` |
| The same ways with another model | `evals/lab_smol.py` |
| Score table, and which jobs get mixed up | `evals/confusion.py` |
| Decision this belongs to | `docs/DECISIONS_LOG.md`, DL-004 |
| What each test means | comments in `evals/lab.py` |

## Scores on the morning of 25 Nov (qwen3.5:2b on the home laptop, no thinking). For all of them see the report

A question is right only if every job is right and none is extra.

| Way | Calls | Train 9 | Practice 16 | Fresh 40 |
|---|---|---|---|---|
| A1: one call, the model says what they want, how, then the job | 1 | 7 | 11 | 25 |
| A4: the same, claim job called "judge" | 1 | 7 | 11 | 27 |
| S1: menu shuffled once | 1 | 8 | 12 | 29 |
| W3: three shuffles, jobs that two agree on | 3 | 8 | 13 | 29 |
| XV: three menus with shop examples, two must agree | 3 | 9 | 14 | 29 |
| Y7: seven menus vote | 7 | 9 | 13 | 25 |
| Claim asked separately first (J1 to J4) | 2 to 5 | 2 to 5 | 2 to 6 | 12 to 20 |
| Plain sentences instead of job names (GV) | 3 | 3 | 8 | 22 |
| Model writes function calls (C1, C2) | 1 | 3, 1 | 7, 5 | not run |
| Sentence with blanks (D1) | up to 5 | 5 | 4 | not run |

How to read it:
- **9/9 on Train is not proof.** Y7 gets 9/9 and only 25/40 on fresh questions.
- **25, 27 and 29 out of 40 may be the same.** With 40 questions, luck alone moves a score by about 6 either way.
- **We have now compared about 25 ways on the fresh 40,** so the best score is partly luck. The locked 20 is the judge.
- We are around 65 to 72%. DL-004 says 50 to 80% means one round of fixes, then fresh questions.
- **Biggest hole: claims** ("can I say that...?"). W3 misses 5 of 10. Counting is nearly solved: it misses 1 of 13.
- The shop examples (XV) miss only 2 of 10 claims, but get other things wrong, so the total is the same.
  Ian does not want examples in prompts. They were measured so that we know, not approved.

## Continue on a GPU (Colab)

`Runtime > Change runtime type > T4 GPU`. `GTKE_TOKEN` is already in Colab Secrets. It can only read.
Not tried on Colab yet; the code itself needs nothing but Python and Ollama.

```python
# 1. Get the code. The token is never printed and never saved on the machine.
import base64, subprocess
from google.colab import userdata
key = base64.b64encode(f"x-access-token:{userdata.get('GTKE_TOKEN')}".encode()).decode()
done = subprocess.run(["git", "-c", f"http.extraHeader=Authorization: Basic {key}", "clone", "-q", "-b", "evals",
                       "https://github.com/ianMuchesia/groundtruth-ke.git"], capture_output=True)
print("got the code" if done.returncode == 0 else "clone failed: check GTKE_TOKEN in Secrets")
```
```python
# 2. Ollama and the models
!apt-get -qq install -y zstd >/dev/null; curl -fsSL https://ollama.com/install.sh | sh
import subprocess, time
subprocess.Popen(["ollama", "serve"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(5)
!ollama pull qwen3.5:2b
!ollama pull hf.co/ggml-org/SmolLM3-3B-GGUF:Q8_0
```
```python
# 3. Run. Always name the sets: practice, blind. (train needs Train.csv, see below)
%cd /content/groundtruth-ke
!mkdir -p outputs && python evals/lab.py A4 S1 S2 S3 W3 practice blind
!python evals/lab_smol.py smolA4 smolS1 smolS2 smolS3 smolW3 practice blind
!python evals/lab.py T2 practice blind          # thinking with 5,000 tokens. T1 (1,500) is too short to finish
!python evals/confusion.py all
!python evals/confusion.py W3 blind
```
```python
# 4. Keep the results: they disappear when Colab closes
from google.colab import drive; drive.mount('/content/drive')
!mkdir -p /content/drive/MyDrive/gtke && cp -r outputs /content/drive/MyDrive/gtke/outputs_$(date +%d%b_%H%M)
```

- For Train, copy `Train.csv` from your own Drive to `data/Train.csv`. Never commit it.
- A GPU can give slightly different replies from a laptop. Run qwen W3 again there before comparing.
- Colab cannot push (read-only token, on purpose). Push from the work laptop: clone, `git switch evals`,
  change, commit, `git push`. The home laptop pushes only to `home-progress`, so the two never collide.
- Another model: `LAB_MODEL=name LAB_TAG=mine python evals/lab_smol.py mineA4 practice blind`.

## Continue on a GPU (Kaggle), used from 2 Dec

Settings: Accelerator **GPU T4 x2**, Internet **On**. Add-ons > Secrets: `GTKE_TOKEN` (same read-only token),
switched on for the notebook. Private files (made from competition files, never in git) go in a **private
Kaggle Dataset** (Add Input > Upload), e.g. `gtke-private` with `dublin_passages.json` and `judge40.json`.

```python
# 1. Get the code. The token is never printed.
import base64, subprocess
from kaggle_secrets import UserSecretsClient
key = base64.b64encode(f"x-access-token:{UserSecretsClient().get_secret('GTKE_TOKEN')}".encode()).decode()
done = subprocess.run(["git", "-c", f"http.extraHeader=Authorization: Basic {key}", "clone", "-q", "-b", "evals",
                       "https://github.com/ianMuchesia/groundtruth-ke.git", "/kaggle/working/groundtruth-ke"], capture_output=True)
print("got the code" if done.returncode == 0 else "clone failed: check GTKE_TOKEN in Add-ons > Secrets")
```
```python
# 2. Ollama and qwen
!apt-get -qq install -y zstd >/dev/null; curl -fsSL https://ollama.com/install.sh | sh
import subprocess, time
subprocess.Popen(["ollama", "serve"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(5)
!ollama pull qwen3.5:2b
```
```python
# 3. Private files, then the test
%cd /kaggle/working/groundtruth-ke
!mkdir -p outputs && cp /kaggle/input/gtke-private/*.json outputs/ && ls outputs
!python evals/judge_colab.py
```

## Look at the home results on the work laptop

```bash
git clone https://github.com/ianMuchesia/groundtruth-ke.git && cd groundtruth-ke
git switch evals
git fetch && git restore --source=origin/home-progress -- results/ && mkdir -p outputs && cp results/*.json outputs/ && rm -r results
python3 evals/confusion.py all            # every score
python3 evals/confusion.py W3 blind       # which jobs W3 mixes up
```

On the same machine, running a way again overwrites the copied result with yours. Give your own runs a `LAB_TAG`
if you want to keep both, for example `LAB_MODEL=qwen3.5:2b LAB_TAG=gpu python3 evals/lab_smol.py gpuW3 practice blind`.

## The architecture plan

Agreed plan: `docs/ARCHITECTURE_DECISIONS.md` (D1 to D13). Code finds and computes; the model only plans and explains.

```
question + Context
   |
 1 code finds exact names, IDs, dates, files in the question          (D3)
   |
 2 READ THE QUESTION  <-- we are here (S3, DL-004)
   |   which jobs are needed: list of jobs from the menu              this folder
   |   which place or thing, which field, which condition             partly tested (DL-001)
   |
 3 code checks the plan against the real files; one repair call       (D3)
   |
   +-- 4a code does the sums and keeps the receipt                    done: src/gtke, 9/9 Train with plans we write
   +-- 4b claims: find the sentence in the guides, then judge         not started (D4, stage S4)
   |
 5 model writes the answer from the facts                             not started
 6 code checks every number; if it fails, one retry, then a sentence  not started (D7)
   made by code
 7 code writes the evidence and the submission file                   writer and validator done; evidence not joined up
```

| Stage | State |
|---|---|
| S0 validator, writer, budget, scoring | done |
| S1 tables and records | done |
| S2 maps | done, 9/9 Train with hand-written plans |
| **S3 the model writes the plan, then the answer** | **now: the first piece, choosing the jobs** |
| S4 claims | not started. About a fifth of the score |
| S5 linked questions, S6 transit, S7 documents, S8 raster, S9 3D, S10 images | not started |
| S11 full run in the container | not started. Deadline 13 Dec |

Budget: 15 calls and 12,000 tokens allowed for each question. We stop at 12 and 9,000.

**Proposals, not decided** (Ian decides, then it goes in DECISIONS_LOG):
- Reading the question: W3 (three calls) or S1/A4 (one call), whichever the locked 20 supports.
- Claims: SetFit on the question finds 9 of 9 plain claims. Not decided: whose training examples (see the report).
- Do not polish job choosing for long. Each later stage is worth more than 2 questions in 40,
  and no question is answered end to end yet.

## What to try next, in this order

1. **Thinking on a GPU** (T2). The laptop test ran out of room, so we know nothing yet.
2. **Write about 100 training examples ourselves** for the sorter, claims first. Nothing from Train or Test.
3. **30 to 40 new fresh questions**, written by a person who has not seen the prompts.
4. **Choose one way, then open the locked 20 once.**
5. **Let the files decide.** When two jobs are possible, check which one the files can actually answer.

Done, not worth repeating: SmolLM3 (17/40 against qwen's 29/40 with W3), tool calling, letters, asking claims first.

## Rules

- **Do not open or run `locked20.json`, or E1 to E26 in `questions30.json`,** until Ian has picked the final way.
- No Test questions in any eval, example, prompt or training set. No hard-coded answers.
- Competition data stays off GitHub. Tokens only in Colab Secrets.
- Fix the settings before looking at the score. Change one thing at a time.
- Prompts in short plain English. No examples, no keyword rules taken from practice questions.
- Outside data must be proposed to Zindi by 30 Nov (O7). Send it today if we want it.
- With Ian: small steps, simple English, tables, show progress, commit at milestones.
