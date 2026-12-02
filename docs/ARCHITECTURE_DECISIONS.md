# Architecture Decision Record: GenAI for Good, Cities Edition, Phase 1 (Zindi)

- Version: 0.1 (draft for challenge by Opus and the team lead)
- Date: 2026-11-11
- Author: Claude Fable 5.2, acting as architect
- Status: proposed. Nothing here is implemented. No solution code exists yet.

## Change log

- **2026-11-13: update from Zindi staff answer (thread 35998, 13 Nov).** D2: Mode S confirmed allowed and is now the default. D11: the prompt rule was relaxed (reusable prompts/tools may be shaped by Test sources and questions; no hard-coded answers, no Test ID lookups, no training or tuning on Test material). Budget: shared calls are charged in full to every question that uses them. D10: no internet at review except package install; Zindi will send a template repo. Answered: O1, O6, O9, O10. The team's D1–D13 review is in `findings/day_2_findings.md`.

How to read this document: every decision (D1 to D13) states what we will do, why, what was rejected, what would change the decision, and how we will test it. Opus is asked to attack each decision and report where it is wrong.

---

## 0. What this record is based on

Read by the author:

| Material | How |
|---|---|
| Opus investigation report v2 | in full |
| Opus answers to Q1 to Q10 | in full |
| Organiser guide bundle (29 files) | in full |
| StarterNotebook.ipynb, Train.csv, AllowedDatasets.csv | in full |
| Test.csv | all 600 questions and all 58 Context texts, grouped by case |
| SourceManifest.csv | profiled by script (rows, licences, file types), not line by line |
| Zindi Info, Data, Chat, Leaderboard, Team, Submissions tabs | on 2026-11-11 |
| IEEE challenge page, official rules, FAQ, three city use cases | through a text extraction tool, not word for word |

Not seen by the author: the source archive itself (188 files), the Train reproduction script, SourceNote/ProductNotes/SourceProjection/readme files, the IEEE info video and slides.

Compliance note: the author answered no Test question and computed no Test answer.

---

## 1. Goal and success criteria

In priority order:

1. **Compliant and reproducible.** One command regenerates the submission in a Linux container on Ubuntu 24.04 with one RTX 4090 (24 GB). Call and token limits are enforced and logged per question.
2. **Highest full-Test score** that criterion 1 allows. The public leaderboard is a subset and is not the target.
3. **General.** Works on fresh cases of the same formats. No logic keyed to a specific Test question.
4. **Useful for the narrative proposal.** The same design (code computes, model explains, every number traceable) is what the city use cases ask for.

Not a goal: a chat interface, a demo UI, or a vision pipeline beyond what the score justifies.

---

## 2. Evidence register

### 2.1 Verified by the author from files

- 600 Test questions, 155 Case_IDs, 58 distinct Contexts; 261 / 191 / 148 questions per domain.
- Questions-per-case distribution matches the Opus report row for row.
- 149 questions contain two or more question marks.
- 166 Test sources and 22 Train sources in the manifest; five Test sources are referenced by no question (three guides, two DOCX).
- Sample submission: 72,013 bytes, IDs in Test.csv order.
- Starter notebook cell 11 asserts `parameter_count <= 3_000_000_000`.
- Five cases contain questions from more than one domain (four WorldCover cases, one Sanborn case).
- Fixed submission overhead (600 headings plus Evidence headings) is 34,213 bytes.
- Train answers are 100 to 222 bytes; Train evidence per question is 54 to 495 bytes.
- Train evidence cites file names and cells, not source IDs.
- Test.csv does not list the questions of a case in logical order.

### 2.2 Verified by Opus only (author has not seen the sources)

- All 188 files match manifest hashes and sizes.
- All nine Train answers reproduce (`tests/reproduce_train.py`, 9/9).
- File-format facts in report section 4 (encodings, CRS declarations, sheet layouts, page text layers).
- PLOS PDF tables are real text; the HTML twins hold tables only as external images.
- Tesseract 5.5.4 reads the GRDF scan well and the Sanborn sheets poorly.
- Parse timings: all large files open in seconds on a laptop CPU.

### 2.3 Rules, with source

| Rule | Source |
|---|---|
| One generative model; 15 calls and 12,000 generated tokens per question, thinking and retries included | Zindi Info page |
| "3B class" allowed, including about 3.1B or 3.2B total parameters; use total where total and effective differ | Zindi staff reply, 10 Nov |
| Decoder-based embedders and rerankers allowed if they only output vectors or scores | Zindi staff reply, 10 Nov |
| OCR output, parsed files, chunks and indexes may be shipped with scripts to rebuild them; Test-derived artifacts are inference-only | Zindi staff reply, 10 Nov |
| Tesseract and Poppler allowed; apt-get allowed during review setup | Zindi staff reply, 10 Nov |
| Review environment: Linux container, Ubuntu 24.04 host, one RTX 4090 (24 GB); README must give the regenerate command | Zindi staff reply, 10 Nov |
| Plain-language citations accepted if they name the source and a checkable location | Zindi staff reply, 10 Nov |
| Test questions, sources, public copies and derivatives: no training, fine-tuning, distillation, self-training, pseudo-labelling or learned adaptation | Info and Data pages |
| 1 submission per day; allowance now 22 in total | Info page; staff post 9 Nov; Submissions tab |
| Two selected submissions; the better full-Test score ranks | Info page |
| Code released under an approved permissive licence; no paid services | Info page |
| Top 100 get a code request with a 48-hour window (24 hours in the general monitoring section) | Info page |
| Team of at least two for the overall challenge; Zindi maximum of four | IEEE rules; Info page |
| Guides: "only requested content is mandatory", equivalent units accepted, any tied optimum accepted, consistent midpoint rounding accepted | Dublin, STATS19, Sanborn, Scotland, DCC guides |
| Guides: evidence means source IDs plus field, filter, record or metadata locations | Dublin, Scotland, DCC, STATS19 guides |

### 2.4 Assumptions (not facts)

- A1. Family score shares in the Opus report. They reproduce arithmetically, but they assume each case belongs to one domain. See O2.
- A2. Fresh cases in the review run use the same formats, and possibly the same packs.
- A3. The 256 KiB submission limit reported by a participant is real.
- A4. A model of about 2B to 3B parameters can fill a constrained plan and give a grounded yes/no with a reason when shown the right passage.
- A5. Reference answers were computed with the libraries the guides name (Rasterio/GDAL, NumPy), so using the same libraries minimises numeric disagreement.

---

## 3. Shape of the problem

Findings from reading all 600 questions and the 29 guides.

1. **Two halves in most questions.** A fact or calculation, then a judgement ("can I call that a tree count?"). Whole cases contain only judgement questions. The keyword estimate of about 144 judgement questions in the Opus report is an undercount.
2. **The guides state the limits in plain sentences.** They say what a field means and what it does not mean, what a file covers, and what a date refers to. For many judgement elements the supporting sentence exists in a guide, dictionary, metadata record or note inside the pack. So judgement is mostly a retrieval problem followed by a short grounded explanation.
3. **The guides state the calculation method exactly.** Pixel selection rule, percentile method, coordinate system, rounding, which records to include, cost formulas. These are specifications.
4. **Entities are named exactly.** Questions and Contexts give tree IDs, building IDs, trip IDs, cell addresses, file names and field names. Exact string matching finds most targets.
5. **Context is per question** and can differ inside a case. It carries dates, IDs and conventions.
6. **Cases have internal references** ("in that circle", "for the same extract", "instead") and the file does not give the order.
7. **Answers are short.** Train answers are 16 to 36 words. Extra unsupported statements can only lose credit.
8. **Compute is not the bottleneck.** Every large file parses in seconds on a laptop. The bottleneck is choosing the right operation and wording the judgement.

Approximate score share by reader type (under assumption A1):

| Reader type | Packs | Share |
|---|---|---|
| Tables (CSV, JSON, XLSX, ODS) | Dublin, bikeshare, STATS19, Montréal, eThekwini, UCI efficiency, UCD, Portuguese loads, DCC, Toulouse, NEED, GRDF | about 39% |
| Vector GIS | Berlin, Zürich, RNB | about 15% |
| Raster and point cloud | Scotland, Seattle, WorldCover | about 11% |
| Transit feeds (GTFS, NeTEx) | Victoria, SNCF, Seremban | about 12% |
| Documents (PDF, HTML) | three PLOS papers, Kenya report, PVGIS | about 9% |
| 3D and graph (IFC, CityJSON, SQLite) | Esplanades, Helsinki, 3DBAG | about 10% |
| Images | Sanborn | about 2% |

---

## 4. Decisions

### D1. Two stages: facts first, language second

**Decision.** Stage A builds facts with no model: it reads sources, runs operations, and stores typed results with provenance. Stage B uses the one permitted model to choose operations, judge claims and write the answer. Stage A results are cached on disk.

**Why.** No Train answer needs model arithmetic (Opus, verified by reproduction). Stage A can be developed and tested on a laptop without a GPU. Results are identical on any hardware, which protects the reproduced score.

**Rejected.** Plain retrieval with the model computing (fails the displayed-versus-stored Train case). The model writing free-form code (silent errors with a small model).

**Would change it.** Evidence that the review run forbids caching between questions.

**Test.** Stage A reproduces all nine Train answers with the model switched off.

### D2. Readers per format, conventions as settings

**Decision.** One reader per format. Each reader exposes a catalogue (files, sheets, layers, fields, types, units, coordinate system, sample values) and a set of operations. Conventions live in a settings object per pack and per question: coordinate system, value mode (stored or displayed), rounding mode and digits, pixel selection rule, percentile method, null and blank policy, boundary inclusion, date order.

Settings can be filled in two ways, behind one interface:
- **Mode S (specified):** a settings file written at development time from the guide.
- **Mode E (extracted):** the model extracts settings from guide and Context at run time, constrained to an enumerated schema.

**Why.** The Opus report proposed one adapter per source family (34). Fresh cases may bring other packs, and family adapters would not transfer. Format readers do.

**Rejected.** One adapter per family with conventions in code.

**Would change it.** If organisers confirm that fresh cases reuse exactly these packs and that source-specific tools are allowed (O1), Mode S becomes the default and Mode E a fallback. If they forbid source-specific design, Mode E is the only mode.

**Update 2026-11-13 (Zindi staff, thread 35998).** O1 answered yes. **Mode S (a hand-written settings card per pack, from its guide) is the default.** Mode E (the model fills the card) is kept only as a fallback for fresh datasets that have no card.

**Test.** For each Train pack, Mode E produces the same settings as a hand-written Mode S file.

### D3. Routing is hybrid

**Decision.** Three steps.
1. Code extracts exact mentions from question and Context (IDs, file names, field names, quoted labels, dates, numbers) and matches them against the catalogue. This narrows the files and fields.
2. The model outputs a plan under a constrained schema: a list of answer elements, each with one operation from the library and arguments drawn from the narrowed catalogue, or a claim check (D4), or "not supported".
3. Code validates the plan (file exists, field exists, types fit, units known) before running it. One repair call is allowed with the validation error and the candidate list.

**Why.** A fully model-made plan can pick a wrong file or field while still being valid JSON. Narrowing first leaves the model small, checkable choices.

**Rejected.** Pure rules (brittle on unusual wording). Pure model planning.

**Would change it.** Measured plan accuracy on Train-family questions. If rules alone reach the same accuracy for a question type, the model call is dropped for that type.

**Test.** Plan accuracy (right operation, right file, right field, right settings) measured separately from answer accuracy.

### D4. A dedicated claim-check component for judgement

**Decision.** Each judgement element is handled as a claim check:
1. State the claim the user wants to make.
2. Retrieve passages from the pack's guides, dictionaries, metadata, notes and documents (lexical plus embedding retrieval, non-generative).
3. Add any computed facts from Stage A.
4. The model returns a verdict (supported, not supported, partly), the reason, and the passage it rests on. For "not enough information" it names one missing input.
5. Code checks that the cited passage exists and puts its locator in the evidence.

**Why.** This is the part the Opus design did not cover, and it is a large share of the score. The guides and dictionaries contain the supporting sentences.

**Rejected.** Letting the compose step improvise the judgement from the question alone.

**O4 answered (17 Nov):** guides outside Source_IDs may be used. Citation rule: cite the question's listed file for the data, and also the guide or metadata line when it holds the scope, definition, unit or caveat the answer depends on.

**Test.** Train has two examples (the `[z]` case and the "estimate, not observed" case). More are written on Train packs. Measure verdict accuracy and whether the cited passage really supports the reason.

### D5. Cases are the unit of work, with explicit state

**Decision.** Process one case at a time. Detect references to other questions ("that", "the same", "instead", "and on the … side"). Build a dependency order. Store each result as a typed object with an ID. A dependent question reuses the referenced question's plan and result object, never its answer text. If the referenced question failed, the dependent one is recomputed from its own wording where possible and otherwise answered with the honest fallback.

**Why.** Test.csv does not give the order. Copying answer text into a prompt lets the model distort it.

**Test.** Hand-built Train-pack cases with three linked questions, shuffled.

### D6. Evidence comes from provenance, within a byte budget

**Decision.** Every operation returns provenance: source ID, original file name, locator (sheet and cell, field and filter, record ID, feature ID, page, element name), and the value. Evidence lines are generated by code as `SRC_id | file, locator | claim`. Ranges are merged. Target: answer at most about 200 bytes, evidence at most about 180 bytes per question on average, so the file stays under 256 KiB even if A3 is true.

**Why.** Evidence credit is multiplied by correctness, and the guides ask for source IDs plus locations. The model must not invent locators.

**Test.** Validator rejects any evidence line whose source ID is not in the question's pack or whose locator does not resolve.

### D7. Composition is checked by code

**Decision.** The model writes the answer from a fact sheet. Code then checks: every number in the text equals a computed value, each unit is present, every planned element is covered, no line starts with `## `, and the byte budget holds. On failure, one retry, then a sentence assembled by code from the fact sheet. If nothing could be computed, the answer says plainly what could not be established. No answer is ever blank.

**Why.** A wrong unit or scope scores zero for the element. A blank scores zero. An honest partial answer can still earn partial credit.

**Test.** Fault injection: remove a fact and confirm the fallback is honest and valid.

### D8. Numeric fidelity

**Decision.** Decimal arithmetic. Rounding mode and digits come from settings and are applied once at the end. Stored versus displayed values is a setting. Use the libraries the guides name for the named methods (Rasterio/GDAL pixel selection with `all_touched=False`, NumPy linear percentiles, pyproj with explicit axis order). No geometry repair. Units carried as typed quantities.

**Open item.** Displayed values in XLSX need a number-format renderer. ODS stores the display text, so it needs none.

**Test.** The nine Train answers, plus the known counter-example where stored values give the wrong percentage.

### D9. Model chosen by measurement, licence first

**Decision.**
1. Licence gate first: only Apache 2.0, MIT or equivalent model licences enter testing.
2. Two tracks until O3 is answered: the best model under 3.00B total parameters, and the best in the 3B class.
3. Scored on: plan accuracy, settings extraction, claim-check verdict accuracy, obedience to constrained output, tokens per question, with thinking on and off.
4. Same weights file and quantisation in development and in the review run. Temperature 0, fixed seed.

**Why.** The Opus shortlist was built on the hard 3.00B reading. The staff reply reopens larger models. Parameter counts and licences of every candidate must be read from the model card and the weights, not from memory.

**Risk.** Model output can differ slightly between CPU and GPU. D7 limits the effect to wording.

### D10. Environment

**Facts.** The development laptop has no NVIDIA GPU, about 3 GiB of free RAM and 34 GB of free disk.

**Decision.**
- Stage A is developed and run on the laptop.
- Stage B runs on a free GPU notebook service that needs no credit card, and in a container definition that matches Ubuntu 24.04.
- Small CPU runs of a quantised model are used for smoke tests only.
- Dependencies are pinned in a lock file. System packages are listed with versions and install commands.
- One entry point: `make submission` (or one documented command).
- An offline bundle of weights and wheels is prepared in case the review container has no internet (O6).

**Update 2026-11-13 (Zindi staff, thread 35998).** The review run has **no internet except for package installation**. Model weights and all other files must therefore be bundled with the submission. Zindi will send a template repository, so **do not freeze the folder layout until it arrives**.

### D11. Compliance guardrails

- The repository separates `train/` material from `test/` material.
- No Test-derived artifact is committed. Indexes and OCR text are rebuilt at run time. This also avoids licence conflicts with share-alike sources.
- The quarantine list (Opus Q8, items 1 to 12) is kept in `review/QUARANTINE.md`. Nothing on it may appear in code, settings or prompts as a ready answer.
- ~~No prompt or rule is written from Test question wording until O1 is answered.~~ **Changed 2026-11-13 (Zindi staff, thread 35998):** reusable prompts and tools may be shaped by Test sources and questions. Still forbidden: hard-coded answers, lookups keyed on Test IDs, and any model training or tuning on Test material. The quarantine list stays in force.
- Per-question logs record model calls and generated tokens.
- Every dataset, model and tool used is declared with version and licence.

### D12. Submission strategy

- 22 submissions in total.
- Submission 1: a format and size probe with honest fallback answers and whatever Stage A already covers.
- Then one submission per completed reader milestone, not per small change.
- Keep at least six for the last ten days.
- The two final selections must both be regenerable from tagged commits.

### D13. Dependency licence policy

- Code we write: Apache 2.0.
- Python dependencies: permissive licences only, checked before adoption.
- Known items to resolve with organisers (O5): GEOS (LGPL, linked by shapely), Poppler (GPL, external tool, already approved by staff), and data under ODbL.
- Avoid AGPL libraries.

---

## 5. Components

```
question + Context
      |
  [Mention extractor] -- exact IDs, files, fields, dates, numbers
      |
  [Catalogue] <----- [Format readers] <----- sources (hash-checked)
      |
  [Planner: model, constrained schema] -> plan (elements)
      |
  [Plan validator] --(one repair call if invalid)
      |
  +-- [Operation library] -> facts + provenance      (Stage A, cached)
  +-- [Claim check: retrieval + model] -> verdict + passage
      |
  [Case state] -- typed results, dependency order
      |
  [Composer: model] -> draft answer
      |
  [Checker: code] -> final answer or fallback
      |
  [Evidence builder: code] -> evidence lines
      |
  [Submission writer + validator] -> Submission.md
```

Budget per question in the normal path: settings (0 or 1 call), plan (1), repair (0 or 1), claim check (0 to 2), compose (1), retry (0 or 1). That is 2 to 7 calls. A hard cap in code stops at 12 calls and 9,000 generated tokens, below the official limits.

**Update 2026-11-13 (Zindi staff, thread 35998; O9).** If one model call serves several questions (for example a shared call for a whole case), its **full** calls and tokens are charged to **each** question that uses it, and the log records which calls each question used.

---

## 6. Build sequence with acceptance tests

Order is by score share times reuse.

| Stage | Content | Pass criteria | Fail criteria |
|---|---|---|---|
| S0 | Repository, rules register, scoring calculator, submission validator, budget guard | Calculator reproduces the notebook's toy scores; validator accepts the sample file and rejects ten seeded faults | Any seeded fault accepted |
| S1 | Table readers (CSV, JSON, XLSX, ODS), operation library core, provenance | Eight non-spatial Train answers reproduced with evidence locators that resolve | Any Train answer wrong or any locator unresolved |
| S2 | Vector reader and spatial operations | Ninth Train answer (area in EPSG:27700, no repair); invalid geometries reported, not fixed | Area differs at two decimals |
| S3 | Planner, validator, composer, checker on Train | Nine Train questions answered end to end by the pipeline within budget; plan accuracy reported | Any budget breach; any number in text not from Stage A |
| S4 | Claim check and retrieval | Verdict accuracy on Train-pack claim set reported; every cited passage verified by code | Cited passage missing in source |
| S5 | Case state and dependency order | Shuffled linked cases answered the same as ordered ones | Order-dependent results |
| S6 | Transit feeds: service-day resolution, times past 24:00, pathway graph, journey search | Property tests on a feed (see section 7) | Any invariant broken |
| S7 | Documents: page text, layout-aware tables, OCR for scanned pages, page-number schemes | Quoted spans verified on the cited physical page | Span not on cited page |
| S8 | Raster and point cloud | Pixel selection and area invariants; class counts sum to header count | Invariant broken |
| S9 | IFC, CityJSON, SQLite graph | Entity counts stable; geometry area and volume invariants | Invariant broken |
| S10 | Images (Sanborn) | Decided after S9 by remaining time; fallback is an honest limited answer | Not applicable |
| S11 | Full run in the container | 600 valid answers, zero blanks, all budgets respected, file under size budget, run time recorded | Any validator failure |

---

## 7. How we evaluate without Test answers

1. **Train regression.** Nine questions, exact.
2. **Train-pack questions written by us.** New questions on the three Train packs (bus statistics, HSY energy, Liverpool trees) covering more operations and claim checks. Answers are computed by an independent script. Used for evaluation only.
3. **Invariants on any source** (no reference answer needed):
   - counts by category sum to the total;
   - a filter and its complement partition the set;
   - union area equals sum minus overlap;
   - reading the same records from two formats gives the same count;
   - distance is symmetric; a route time in a directed graph need not be;
   - reprojecting there and back returns the start within tolerance.
4. **Independent same-format data, if allowed (O7).** For example another city's GTFS feed, for parser tests only.
5. **Human review of conventions.** The geospatial reviewer checks the settings for each spatial pack against the guide (yes/no checklist).
6. **Never:** scoring our Test answers with a larger model, or using the public leaderboard as a tuning signal.

---

## 8. Risks

| Risk | Effect | Response |
|---|---|---|
| Organisers forbid source-specific design (O1) | Mode S unavailable | Mode E is built from the start (D2) |
| Small model fails at claim checks | Judgement half scores low | Retrieval quality first; constrained verdict output; measure early (S4) |
| Size limit real | Rejected file | Byte budget in the validator (D6) |
| No GPU locally | Slow iteration on Stage B | Stage A cached; Stage B on free GPU notebook |
| Hardware differences change model wording | Reproduced score differs | Facts and evidence come from code (D7) |
| Licence conflict (LGPL, GPL, ODbL) | Disqualification risk | O5; no Test-derived artifacts committed |
| Quarantined knowledge leaks into code | Looks like Test adaptation | D11; review before each tag |
| Architect unavailable after 16 Nov | Loss of context | This record, rules register and open-question list live in the repository |
| Team below two members | Disqualified from the overall challenge | Team formed and confirmed before the first submission |

---

## 9. Open questions

| ID | Question | Who can answer | Blocks |
|---|---|---|---|
| O1 | May tools and settings be designed per source family after inspecting Test sources and question wording? | **Answered 13 Nov (thread 35998): yes.** Reusable prompts/tools may be shaped by Test sources and questions; no hard-coded answers, Test ID lookups, or training/tuning on Test | D2 mode, D11 |
| O2 | How is a case that spans domains aggregated? | Organisers | Priorities only |
| O3 | Does the review apply the notebook's 3.00B assertion or the 3B-class allowance? Does a vision encoder count? | Organisers | D9 |
| O4 | May a question use pack files not in its own Source_IDs, including the three unlisted guides? | Organisers | D4 | **Answered 17 Nov (thread 36088) and 13 Nov (thread 35998 #4):** yes, guides may be read and cited; Source_IDs are the main sources. Cite the listed file for the data, and the guide / metadata line that holds the scope, definition, unit or caveat (see OPEN_QUESTIONS.md) |
| O5 | Does the permissive-licence rule cover tools we call (GEOS, Poppler)? May ODbL-derived indexes be committed? | Organisers | D13 |
| O6 | Wall-clock limit and internet access in the review container? | **Answered 13 Nov (thread 35998):** time limit is based on the token budget; no internet except package install | D10 |
| O7 | Must development-only test data of the same format be proposed by 30 Nov? | Organisers | Section 7 |
| O8 | Are dependent questions graded independently? Is there an intended order within a case? | Organisers | D5 |
| O9 | Do offline model calls (for example OCR clean-up) count against the per-question budget? | **Answered 13 Nov (thread 35998):** shared calls count in full for each question that uses them | D1 |
| O10 | What evidence earns full credit for a "not supported" answer? | **Answered 13 Nov (thread 35998):** cite the scope or definition note that shows the claim is not supported | D4, D6 |
| O11 | Is the 256 KiB size limit real? | First submission | D6 |
| O12 | Are AI coding assistants allowed in development? | Organisers | Process |
| O13 | Close time: 23:59 GMT or EST? | Organisers | Schedule |
| O14 | Code request window: 24 or 48 hours? | Organisers | Schedule |

---

## 10. Requests to Opus

1. Attack D1 to D13. For each, say "agree", or give the concrete failure you expect.
2. Add SourceNote.txt, ProductNotes.txt, SourceProjection.json, the Esplanades readme and the Attribution files to the guide bundle.
3. Produce v2.2 of the report with quarantine items 1 to 12 removed.
4. List which operations each of the nine Train questions needs, as a first draft of the operation library.
5. Propose 30 new questions on the three Train packs, with independently computed answers, half of them claim checks.
6. Say whether an XLSX number-format renderer exists under a permissive licence, or whether we must write a small one.
