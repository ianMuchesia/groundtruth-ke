"""A trained claim finder on top of qwen's answer. MiniLM (Apache 2.0) turns the question into numbers; a simple classifier
trained on our 220 blind examples (no project topics, no Test) says if its best job is a claim. Settings are those already
used in setfit_try.py; nothing was chosen by looking at these scores.

Run:  outputs/setfit_env/bin/python evals/claim_try.py
M3: claim -> added to the other jobs; no claim -> claim taken out.     M4: claim -> only the claim; else qwen as it was.
M5: like M4, when MiniLM or the downloaded sorter (saved Z4 run) says claim.       base: W3 (3 calls) or S1 (1 call)
"""
import json
import os

os.environ["HF_HUB_OFFLINE"] = "1"
from sentence_transformers import SentenceTransformer
from sklearn.linear_model import LogisticRegression

import lab

st = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2", device="cpu")
ex = json.loads((lab.ROOT / "evals" / "setfit_examples.json").read_text())
vec = lambda t: st.encode(t, normalize_embeddings=True)
lr = LogisticRegression(max_iter=2000, C=10).fit(vec([e["question"] for e in ex]), [e["job"] for e in ex])


def saved(way, which):
    return {r["name"]: r for r in json.loads((lab.ROOT / "outputs" / f"lab_{way}_{which}.json").read_text())}


for base in ("W3", "S1"):
    for rule in ("M3", "M4", "M5"):
        for which in ("train", "practice", "blind"):
            qs, b, z, rows = lab.questions(which), saved(base, which), saved("Z4", which), []
            said = dict(zip([q[0] for q in qs], lr.predict(vec([q[1] for q in qs]))))
            for n, q, must, may in qs:
                parts = b[n]["parts"]
                others = [p for p in parts if p[0] != "true_or_false"]
                claim = said[n] == "true_or_false" or (rule == "M5" and z[n]["parts"][0][1] == "highest"
                                                       and z[n]["parts"][0][0] == "true_or_false")
                if rule == "M3":
                    parts = others + [["true_or_false", "found"]] if claim else others or parts
                elif claim:
                    parts = [["true_or_false", "found"]]
                got = {p[0] for p in parts}
                rows.append(dict(name=n, must=must, got=sorted(got), parts=parts, claim=bool(claim), calls=b[n]["calls"], tokens=0,
                                 ok=set(must) <= got <= set(must) | set(may), has_all=set(must) <= got, first_ok=parts[0][0] in must))
            c = [r["claim"] for r in rows if "true_or_false" in r["must"]]
            f = [r["claim"] for r in rows if "true_or_false" not in r["must"]]
            print(f"=== {rule}on{base} {which}: exact {sum(r['ok'] for r in rows)}/{len(rows)}   claims found {sum(c)}/{len(c)}"
                  f"   false alarms {sum(f)}/{len(f)}", flush=True)
            (lab.ROOT / "outputs" / f"lab_{rule}on{base}_{which}.json").write_text(json.dumps(rows, indent=1, ensure_ascii=False))
