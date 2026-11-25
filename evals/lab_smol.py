"""The same ways of asking as lab.py, with another model. Nothing else changes.
Without settings it is SmolLM3-3B (Apache 2.0, 3.08B) and the results are called smolA4, smolW3, ...
SmolLM3's own template puts today's date in the prompt, so a run on another day may differ a little.

Run:          .venv/bin/python evals/lab_smol.py smolA4 smolW3 practice
Any model:    LAB_MODEL=name-in-ollama LAB_TAG=mine python evals/lab_smol.py mineA4 practice blind
"""
import functools
import os
import sys

import lab

TAG = os.environ.get("LAB_TAG", "smol")
lab.ask = functools.partial(lab.ask, model=os.environ.get("LAB_MODEL", "hf.co/ggml-org/SmolLM3-3B-GGUF:Q8_0"))
lab.WAYS = {TAG + name: way for name, way in lab.WAYS.items() if name != "K1"}

if __name__ == "__main__":
    lab.main(sys.argv[1:])
