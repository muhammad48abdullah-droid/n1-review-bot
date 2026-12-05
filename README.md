# n1-review-bot

A code-review bot that flags **Django N+1 query bugs** in pull requests.

An N+1 bug happens when code runs one query to fetch a list of rows, then one extra query per row (for example, reading `order.customer.name` inside a loop without `select_related`). It works fine on test data and gets slow in production.

## Status

- [x] Day 1: rule-based detector + labeled eval set + eval harness
- [x] Day 2: harder test cases + LLM verifier + three-system comparison
- [ ] Day 3: GitHub App + deployment
- [ ] Day 4: real-code held-out set, live demo, final results

## How it works

```
PR diff -> filter .py files -> AST detector and/or LLM verifier -> inline PR comments
```

**Detector** (`detector/rules.py`) parses Python with the `ast` module and applies two rules:

- **Rule A:** an ORM query call (`.objects.get/filter/count/exists/...`) inside a loop or comprehension.
- **Rule B:** related-field access on the loop variable (like `o.customer.name`) when the loop's queryset has no `select_related` or `prefetch_related`. It ignores `_id` fields and recognizes eager loading set on an earlier line.

**Verifier** (`detector/verifier.py`) sends a snippet to Gemini and asks for a JSON verdict (`n_plus_one` or `ok`, a reason, and a suggested fix). Answers are cached on disk. The model call lives in one function, so switching provider is a one-function change.

## Evaluation

Two hand-labeled sets:

- `eval/cases.jsonl`: 40 easy cases (14 `n_plus_one`, 26 `ok`).
- `eval/cases_hard.jsonl`: 25 harder cases (12 `n_plus_one`, 13 `ok`) modeled on common real-world patterns: serializers, admin methods, `async for`, helper-function querysets, prefetching the wrong relation, nested relations, and negatives such as loops that run once.

Run it:

```
python eval/run.py          # rules only, no API key needed
python eval/run.py all      # all three systems, needs GEMINI_API_KEY
```

### Results

| System | Set | Cases | Precision | Recall | F1 | FP rate |
|---|---|---|---|---|---|---|
| Rules only | easy | 40 | 0.93 | 0.93 | 0.93 | 0.04 |
| Rules only | hard | 25 | 0.75 | 0.25 | 0.38 | 0.08 |
| Rules only | all | 65 | 0.89 | 0.62 | 0.73 | 0.05 |
| LLM only | easy | 40 | 1.00 | 1.00 | 1.00 | 0.00 |
| LLM only | hard | 25 | 1.00 | 1.00 | 1.00 | 0.00 |
| LLM only | all | 65 | 1.00 | 1.00 | 1.00 | 0.00 |
| Rules + LLM | easy | 40 | 1.00 | 0.93 | 0.96 | 0.00 |
| Rules + LLM | hard | 25 | 1.00 | 0.25 | 0.40 | 0.00 |
| Rules + LLM | all | 65 | 1.00 | 0.62 | 0.76 | 0.00 |

Per-system details and the list of wrong predictions are in `eval/results_*.md`.

### Findings

1. **Rules alone do not generalize.** Recall drops from 0.93 on easy cases to 0.25 on hard ones. The rules miss serializers, admin methods, `async for`, helper-function querysets, a wrong-relation `prefetch_related`, nested relations (`o.customer.address.city` when only `customer` is selected), and querysets stored in variables.
2. **Rules + LLM cannot beat the rules' recall.** The LLM only reviews what the rules flag, so it removes false alarms (precision rises to 1.00) but cannot find bugs the rules never flagged. Its recall stays at 0.62.
3. **LLM only found everything on this set,** at the cost of one model call per snippet (a few seconds each on the free tier), where the rules are instant and free.

### Known failures of the rules

- Cases 16 and 49: serializers whose queryset is defined elsewhere.
- Cases 36 and 54: a query inside a loop that is bounded or runs at most once, which Rule A flags anyway.
- Cases 41 to 44, 47, 48, 50, 52: see `eval/results_rules_only.md`.

### Limitations (read before trusting the numbers)

- **The LLM's 1.00 is almost certainly inflated.** The cases were written by hand, and the prompt was written with these patterns in mind, so its "do not report" list closely matches the tricky negatives. The snippets are also short and self-contained, unlike real pull requests.
- **Small sample.** With 65 cases, one or two mistakes would move the scores noticeably.
- **Not yet tested on real code.** Day 4 adds a held-out set of snippets from real open-source Django projects, labeled before looking at model output, with the prompt frozen.

## Setup

```
python -m venv venv
venv\Scripts\activate        # macOS/Linux: source venv/bin/activate
pip install -r requirements.txt
python eval/run.py
```

To run the LLM systems, create a Gemini API key at aistudio.google.com and set it as an environment variable (never commit it):

```
setx GEMINI_API_KEY "your-key"
setx GEMINI_MODEL "your-model-name"
```

## Project layout

```
detector/rules.py       AST-based detector
detector/verifier.py    Gemini-based verifier (cached)
eval/cases.jsonl        40 easy labeled cases
eval/cases_hard.jsonl   25 harder labeled cases
eval/run.py             eval harness for three systems
eval/results_*.md       per-system results
```