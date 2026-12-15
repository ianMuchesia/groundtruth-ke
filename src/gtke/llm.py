"""The one door to qwen (Ollama, on the laptop or on Colab). Same settings as evals/lab.py, where it was measured:
temperature 0, seed 0, no thinking, so the same question gets the same answer."""

import json
import os
import urllib.request

MODEL = os.environ.get("GTKE_MODEL", "qwen3.5:2b")
URL = os.environ.get("OLLAMA_URL", "http://localhost:11434") + "/api/generate"
CTX = {"num_ctx": int(os.environ.get("GTKE_CTX", 8192))}     # prompt room; the plain baseline can raise it (9 Dec)


def ask_json(prompt, schema, think=False, num=None):
    """qwen answers in JSON that must fit schema (Ollama enforces it). Returns the parsed dict.
    think=True lets qwen reason first; its thinking counts toward the token budget, so it gets more room."""
    body = {"model": MODEL, "prompt": prompt, "stream": False, "think": think, "format": schema,
            "options": {"temperature": 0, "seed": 0, "num_predict": num or (2500 if think else 300), "num_ctx": CTX["num_ctx"]}}
    req = urllib.request.Request(URL, json.dumps(body).encode(), {"Content-Type": "application/json"})
    reply = json.loads(urllib.request.urlopen(req, timeout=600).read())
    return json.loads(reply["response"])


def choose(prompt, field, options):
    """qwen picks ONE of options. The JSON schema makes any other reply impossible."""
    form = {"type": "object", "properties": {field: {"type": "string", "enum": list(options)}}, "required": [field]}
    return ask_json(prompt, form)[field]



def top_tokens(prompt, n=20):
    """qwen writes ONE token, with no JSON schema (a schema would bend the odds).
    Returns its top n choices for that token as [(token, logprob)]. 1 call, 1 generated token."""
    body = {"model": MODEL, "prompt": prompt, "stream": False, "think": False, "logprobs": True, "top_logprobs": n,
            "options": {"temperature": 0, "seed": 0, "num_predict": 1, "num_ctx": 8192}}
    req = urllib.request.Request(URL, json.dumps(body).encode(), {"Content-Type": "application/json"})
    reply = json.loads(urllib.request.urlopen(req, timeout=600).read())
    return [(t["token"], t["logprob"]) for t in (reply.get("logprobs") or [{}])[0].get("top_logprobs", [])]