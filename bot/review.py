"""Turn changed Python files into review comments (pure logic, no network except the verifier)."""
import ast
import re

from detector.rules import find_issues
from detector import verifier

MARKER = "<!-- n1-review-bot -->"
MAX_SNIPPET_LINES = 60
HUNK = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@")
SKIP_PARTS = ("migrations/", "/tests/", "tests/", "test_", "_test.py", "conftest.py")


def should_review(path):
    return path.endswith(".py") and not any(p in path for p in SKIP_PARTS)


def added_lines(patch):
    """Line numbers (in the new file) of lines added by a unified-diff patch."""
    added, new_line = set(), None
    for raw in (patch or "").splitlines():
        m = HUNK.match(raw)
        if m:
            new_line = int(m.group(1))
            continue
        if new_line is None:
            continue
        if raw.startswith("+"):
            added.add(new_line)
            new_line += 1
        elif raw.startswith("-") or raw.startswith("\\"):
            continue
        else:
            new_line += 1
    return added


def snippet_around(code, line):
    """Return the enclosing function (or +-15 lines) around `line`, capped in size."""
    lines = code.splitlines()
    best = None
    try:
        for node in ast.walk(ast.parse(code)):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                if node.lineno <= line <= node.end_lineno:
                    if best is None or node.lineno >= best.lineno:
                        best = node
    except SyntaxError:
        pass
    if best is not None:
        start, end = best.lineno, best.end_lineno
    else:
        start, end = max(1, line - 15), min(len(lines), line + 15)
    end = min(end, start + MAX_SNIPPET_LINES - 1)
    return "\n".join(lines[start - 1:end])


def build_body(issue, verdict=None):
    where = ("a database query inside a loop" if issue["rule"] == "A"
             else "a related object accessed per row without select_related/prefetch_related")
    body = f"**Possible N+1 query:** {where}.\n"
    if verdict:
        if verdict.get("reason"):
            body += f"\n{verdict['reason']}\n"
        if verdict.get("suggested_fix"):
            body += f"\n**Suggested fix:** {verdict['suggested_fix']}\n"
    else:
        body += "\nTry `select_related` (for foreign keys) or `prefetch_related` (for reverse/many-to-many) on the queryset, or fetch the data in one query before the loop.\n"
    return body + "\n" + MARKER


def review_file(path, code, added, mode="rules_llm", verify=None):
    """Return a list of GitHub review comments for one file.

    mode "rules_only": post every rule finding.
    mode "rules_llm":  post only findings the LLM confirms.
    """
    verify = verify or (lambda snippet: verifier.verify(snippet, pause=1.0))
    comments = []
    for issue in find_issues(code):
        if issue["line"] in added:
            line = issue["line"]
        elif issue["loop_line"] in added:
            line = issue["loop_line"]
        else:
            continue  # the problem is in code this PR did not touch
        verdict = None
        if mode == "rules_llm":
            try:
                verdict = verify(snippet_around(code, issue["line"]))
            except Exception as e:  # model or network failure: stay quiet rather than guess
                print(f"verifier failed for {path}:{issue['line']}: {e}")
                continue
            if verdict.get("verdict") != "n_plus_one":
                continue
        comments.append({"path": path, "line": line, "side": "RIGHT",
                         "body": build_body(issue, verdict)})
    return comments
