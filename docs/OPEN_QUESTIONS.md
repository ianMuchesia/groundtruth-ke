# Open questions for the organisers

Policy: we post a question only when it is about to block our work, one at a time,
in our own plain words. Never a batch of questions at once.

Last updated: 2026-11-24

## Still open, ordered by when they block us

| ID | Question | Blocks | Action and timing | Status |
|---|---|---|---|---|
| O7 | Outside data for development testing only (e.g. one public GTFS feed from a city that is not in Test) | Testing the timetable reader | **Email a dataset proposal**, not a forum question: zindi@zindi.world, subject "GenAI for Good Challenge: Dataset proposal", with link, version, licence and intended use. Deadline 30 Nov; **send by ~25 Nov** | To do |
| O3 | Does the review apply the notebook's strict 3.00B check, or the "3B class" (~3.2B) allowance? Does a vision encoder count? | **Model bake-off (week 3)**: SmolLM3 is ~3.08B | Ask **before the bake-off**. **Not answered at the 19 Nov webinar** | To ask |
| O11 | Size limit (a participant reported 256 KiB) | How long answers and evidence may be | Format confirmed by probe; size still untested. Test with a padded file on a separate day, or with a real submission later | Partly answered |
| O13 | Closing time: 23:59 GMT or EST? | Final days | Ask in early December | To ask |
| O14 | Code-review window: 24 or 48 hours? | After the close | Ask in early December | To ask |
| O2 / U13 | How is a case with questions from several domains scored? | Priorities only (our code has a switch) | Low value; maybe never | Not asking |
| O8 | Are linked questions graded independently? | Nothing in our design | Low value; maybe never | Not asking |

## Answered

| ID | Answer | Where |
|---|---|---|
| O4 | **Yes**: any guide file supplied with the challenge may be read, even if its ID is not in a question's Source_IDs (Source_IDs lists only the main sources). Use guides to understand the data; cite the specific locations that support the answer. **Also: fresh review cases may use different records or different datasets**, so the system must work on unseen files (no per-dataset code; Mode E must work) | Our thread, 17 Nov, 17:53 |
| Evidence | Good evidence: one bullet per source location; the locator names the exact place (page, sheet and cell range, or record ID); the claim is the specific fact it supports; one bullet is enough if one location supports everything. Matches D6 | Staff, another participant's thread, 17 Nov |
| O11 (part) | **Format confirmed**: probe `6G3dKwrn` (88,813 bytes) accepted, scored 0 | Our upload, 17 Nov |
| O1 | Tools and prompts may be shaped by Test material; no hard-coded answers, no Test-ID lookups, no training/tuning on Test | Thread 35998, 13 Nov |
| O6 | Review on an RTX 4090; time limit tied to the token budget; internet only for package installs | Thread 35998, 13 Nov |
| O9 | A shared model call counts in full for every question that uses it | Thread 35998, 13 Nov |
| O10 | For a "not supported" answer, cite the scope or definition note | Thread 35998, 13 Nov |
| O3 (part) | "3B class" up to about 3.2B allowed (strict 3.00B check still unclear, see above) | Thread 35849, 10 Nov |
| O5 (part) | Tesseract and Poppler allowed to use | OCR thread 35911, 10 Nov |
| O12 | **Closed.** AI coding assistants are allowed, if we verify the output (Roman, ITU). README still says honestly: "code written with AI assistance and reviewed by the team" | Webinar, 19 Nov |
| O5 | **Closed for the Zindi task.** IEEE: the open-source licence rule applies to the proposal, not to Zindi. We still follow Zindi's own rules page (open-source tools only, no paid services), so GEOS (LGPL) and Poppler are not a concern | Webinar, 19 Nov |
| O15 | **Closed: allowed.** A non-generative classifier that outputs labels or scores may sit next to our one generative model. It must not generate text, and must not be trained or adapted on Test questions, Test sources or their derivatives. The repo must document the model, its purpose and any training data | Staff (daniil_zindi), thread 36229, read 24 Nov |
| GENIE.AI | Not required for the Zindi task; only for the proposal | Webinar, 19 Nov |

## Draft wordings (use only when it is time)

**O7 dataset proposal (email):**

> Subject: GenAI for Good Challenge: Dataset proposal
>
> Hi, we'd like to use one extra dataset, only to test our GTFS parser during development. We won't train or fine-tune any model on it.
>
> Dataset: [name and city]
> Link: [url]
> Version/date: [date downloaded]
> Licence: [licence]
>
> Thanks,
> Team GroundTruth-KE

**O3 (before the bake-off):**

> Quick check on model size: the starter notebook asserts total parameters ≤ 3,000,000,000, while the reply in thread 35849 allows the "3B class" up to about 3.2B. Which one does the review apply? For example, would a model with about 3.08B total parameters pass?
