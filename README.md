# groundtruth-ke

Evidence-grounded municipal question answering with one small open-source LLM, for the
**Zindi GenAI for Good Challenge: Cities Edition (Phase 1)**.

**Idea:** code finds and computes every number; the model only plans and explains;
every number in an answer is traceable to a source file, sheet, cell, record or page.

**Status:** stage S0 complete (submission validator and writer, score calculator, budget guard,
Train regression test). Next: S1, the table reader with receipts.

## Setup

Requires Python 3.11+ on Linux.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-lock.txt
```

## Data (not in this repository)

Download from the competition's Data page and put everything in `data/`:

```
data/
  Train.csv  Test.csv  SampleSubmission.md  SourceManifest.csv  AllowedDatasets.csv
  SourceMaterials.zip      (Zindi may name it SRC_535ab8cab643__3dbag_page_a.json: it is the zip)
```

Then extract the sources (this creates `data/sources/`):

```bash
cd data && unzip -q SourceMaterials.zip && cd ..
```

`data/`, `outputs/` and `review/` are git-ignored: no source files and no Test-derived files are ever committed.

## Run

All tests (about 1 second):

```bash
pytest -q
```

Build the current submission (today: honest fallback answers for all 600 questions) and check it:

```bash
PYTHONPATH=src python -m gtke.writer --test data/Test.csv --out outputs/submission_fallback.md
PYTHONPATH=src python -m gtke.submission outputs/submission_fallback.md --test data/Test.csv
```

How much each Test question is worth:

```bash
PYTHONPATH=src python -m gtke.scoring --test data/Test.csv
```

## Layout

| Path | What |
|---|---|
| `src/gtke/submission.py` | Submission validator: never upload a broken file |
| `src/gtke/writer.py` | Builds the submission file from answers; refuses to save an invalid file |
| `src/gtke/scoring.py` | Our copy of the scoring rule; question weight table |
| `src/gtke/budget.py` | Per-question limit on model calls and tokens (12 / 9,000, below the official 15 / 12,000) |
| `tests/` | Tests, including the nine Train answers reproduced from the sources |
| `docs/ARCHITECTURE_DECISIONS.md` | Design decisions D1–D13 |
| `docs/RULES.md` | Competition rules with sources and dates |
| `docs/OPEN_QUESTIONS.md` | Questions for the organisers, and when to ask them |
| `docs/DEPENDENCIES.md` | Every library and tool, with its licence |
| `findings/` | Day-by-day findings and decisions |
| `explore/` | Exploration scripts and notebooks (Train data only) |

The folder layout may change when Zindi sends its template repository.

## Compliance

- No training, fine-tuning or tuning of any model on Test questions or Test sources.
- No hard-coded answers and no lookups keyed on Test question IDs.
- At most one generative model, within 15 calls and 12,000 generated tokens per question (enforced in `budget.py`).
- Code was written with AI assistance and reviewed by the team.

## Licence

Code: Apache 2.0. Each data source keeps its own licence (see `data/SourceManifest.csv` and `docs/DEPENDENCIES.md`).
