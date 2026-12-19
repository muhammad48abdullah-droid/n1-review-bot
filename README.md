# n1-review-bot

A GitHub App that reviews Django pull requests and flags **N+1 query bugs** with inline comments and a suggested fix.

An N+1 bug happens when code runs one query to fetch a list of rows, then one extra query per row (for example, reading `order.customer.name` inside a loop without `select_related`). It works fine on test data and gets slow in production.

**Live service:** https://n1-review-bot.onrender.com (health check: `/health`)

## Example

On a pull request that adds this file:

```python
def report(request):
    for author in Author.objects.all():
        total = Book.objects.filter(author=author).count()
        print(author.name, total)
```

the bot comments on the offending line:

> **Possible N+1 query:** a database query inside a loop.
> The code executes a count query for every author in the loop instead of using annotation.
> **Suggested fix:** `Author.objects.annotate(book_count=Count('book'))`

Code that is already fine (for example `Order.objects.select_related('customer')`) gets no comment.

<!-- Add screenshots: docs/comment-llm.png, docs/comment-rules.png, docs/no-comment.png -->

## Status

- [x] Day 1: rule-based detector + labeled eval set + eval harness
- [x] Day 2: harder test cases + LLM verifier + three-system comparison
- [x] Day 3: GitHub App webhook service, deployed on Render
- [ ] Day 4: real-code held-out set, demo video, final results

## How it works

```
PR event -> webhook (FastAPI) -> changed .py files -> AST detector -> LLM verifier -> inline review comments
```

1. **Webhook** (`bot/app.py`): verifies GitHub's HMAC signature, accepts `opened`, `synchronize`, `reopened` and `ready_for_review` events, and answers immediately (202) while the review runs in the background.
2. **Detector** (`detector/rules.py`): parses code with the `ast` module.
   - **Rule A:** an ORM query call (`.objects.get/filter/count/exists/...`) inside a loop or comprehension.
   - **Rule B:** related-field access on the loop variable (like `o.customer.name`) when the queryset has no `select_related` or `prefetch_related`. It ignores `_id` fields and recognizes eager loading set on an earlier line.
3. **Verifier** (`detector/verifier.py`): sends the enclosing function to Gemini and asks for a JSON verdict, a reason and a suggested fix. Findings the model rejects are not posted.
4. **Reporter** (`bot/review.py`, `bot/github.py`): authenticates as a GitHub App, comments only on lines the PR changed, and never repeats a comment on the same line.

### Behavior and limits

- Only `.py` files are reviewed. Migrations and test files are skipped.
- At most 30 files and 10 comments per pull request.
- If the model call fails, the bot stays quiet instead of guessing.
- `MODE=rules_only` posts every rule finding with no model call. `MODE=rules_llm` (default) posts only findings the model confirms.

## Evaluation

Two hand-labeled sets:

- `eval/cases.jsonl`: 40 easy cases (14 `n_plus_one`, 26 `ok`).
- `eval/cases_hard.jsonl`: 25 harder cases (12 `n_plus_one`, 13 `ok`): serializers, admin methods, `async for`, helper-function querysets, prefetching the wrong relation, nested relations, and negatives such as loops that run once.

```
python eval/run.py          # rules only, no API key needed
python eval/run.py all      # all three systems, needs GEMINI_API_KEY
```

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

Per-system details and wrong predictions are in `eval/results_*.md`.

### Findings

1. **Rules alone do not generalize.** Recall drops from 0.93 on easy cases to 0.25 on hard ones.
2. **Rules + LLM cannot beat the rules' recall.** The model only reviews what the rules flag, so it removes false alarms but cannot find bugs the rules never flagged. This is the mode the deployed bot uses.
3. **LLM only found everything on this set,** at the cost of one model call per snippet.

### Limitations (read before trusting the numbers)

- **The LLM's 1.00 is almost certainly inflated.** The cases were written by hand and the prompt was written with these patterns in mind. The snippets are also short and self-contained, unlike real pull requests.
- **Small sample.** With 65 cases, one or two mistakes move the scores noticeably.
- **Not yet tested on real code.** Day 4 adds a held-out set of snippets from real open-source Django projects, labeled before looking at model output, with the prompt frozen.
- **Recall ceiling in production.** Because the deployed bot only verifies rule findings, bugs the rules miss (serializers, admin methods, wrong-relation prefetching, `async for`) are never reported.
- **Free hosting sleeps.** The Render free tier shuts down after about 15 minutes idle, so the first webhook after a quiet period can time out. Open `/health` to wake it, or use Redeliver on the GitHub App's webhook deliveries page.

## Setup

Run the evaluation locally:

```
python -m venv venv
venv\Scripts\activate        # macOS/Linux: source venv/bin/activate
pip install -r requirements.txt
python -m pytest tests
python eval/run.py
```

Run your own copy of the bot:

1. Create a GitHub App with permissions **Pull requests: Read and write** and **Contents: Read-only**, subscribed to the **Pull request** event, with a webhook URL ending in `/webhook` and a webhook secret.
2. Generate a private key and install the app on a repository.
3. Set these environment variables: `GITHUB_APP_ID`, `GITHUB_WEBHOOK_SECRET`, and either `GITHUB_PRIVATE_KEY` (the PEM text) or `GITHUB_PRIVATE_KEY_PATH`. For model verification also set `MODE=rules_llm`, `GEMINI_API_KEY` and `GEMINI_MODEL`.
4. Start it: `uvicorn bot.app:app --host 0.0.0.0 --port 8000`.

Never commit keys, secrets or `.pem` files.

## Project layout

```
bot/app.py              webhook server
bot/github.py           GitHub App login and API calls
bot/review.py           turns findings into review comments
bot/security.py         webhook signature check
detector/rules.py       AST-based detector
detector/verifier.py    Gemini-based verifier (cached)
eval/cases.jsonl        40 easy labeled cases
eval/cases_hard.jsonl   25 harder labeled cases
eval/run.py             eval harness for three systems
eval/results_*.md       per-system results
tests/test_bot.py       unit tests for the bot logic
```
