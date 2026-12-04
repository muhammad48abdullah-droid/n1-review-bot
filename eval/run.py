import json, sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from detector.rules import detect

cases = [json.loads(l) for l in open(os.path.join(os.path.dirname(__file__), "cases.jsonl"))]
tp = fp = fn = tn = 0
wrong = []
for c in cases:
    pred = detect(c["code"])["flagged"]
    actual = c["label"] == "n_plus_one"
    if pred and actual: tp += 1
    elif pred and not actual: fp += 1; wrong.append((c, "false positive"))
    elif not pred and actual: fn += 1; wrong.append((c, "false negative"))
    else: tn += 1

precision = tp / (tp + fp) if tp + fp else 0
recall = tp / (tp + fn) if tp + fn else 0
f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0
fpr = fp / (fp + tn) if fp + tn else 0

lines = [
    "# Results: rules only", "",
    f"- Cases: {len(cases)}",
    f"- TP {tp} | FP {fp} | FN {fn} | TN {tn}",
    f"- Precision: {precision:.2f}",
    f"- Recall: {recall:.2f}",
    f"- F1: {f1:.2f}",
    f"- False-positive rate: {fpr:.2f}", "",
    "## Wrong predictions", "",
]
for c, kind in wrong:
    lines.append(f"- id {c['id']} ({kind}): {c['note']}")
out = "\n".join(lines)
print(out)
open(os.path.join(os.path.dirname(__file__), "results_rules_only.md"), "w").write(out + "\n")