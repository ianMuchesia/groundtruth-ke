# Competition rules register

Every rule we must follow, with its source and the date we learned it.
If a rule changes, update the row and note the date. Do not delete old rules: strike them through.

Last updated: 2026-11-24

## Model and budget
| Rule | Source | Date |
|---|---|---|
| One generative model only | Zindi Info page | 2026-11-10 |
| "3B class" allowed, including about 3.1–3.2B total parameters; count total, not "effective" or "active" parameters | Zindi staff reply | 2026-11-10 |
| Quantisation does not reduce the parameter count | Zindi Info page | 2026-11-10 |
| Max 15 model calls and 12,000 generated tokens per question, including thinking, retries and self-checks. We stop at 12 calls / 9,000 tokens (`src/gtke/budget.py`) | Zindi Info page | 2026-11-10 |
| A call shared by several questions counts in full for each of them; log which calls each question used | Zindi staff answer, thread 35998 | 2026-11-13 |
| Time limit at review follows the token budget | Zindi staff answer, thread 35998 | 2026-11-13 |
| Decoder-based embedders and rerankers allowed if they only output vectors or scores (not text) | Zindi staff reply | 2026-11-10 |
| Retrieval, OCR, embeddings, reranking, GIS and calculations allowed, as long as they are not another generative model | Zindi Info page | 2026-11-10 |
| Non-generative classifiers that output labels or scores allowed alongside the one generative model. Not trained or adapted on Test questions, Test sources or their derivatives. Document the model, its purpose and any training data in the repo | Zindi staff reply (daniil_zindi), thread 36229 | 2026-11-24 |

## Data use
| Rule | Source | Date |
|---|---|---|
| No training, fine-tuning, distillation, self-training, pseudo-labelling or learned adaptation on Test questions, Test sources, their public copies or derivatives | Zindi Info and Data pages; AllowedDatasets.csv | 2026-11-10 |
| Train sources (bus, Helsinki energy, Liverpool trees) may be used for training and development under their licences | AllowedDatasets.csv | 2026-11-10 |
| Reusable prompts and tools may be shaped by Test sources and questions. Not allowed: hard-coded answers, lookups keyed on Test IDs, training or tuning on Test material | Zindi staff answer, thread 35998 | 2026-11-13 |
| Hand-written settings per source pack (Mode S) are allowed | Zindi staff answer, thread 35998 | 2026-11-13 |
| OCR output, parsed files, chunks and indexes may be shipped with scripts to rebuild them; Test-derived artifacts are inference-only | Zindi staff reply | 2026-11-10 |
| New datasets must be proposed by 30 Nov 2026 to zindi@zindi.world | Zindi Info page | 2026-11-10 |
| Each source keeps its own licence and attribution | AllowedDatasets.csv, SourceManifest.csv | 2026-11-10 |

## Code, tools and environment
| Rule | Source | Date |
|---|---|---|
| Open-source packages only; no paid services or free trials needing a credit card | Zindi Info page | 2026-11-10 |
| Our code released under a permissive licence (we use Apache 2.0) | Zindi Info page | 2026-11-10 |
| Tesseract and Poppler allowed; apt-get allowed during review setup | Zindi staff reply | 2026-11-10 |
| Review machine: Linux container, Ubuntu 24.04, one RTX 4090 (24 GB); the README must give the command that regenerates the submission | Zindi staff reply | 2026-11-10 |
| No internet at review except package installation, so model weights and all files must be bundled | Zindi staff answer, thread 35998 | 2026-11-13 |
| Zindi will send a template repository; do not freeze our folder layout before it arrives | Zindi staff answer, thread 35998 | 2026-11-13 |
| Set random seeds; organisers may re-run on fresh cases; a score mismatch may change the ranking | Zindi rules page | 2026-11-10 |

## Submission file
| Rule | Source | Date |
|---|---|---|
| Markdown file following SampleSubmission.md; each Test ID exactly once, in Test.csv order (checked by `src/gtke/submission.py`) | Zindi Data page; StarterNotebook cell 16 | 2026-11-10 |
| Each answer: plain English; evidence lines as `SOURCE_ID \| locator \| supported claim` | SampleSubmission.md | 2026-11-10 |
| Plain-language citations accepted if they name the source and a checkable location | Zindi staff reply | 2026-11-10 |
| For a "not supported" answer, cite the scope or definition note that shows it | Zindi staff answer, thread 35998 | 2026-11-13 |
| A blank answer scores 0; an invalid file is rejected | Zindi Data page | 2026-11-10 |
| Size limit 256 KiB: **reported by a participant, not confirmed**. We enforce 250,000 bytes | Participant report | 2026-11-11 |
| Format **confirmed by Zindi**: probe submission `6G3dKwrn` (88,813 bytes, all fallback answers) was accepted and scored 0. Size limit still untested | Our probe upload | 2026-11-17 |


## Scoring
| Rule | Source | Date |
|---|---|---|
| An LLM judge marks each required answer part: correct 1 / 0.5 / 0, evidence 1 / 0.5 / 0 | Zindi Data page | 2026-11-10 |
| Part score = 0.8 × correct + 0.2 × correct × evidence; question = average of parts (`src/gtke/scoring.py`) | Zindi Data page; StarterNotebook cell 13 | 2026-11-10 |
| Average within case, then across cases within domain, then the 3 domains equally | Zindi Data page | 2026-11-10 |
| Units, scope and assumptions matter: right number with the wrong unit is wrong | Zindi Data page | 2026-11-10 |
| Guides: only requested content is mandatory; equivalent units accepted; any tied optimum accepted; consistent midpoint rounding accepted | Dublin, STATS19, Sanborn, Scotland, DCC guides | 2026-11-11 |

## Submissions and schedule
| Rule | Source | Date |
|---|---|---|
| 1 submission per day; 22 in total | Zindi Info page; staff post | 2026-11-09 |
| Select 2 final submissions; the better full-Test score ranks. Public leaderboard = a subset of Test | Zindi Info page | 2026-11-10 |
| Competition closes 13 Dec 2026 (GMT or EST: unconfirmed) | Zindi Info page | 2026-11-10 |
| Top 100 get a code request: 48-hour window on the Info page, 24 hours in the monitoring section (conflict) | Zindi Info page | 2026-11-10 |
| Team of at least 2 people for the overall challenge; Zindi maximum 4 | IEEE rules; Zindi Info page | 2026-11-11 |
