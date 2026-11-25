"""Copies saved results to a folder that may go on GitHub. Train keeps its marks but not the model's sentences,
because those can repeat the competition's own questions.   Run: python evals/copy_results.py FOLDER"""
import json
import sys
from pathlib import Path

OUT, to = Path(__file__).resolve().parents[1] / "outputs", Path(sys.argv[1])
to.mkdir(parents=True, exist_ok=True)
for f in OUT.glob("lab_*_*.json"):
    try:
        rows = json.loads(f.read_text())
    except json.JSONDecodeError:            # being written right now: next hour
        continue
    if f.stem.split("_", 2)[2] in ("train", "train_note"):
        for r in rows:
            r["parts"] = [[p[0], ""] for p in r["parts"]]
    (to / f.name).write_text(json.dumps(rows, indent=1, ensure_ascii=False))
