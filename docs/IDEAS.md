# Ideas (not approved)

Ideas go here first. They move into the architecture only through an entry in DECISIONS_LOG.md.

| Idea | Evidence so far | Needed before approval |
|---|---|---|
| Staged planner: extract details -> code matches labels -> multiple choice only when unsure -> fixed recipe per calculation | One-call planner: valid form, wrong meaning; extraction reads facts well | Experiment DL-001 result; S3 design review |
| Name the calculation by EmbeddingGemma similarity to a labelled example bank | 10/16 phrases vs 7/16 for qwen3.5:2b; 5 s on CPU; matches topic over operation | Larger phrase set; combine with strong words |
| Strong-word rules ("share", "percentage points", "per", "which") before embeddings | Would fix about 4 of 6 embedding misses (not run) | Measure on original questions, not Train only |
| Label-only classifier (NLI) for claim checks | Reviewer suggestion; rules unclear for label-only classifiers | Ask staff (webinar 19 Nov) |
| Colab GPU for model evals, incl. thinking mode | Thinking on CPU: 245 s, empty answer | GTKE_TOKEN secret saved; notebook to write |
| Example bank chosen per question by similarity | Idea only | Example bank exists |
