"""Compare three systems on the eval sets: rules only, LLM only, rules + LLM.

Usage:  python eval/run.py            (rules only, no API key needed)
        python eval/run.py all        (also runs the LLM systems; needs GEMINI_API_KEY)
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
from detector.rules import detect
from detector import verifier


def load(name):
    path = os.path.join(HERE, name)
    if not os.path.exists(path):
        return []
    return [json.loads(l) for l in open(path) if l.strip()]


SETS = {"easy": load("cases.jsonl"), "hard": load("cases_hard.jsonl")}
SETS["all"] = SETS["easy"] + SETS["hard"]


def metrics(cases, preds):
    tp = fp = fn = tn = 0
    for c in cases:
        p, a = preds[c["id"]], c["label"] == "n_plus_one"
        tp += p and a
        fp += p and not a
        fn += (not p) and a
        tn += (not p) and not a
    prec = tp / (tp + fp) if tp + fp else 0
    rec = tp / (tp + fn) if tp + fn else 0
    f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0
    fpr = fp / (fp + tn) if fp + tn else 0
    return dict(n=len(cases), tp=tp, fp=fp, fn=fn, tn=tn, precision=prec, recall=rec, f1=f1, fpr=fpr)


def rules_pred(case):
    return detect(case["code"])["flagged"]


def llm_pred(case):
    v = verifier.verify(case["code"])["verdict"]
    print(f"case {case['id']}: {v}", flush=True)
    return v == "n_plus_one"


def both_pred(case):
    return rules_pred(case) and llm_pred(case)


SYSTEMS = {
    "rules_only": ("Rules only", rules_pred),
    "llm_only": ("LLM only", llm_pred),
    "rules_plus_llm": ("Rules + LLM", both_pred),
}


def run_system(slug, title, fn):
    preds = {c["id"]: fn(c) for c in SETS["all"]}
    lines = [f"# Results: {title}", "",
             "| Set | Cases | Precision | Recall | F1 | FP rate | TP | FP | FN | TN |",
             "|---|---|---|---|---|---|---|---|---|---|"]
    summary = {}
    for name in ("easy", "hard", "all"):
        if not SETS[name]:
            continue
        m = metrics(SETS[name], preds)
        summary[name] = m
        lines.append(f"| {name} | {m['n']} | {m['precision']:.2f} | {m['recall']:.2f} | {m['f1']:.2f} "
                     f"| {m['fpr']:.2f} | {m['tp']} | {m['fp']} | {m['fn']} | {m['tn']} |")
    lines += ["", "## Wrong predictions", ""]
    for c in SETS["all"]:
        if preds[c["id"]] != (c["label"] == "n_plus_one"):
            kind = "false positive" if preds[c["id"]] else "false negative"
            lines.append(f"- id {c['id']} ({kind}): {c['note']}")
    text = "\n".join(lines) + "\n"
    with open(os.path.join(HERE, f"results_{slug}.md"), "w") as f:
        f.write(text)
    return summary


if __name__ == "__main__":
    which = ["rules_only"]
    if len(sys.argv) > 1 and sys.argv[1] == "all":
        which = list(SYSTEMS)
    rows = []
    for slug in which:
        title, fn = SYSTEMS[slug]
        try:
            s = run_system(slug, title, fn)
        except verifier.MissingKey as e:
            print(f"Skipping {title}: {e}")
            continue
        for name, m in s.items():
            rows.append((title, name, m))
    print(f"{'System':<14}{'Set':<6}{'N':>4}{'Prec':>7}{'Recall':>8}{'F1':>6}{'FPR':>6}")
    for title, name, m in rows:
        print(f"{title:<14}{name:<6}{m['n']:>4}{m['precision']:>7.2f}{m['recall']:>8.2f}{m['f1']:>6.2f}{m['fpr']:>6.2f}")