"""Minimal GitHub App client using only the standard library plus PyJWT."""
import json
import os
import time
import urllib.parse
import urllib.request

import jwt

API = "https://api.github.com"


def _private_key():
    path = os.environ.get("GITHUB_PRIVATE_KEY_PATH")
    if path:
        return open(path).read()
    return os.environ["GITHUB_PRIVATE_KEY"].replace("\\n", "\n")


def _request(method, url, token=None, data=None, accept="application/vnd.github+json"):
    headers = {"Accept": accept, "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "n1-review-bot"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    body = None
    if data is not None:
        body = json.dumps(data).encode()
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read()


def installation_token(installation_id):
    now = int(time.time())
    app_jwt = jwt.encode({"iat": now - 60, "exp": now + 540, "iss": str(os.environ["GITHUB_APP_ID"])},
                         _private_key(), algorithm="RS256")
    out = _request("POST", f"{API}/app/installations/{installation_id}/access_tokens", token=app_jwt)
    return json.loads(out)["token"]


def list_pr_files(token, repo, number):
    return json.loads(_request("GET", f"{API}/repos/{repo}/pulls/{number}/files?per_page=100", token))


def get_file(token, repo, path, ref):
    url = f"{API}/repos/{repo}/contents/{urllib.parse.quote(path)}?ref={ref}"
    return _request("GET", url, token, accept="application/vnd.github.raw+json").decode("utf-8", "replace")


def existing_comments(token, repo, number):
    return json.loads(_request("GET", f"{API}/repos/{repo}/pulls/{number}/comments?per_page=100", token))


def post_review(token, repo, number, commit_sha, comments):
    body = {"commit_id": commit_sha, "event": "COMMENT",
            "body": f"n1-review-bot found {len(comments)} possible N+1 quer{'y' if len(comments) == 1 else 'ies'}.",
            "comments": comments}
    return _request("POST", f"{API}/repos/{repo}/pulls/{number}/reviews", token, body)
