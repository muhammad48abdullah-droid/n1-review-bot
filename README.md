# n1-review-bot

A code-review bot that flags **Django N+1 query bugs** in pull requests.

An N+1 bug happens when code runs one query to fetch a list of rows, then one extra query per row (for example, reading `order.customer.name` inside a loop without `select_related`). It works fine on test data and gets slow in production.

## Status

- [x] Day 1: rule-based detector + labeled eval set + eval harness
- [ ] Day 2: harder test cases + LLM verifier
- [ ] Day 3: GitHub App + deployment
- [ ] Day 4: live demo + final results

## How it works

```
PR diff -> filter .py files -> AST detector -> (LLM verifier) -> inline PR comments
```

The detector (`detector/rules.py`) parses Python with the `ast` module and applies two rules:

- **Rule A:** an ORM query call (`.objects.get/filter/count/exists/...`) inside a loop or comprehension.
- **Rule B:** related-field access on the loop variable (like `o.customer.name`) when the loop's queryset has no `select_related` or `prefetch_related`. It ignores `_id` fields and recognizes eager loading set on an earlier line.

## Evaluation

The eval set is `eval/cases.jsonl`: 40 hand-labeled snippets (14 `n_plus_one`, 26 `ok`), including tricky negatives such as `select_related` set on an earlier line, `prefetch_related` with a `Prefetch` object, and `_id` column access.

Run it:

```
python eval/run.py
```

### Baseline: rules only

| Metric | Value |
|---|---|
| Cases | 40 |
| Precision | 0.93 |
| Recall | 0.93 |
| F1 | 0.93 |
| False-positive rate | 0.04 |

Full output: [`eval/results_rules_only.md`](eval/results_rules_only.md)

### Known failures

- **Case 16 (false negative):** a DRF serializer method reads `obj.owner.name`. Whether this is an N+1 depends on the view's queryset, which the rules cannot see.
- **Case 36 (false positive):** a query inside a loop over two fixed items. It is bounded, but Rule A flags any query in a loop.

### Caveat

The cases were written by hand alongside the detector, so these numbers are optimistic. The next step is adding harder cases taken from real open-source Django code and re-measuring.

## Setup

```
python -m venv venv
venv\Scripts\activate        # macOS/Linux: source venv/bin/activate
pip install -r requirements.txt
python eval/run.py
```

## Project layout

```
detector/rules.py    AST-based detector
eval/cases.jsonl     labeled test cases
eval/run.py          eval harness (precision, recall, F1, FPR)
eval/results_rules_only.md
```