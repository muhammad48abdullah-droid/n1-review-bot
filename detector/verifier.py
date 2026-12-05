"""LLM verifier: asks Gemini whether a code snippet contains a Django N+1 query bug.

The only model-specific code is call_model(). To switch providers, replace that one function.
"""
import hashlib
import json
import os
import re
import time
import urllib.error
import urllib.request

MODEL = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash-lite")
CACHE_PATH = os.path.join(os.path.dirname(__file__), "..", "eval", "llm_cache.json")

PROMPT = """You are an expert Django code reviewer. Decide whether the code snippet below contains an N+1 query bug.

An N+1 bug means the code runs one query to get a collection, then triggers an extra database query for each item (for example reading a related object or related manager per row), when select_related or prefetch_related could have avoided it.

Judge only what you can see. Do NOT report a bug when:
- eager loading already covers the relation being accessed,
- the number of queries is bounded by a small constant, or the loop body runs at most once,
- nothing in the loop touches the database (plain data, cache lookups, dict lookups, columns on the row itself).

Snippet:
<code>
{code}
</code>

Respond with JSON only, no markdown:
{"verdict": "n_plus_one" or "ok", "reason": "one short sentence", "suggested_fix": "short fix, or empty string"}"""


class MissingKey(Exception):
    pass


def _load_cache():
    try:
        with open(CACHE_PATH) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _save_cache(cache):
    with open(CACHE_PATH, "w") as f:
        json.dump(cache, f, indent=1)


def call_model(prompt):
    """Send a prompt to Gemini and return the response text."""
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        raise MissingKey("Set the GEMINI_API_KEY environment variable.")
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent"
    body = json.dumps({
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0, "responseMimeType": "application/json"},
    }).encode()
    req = urllib.request.Request(
        url, data=body,
        headers={"Content-Type": "application/json", "x-goog-api-key": key})
    for attempt in range(5):
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                data = json.load(resp)
            return data["candidates"][0]["content"]["parts"][0]["text"]
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 503) and attempt < 4:
                time.sleep(10 * (attempt + 1))  # rate limited: wait and retry
                continue
            raise
    raise RuntimeError("Gemini request failed after retries")


def _parse(text):
    text = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.M).strip()
    try:
        out = json.loads(text)
        if out.get("verdict") in ("n_plus_one", "ok"):
            return out
    except (ValueError, AttributeError):
        pass
    return {"verdict": "ok", "reason": "unparseable model output", "suggested_fix": "", "error": True}


def verify(code, pause=4.0):
    """Return {'verdict', 'reason', 'suggested_fix'}. Results are cached on disk."""
    cache = _load_cache()
    key = hashlib.sha256((MODEL + "\n" + code).encode()).hexdigest()
    if key in cache:
        return cache[key]
    result = _parse(call_model(PROMPT.replace("{code}", code)))
    if not result.get("error"):
        cache[key] = result
        _save_cache(cache)
    time.sleep(pause)  # stay under the free-tier requests-per-minute limit
    return result