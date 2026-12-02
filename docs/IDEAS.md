# Ideas (not approved)

Ideas go here first. They move into the architecture only through an entry in DECISIONS_LOG.md.

| Idea | Evidence so far | Needed before approval |
|---|---|---|
| Staged planner: extract details -> code matches labels -> multiple choice only when unsure -> fixed recipe per calculation | One-call planner: valid form, wrong meaning; extraction reads facts well | See DL-004 (24 Nov): three steps agreed in principle, details and test to review |
| Name the calculation by EmbeddingGemma similarity to a labelled example bank | 10/16 phrases vs 7/16 for qwen3.5:2b; 5 s on CPU; matches topic over operation | Larger phrase set; combine with strong words |
| Strong-word rules ("share", "percentage points", "per", "which") before embeddings | Would fix about 4 of 6 embedding misses (not run) | Measure on original questions, not Train only |
| Label-only classifier (NLI) for claim checks (S4) | Reviewer suggestion. **Allowed by staff, 24 Nov (O15). Not tested** | Pick a ready-made model with an open licence; measure on claims we write ourselves; S4 design review |
| Label-only classifier to name the calculation (S3) | **Allowed by staff, 24 Nov (O15). Not tested** | D3 question splitting tested first; then a comparison with the driver on questions we write ourselves |
| Colab GPU for model evals, incl. thinking mode | Thinking on CPU: 245 s, empty answer | GTKE_TOKEN secret saved; notebook to write |
| Example bank chosen per question by similarity | Idea only | Example bank exists |

- **(2 Dec) Judge: pick passages first when a family's documents are big.** Dublin's 86 passages make a
  ~1,700-token prompt (fits qwen's 8,192 window). Other packs have guides of 17-85 KB (up to ~20,000 tokens).
  For those, code picks the ~20 closest passages with MiniLM (0 qwen calls) before gtke.judge. Build when a
  family needs it; measure that the right passage survives the cut.

- **(2 Dec, being tested) Judge DECIDE without qwen judging** (from a ChatGPT review). qwen only rewrites the
  question as a plain statement + its opposite (1 call, no verdict). A non-generative NLI cross-encoder
  (cross-encoder/nli-deberta-v3-base) scores each found rule against each statement; code decides.
  Solution A: statement only. Solution B: statement + opposite. Script: evals/judge_nli.py (threshold 0.5,
  fixed before the run). Open question to watch: can NLI tell "the rules limit this claim" (a reporting
  restriction) from "the rules contradict this claim"? Not tried yet: log-probability scoring of the verdicts,
  rules turned into structured constraints, a generic trap library for retrieval.
