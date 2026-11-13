"""Budget guard (S0 step 4).

Competition rule: at most 15 model calls and 12,000 generated tokens per question,
counting thinking, retries and self-checks. We stop earlier (12 calls, 9,000 tokens)
to keep a safety margin.

Zindi staff answer (13 Nov): if one call is shared by several questions, its full
calls and tokens count for EACH of those questions, and the log must show which
calls each question used.

Every model call goes through Budget.call(...). Before the call, the guard checks
that the question still has room for the WORST case (max_new_tokens). After the call,
it charges what the model really generated.
"""
import json
from collections import defaultdict
from pathlib import Path

OFFICIAL_MAX_CALLS = 15
OFFICIAL_MAX_TOKENS = 12_000
OUR_MAX_CALLS = 12
OUR_MAX_TOKENS = 9_000


class BudgetExceeded(Exception):
    """Raised instead of making a call that could break the per-question limit."""


class Budget:
    def __init__(self, max_calls=OUR_MAX_CALLS, max_tokens=OUR_MAX_TOKENS, log_path=None):
        if max_calls > OFFICIAL_MAX_CALLS or max_tokens > OFFICIAL_MAX_TOKENS:
            raise ValueError("our limits must not be above the official ones")
        self.max_calls = max_calls
        self.max_tokens = max_tokens
        self.log_path = Path(log_path) if log_path else None
        self.used = defaultdict(lambda: {"calls": 0, "tokens": 0, "call_ids": []})
        self.calls = []  # one record per real model call

    def room(self, qid):
        """(calls left, tokens left) for one question."""
        u = self.used[qid]
        return self.max_calls - u["calls"], self.max_tokens - u["tokens"]

    def check(self, qids, max_new_tokens):
        """Raise BudgetExceeded if a call of up to max_new_tokens would break any question's limit."""
        for qid in qids:
            calls_left, tokens_left = self.room(qid)
            if calls_left < 1:
                raise BudgetExceeded(f"{qid}: no calls left ({self.max_calls} used)")
            if max_new_tokens > tokens_left:
                raise BudgetExceeded(f"{qid}: call may generate {max_new_tokens} tokens, only {tokens_left} left")

    def call(self, model, prompt, qids, purpose, max_new_tokens):
        """Make one model call on behalf of one or more questions.

        model(prompt, max_new_tokens) must return (text, generated_token_count).
        qids: a question ID, or a list of IDs when the call is shared.
        """
        qids = [qids] if isinstance(qids, str) else list(qids)
        self.check(qids, max_new_tokens)

        text, generated = model(prompt, max_new_tokens)

        call_id = len(self.calls) + 1
        self.calls.append({"call_id": call_id, "purpose": purpose, "tokens": generated, "questions": qids})
        for qid in qids:  # shared call: FULL cost to every question
            u = self.used[qid]
            u["calls"] += 1
            u["tokens"] += generated
            u["call_ids"].append(call_id)
        if generated > max_new_tokens:
            raise BudgetExceeded(f"model generated {generated} tokens, more than the {max_new_tokens} allowed")
        return text

    def finish(self, qid):
        """Write one log line for a question and return it."""
        u = self.used[qid]
        line = {"question": qid, "calls": u["calls"], "tokens": u["tokens"], "call_ids": u["call_ids"],
                "purposes": [self.calls[i - 1]["purpose"] for i in u["call_ids"]]}
        if self.log_path:
            self.log_path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.log_path, "a", encoding="utf-8") as f:
                f.write(json.dumps(line) + "\n")
        return line