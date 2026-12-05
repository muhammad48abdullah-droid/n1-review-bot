import hashlib
import hmac

from bot.review import added_lines, review_file, should_review, snippet_around
from bot.security import valid_signature

PATCH = """@@ -1,3 +1,6 @@
 import x
+for o in Order.objects.all():
+    print(o.customer.name)
 y = 1
-z = 2
+z = 3
"""

CODE = """import x
for o in Order.objects.all():
    print(o.customer.name)
y = 1
z = 3
"""


def test_added_lines():
    assert added_lines(PATCH) == {2, 3, 5}
    assert added_lines(None) == set()


def test_should_review():
    assert should_review("shop/views.py")
    assert not should_review("shop/migrations/0001_initial.py")
    assert not should_review("shop/tests/test_views.py")
    assert not should_review("README.md")


def test_rules_only_comments_on_added_lines():
    comments = review_file("shop/views.py", CODE, added_lines(PATCH), mode="rules_only")
    assert len(comments) == 1 and comments[0]["line"] == 3 and comments[0]["side"] == "RIGHT"


def test_untouched_code_is_not_commented():
    assert review_file("shop/views.py", CODE, {5}, mode="rules_only") == []


def test_llm_can_reject_a_finding():
    reject = lambda s: {"verdict": "ok", "reason": "", "suggested_fix": ""}
    assert review_file("a.py", CODE, {2, 3}, mode="rules_llm", verify=reject) == []


def test_llm_confirmation_adds_fix_text():
    yes = lambda s: {"verdict": "n_plus_one", "reason": "per-row FK read", "suggested_fix": "use select_related('customer')"}
    out = review_file("a.py", CODE, {2, 3}, mode="rules_llm", verify=yes)
    assert "select_related('customer')" in out[0]["body"]


def test_verifier_failure_stays_quiet():
    def boom(s):
        raise RuntimeError("429")
    assert review_file("a.py", CODE, {2, 3}, mode="rules_llm", verify=boom) == []


def test_snippet_uses_enclosing_function():
    code = "def f():\n    for o in Order.objects.all():\n        print(o.customer.name)\n\ndef g():\n    pass\n"
    assert snippet_around(code, 3).startswith("def f()") and "def g" not in snippet_around(code, 3)


def test_signature():
    body = b'{"a":1}'
    good = "sha256=" + hmac.new(b"s3cret", body, hashlib.sha256).hexdigest()
    assert valid_signature("s3cret", body, good)
    assert not valid_signature("s3cret", body, "sha256=deadbeef")
    assert not valid_signature("s3cret", body, None)
    assert not valid_signature("", body, good)
