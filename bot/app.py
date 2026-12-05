import json
import os

from fastapi import BackgroundTasks, FastAPI, HTTPException, Request

from bot import github
from bot.review import MARKER, added_lines, review_file, should_review
from bot.security import valid_signature

app = FastAPI(title="n1-review-bot")

MODE = os.environ.get("MODE", "rules_llm")   # "rules_llm" or "rules_only"
MAX_FILES = 30
MAX_COMMENTS = 10
HANDLED_ACTIONS = {"opened", "synchronize", "reopened", "ready_for_review"}


@app.get("/health")
def health():
    return {"status": "ok", "mode": MODE}


def process_pull_request(payload):
    repo = payload["repository"]["full_name"]
    number = payload["pull_request"]["number"]
    sha = payload["pull_request"]["head"]["sha"]
    token = github.installation_token(payload["installation"]["id"])

    already = {(c["path"], c["line"]) for c in github.existing_comments(token, repo, number)
               if MARKER in c.get("body", "")}
    comments = []
    for f in github.list_pr_files(token, repo, number)[:MAX_FILES]:
        if f["status"] == "removed" or not should_review(f["filename"]):
            continue
        code = github.get_file(token, repo, f["filename"], sha)
        for c in review_file(f["filename"], code, added_lines(f.get("patch")), MODE):
            if (c["path"], c["line"]) not in already:
                comments.append(c)
    comments = comments[:MAX_COMMENTS]
    if comments:
        github.post_review(token, repo, number, sha, comments)
    print(f"{repo}#{number}: posted {len(comments)} comments")


@app.post("/webhook", status_code=202)
async def webhook(request: Request, background: BackgroundTasks):
    body = await request.body()
    if not valid_signature(os.environ.get("GITHUB_WEBHOOK_SECRET", ""), body,
                           request.headers.get("X-Hub-Signature-256")):
        raise HTTPException(status_code=401, detail="bad signature")
    if request.headers.get("X-GitHub-Event") != "pull_request":
        return {"ignored": "not a pull_request event"}
    payload = json.loads(body)
    if payload.get("action") not in HANDLED_ACTIONS:
        return {"ignored": payload.get("action")}
    background.add_task(process_pull_request, payload)   # reply fast; GitHub times out after 10 s
    return {"accepted": True}
