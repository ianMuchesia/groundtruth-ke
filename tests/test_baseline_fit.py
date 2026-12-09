"""9 Dec: prompts must fit qwen's context, or Ollama cuts the question off the front."""
from gtke import baseline, llm


ROW = {"Question": "How many trees?", "Context": "Counts mean records."}


def test_fit_drops_longest_excerpt_until_prompt_fits():
    old = llm.CTX["num_ctx"]
    llm.CTX["num_ctx"] = 2000                       # limit = (2000 - 1200) * 2.5 = 2000 characters
    try:
        ex = [("SRC_aaaaaaaaaaaa | a.csv, columns", "x" * 200), ("SRC_bbbbbbbbbbbb | b.csv, first rows", "y" * 5000)]
        kept = baseline.fit(ROW, ex)
        assert kept == ex[:1]
        assert len(baseline.prompt(ROW, kept)) <= 2000
    finally:
        llm.CTX["num_ctx"] = old


def test_fit_keeps_everything_when_it_fits():
    ex = [("SRC_aaaaaaaaaaaa | a.csv, columns", "x" * 200)]
    assert baseline.fit(ROW, ex) == ex
