"""Which job gets confused with which? Uses saved lab runs, no model.
Run:  .venv/bin/python evals/confusion.py A4 blind          (or: all)
"""
import json
import sys
from collections import Counter
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "outputs"


def table(way, which):
    rows = json.loads((OUT / f"lab_{way}_{which}.json").read_text())
    missed, extra, pairs, want = Counter(), Counter(), Counter(), Counter()
    for r in rows:
        w, g = set(r["must"]), set(r["got"])
        want.update(w)
        missed.update(w - g)
        if not r["ok"]:
            extra.update(g - w)
            pairs.update((a, b) for a in w - g for b in (g - w or {"(nothing)"}))
    print(f"\n{way} on {which}: {sum(r['ok'] for r in rows)}/{len(rows)}")
    print(f"{'job':14} wanted  missed  said when not wanted")
    for j in sorted(want | extra, key=lambda j: -want[j]):
        print(f"{j:14} {want[j]:6}  {missed[j]:6}  {extra[j]:6}")
    print("Most common mix-ups:", ", ".join(f"{a} -> {b} ({n})" for (a, b), n in pairs.most_common(7)))


def scores():
    ways = {}
    for f in sorted(OUT.glob("lab_*_*.json")):
        _, way, which = f.stem.split("_", 2)
        rows = json.loads(f.read_text())
        ways.setdefault(way, {})[which] = (sum(r["ok"] for r in rows), sum(r["first_ok"] for r in rows), len(rows),
                                           max(r["calls"] for r in rows))
    sets = ["train", "practice", "blind", "train_note"]
    print(f"{'way':5} calls " + "".join(f"{s:>18}" for s in sets) + "      (all jobs exactly right; main job right)")
    for way, d in sorted(ways.items(), key=lambda x: -x[1].get("blind", (0,))[0]):
        print(f"{way:5} {max(v[3] for v in d.values()):5} "
              + "".join(f"{d[s][0]:>8}/{d[s][2]} ({d[s][1]:2})" + "  " if s in d else f"{'-':>18}" for s in sets))


if __name__ == "__main__":
    if sys.argv[1:] == ["all"] or not sys.argv[1:]:
        scores()
    else:
        table(sys.argv[1], sys.argv[2])
