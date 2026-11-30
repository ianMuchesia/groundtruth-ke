"""The one door to qwen (Ollama, on the laptop or on Colab). Same settings as evals/lab.py, where it was measured:
temperature 0, seed 0, no thinking, so the same question gets the same answer."""

import json
import os
import urllib.request

MODEL = os.environ.get("GTKE_MODEL", "qwen3.5:2b")
URL = os.environ.get("OLLAMA_URL", "http://localhost:11434") + "/api/generate"


def choose(prompt, field, options):
    """qwen picks ONE of options. The JSON schema makes any other reply impossible."""
    form = {"type": "object", "properties": {field: {"type": "string", "enum": list(options)}}, "required": [field]}
    body = {"model": MODEL, "prompt": prompt, "stream": False, "think": False, "format": form,
            "options": {"temperature": 0, "seed": 0, "num_predict": 300, "num_ctx": 8192}}
    req = urllib.request.Request(URL, json.dumps(body).encode(), {"Content-Type": "application/json"})
    reply = json.loads(urllib.request.urlopen(req, timeout=600).read())
    return json.loads(reply["response"])[field]