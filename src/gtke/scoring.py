"""Score calculator (S0 step 3).

Our own copy of Zindi's scoring rule, so we can score practice answers locally
and see how much each Test question is worth.

The rule (Zindi data page + StarterNotebook cell 13):
  1. Each question has "parts" (required answer elements). The judge marks each part:
       correct  c in {0, 0.5, 1}
       evidence e in {0, 0.5, 1}
     part score = 0.8*c + 0.2*c*e      (evidence only counts when the part is correct)
  2. Question score = average of its part scores.
  3. Average questions inside each case, then cases inside each domain,
     then the three domains count 1/3 each.

Open question O2/U13: five Test cases contain questions from more than one domain.
split_mixed_cases=True  -> each (domain, case) pair is its own unit (our default guess)
split_mixed_cases=False -> the whole case counts in its most common domain

Print the weight table from the project root:
    python -m gtke.scoring --test data/Test.csv
"""



import csv
import json
import sys
from collections import Counter, defaultdict

ALLOWED_MARKS = (0, 0.5, 1)

def part_score(correct, evidence):
    """Score of one answer part: 0.8*c + 0.2*c*e."""
    if correct not in ALLOWED_MARKS or evidence not in ALLOWED_MARKS:
        raise ValueError(f"marks must be 0, 0.5 or 1; got correct={correct}, evidence={evidence}")
    return 0.8 * correct + 0.2 * correct * evidence


def question_score(parts):
    """Average part score. parts = [(correct, evidence), ...]"""
    if not parts:
        raise ValueError("a question needs at least one part")
    return sum(part_score(c, e) for c, e in parts) / len(parts)


def read_questions(test_csv_path):
    """[{'ID', 'Case_ID', 'Domain', 'Source_IDs'}, ...] in Test.csv order."""
    with open(test_csv_path, encoding="utf-8", newline="") as f:
        return [
            {"ID": r["ID"], "Case_ID": r["Case_ID"], "Domain": r["Domain"], "Source_IDs": r["Source_IDs"]}
            for r in csv.DictReader(f)
        ]


def units(questions, split_mixed_cases=True):
    """Group question IDs into scoring units. Returns {(domain, case_id): [question IDs]}."""
    if split_mixed_cases:
        groups = defaultdict(list)
        for q in questions:
            groups[(q["Domain"], q["Case_ID"])].append(q["ID"])
        return dict(groups)

    by_case = defaultdict(list)
    for q in questions:
        by_case[q["Case_ID"]].append(q)
    groups = {}
    for case_id, qs in by_case.items():
        domain = Counter(q["Domain"] for q in qs).most_common(1)[0][0]  # ties: first seen
        groups[(domain, case_id)] = [q["ID"] for q in qs]
    return groups


def aggregate(scores, questions, split_mixed_cases=True):
    """Final score from per-question scores. Returns (total, {domain: domain_score}).

    scores = {question ID: score between 0 and 1}; a missing question counts as 0.
    """
    by_domain = defaultdict(list)
    for (domain, _case), qids in units(questions, split_mixed_cases).items():
        case_score = sum(scores.get(qid, 0.0) for qid in qids) / len(qids)
        by_domain[domain].append(case_score)
    domain_scores = {d: sum(v) / len(v) for d, v in by_domain.items()}
    total = sum(domain_scores.values()) / len(domain_scores)
    return total, domain_scores





def question_weights(questions, split_mixed_cases=True):
    """How much of the final score each question is worth. Weights add up to 1.

    weight = 1 / (domains x units in its domain x questions in its unit)
    """
    groups = units(questions, split_mixed_cases)
    units_per_domain = Counter(domain for domain, _ in groups)
    n_domains = len(units_per_domain)
    weights = {}
    for (domain, _case), qids in groups.items():
        for qid in qids:
            weights[qid] = 1 / (n_domains * units_per_domain[domain] * len(qids))
    return weights


def family_of_question(questions, allowed_datasets_path):
    """Map each question to its source family (Dataset_ID) via its first Source_ID."""
    family = {}
    with open(allowed_datasets_path, encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            for sid in json.loads(row["Source_IDs"]):
                family.setdefault(sid, row["Dataset_ID"])
    return {q["ID"]: family.get(json.loads(q["Source_IDs"])[0], "?") for q in questions}


def main(argv=None):
    import argparse
    p = argparse.ArgumentParser(description="Print how much each Test question is worth.")
    p.add_argument("--test", default="data/Test.csv")
    p.add_argument("--allowed", default="data/AllowedDatasets.csv")
    p.add_argument("--no-split", action="store_true", help="count a mixed-domain case in one domain only")
    args = p.parse_args(argv)

    questions = read_questions(args.test)
    split = not args.no_split
    groups = units(questions, split)
    w = question_weights(questions, split)

    print(f"Questions: {len(questions)}   cases: {len({q['Case_ID'] for q in questions})}   "
          f"scoring units: {len(groups)}   mixed cases split: {split}")
    print(f"Weights add up to {sum(w.values()):.6f}")
    print(f"Per-question weight: min {min(w.values()):.5f} ({min(w.values())*100:.3f}% of total), "
          f"max {max(w.values()):.5f} ({max(w.values())*100:.3f}%), ratio {max(w.values())/min(w.values()):.1f}x\n")

    print("By domain:")
    q_per_domain = Counter(q["Domain"] for q in questions)
    u_per_domain = Counter(d for d, _ in groups)
    for d in sorted(q_per_domain):
        print(f"  {d:<17} {q_per_domain[d]:>4} questions  {u_per_domain[d]:>3} units  "
              f"each unit worth {100/3/u_per_domain[d]:.2f}% of the total, shared by its questions")

    try:
        fam = family_of_question(questions, args.allowed)
    except FileNotFoundError:
        return 0
    share = defaultdict(float)
    count = Counter()
    for q in questions:
        share[fam[q["ID"]]] += w[q["ID"]]
        count[fam[q["ID"]]] += 1
    print("\nShare of the total score by source family (where effort pays):")
    for f_name, s in sorted(share.items(), key=lambda kv: -kv[1]):
        print(f"  {s*100:5.1f}%  {count[f_name]:>3} questions  {f_name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
