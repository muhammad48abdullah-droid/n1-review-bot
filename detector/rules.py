import ast

QUERY_METHODS = {"get", "filter", "all", "count", "exists", "update", "first",
                 "last", "aggregate", "exclude", "delete", "create"}
RELATED_MANAGER_METHODS = {"all", "count", "filter", "exists", "first"}
EAGER = {"select_related", "prefetch_related"}


def _chain(node):
    """Return the list of attribute/method names in a call chain, e.g.
    Order.objects.filter(x).select_related('c') -> ['Order','objects','filter','select_related']"""
    names = []
    while True:
        if isinstance(node, ast.Call):
            node = node.func
        elif isinstance(node, ast.Attribute):
            names.append(node.attr)
            node = node.value
        elif isinstance(node, ast.Name):
            names.append(node.id)
            break
        else:
            break
    return list(reversed(names))


def _is_orm_query(node):
    """True if node is a call like X.objects.<query_method>(...)."""
    if not isinstance(node, ast.Call):
        return False
    chain = _chain(node)
    return "objects" in chain and chain[-1] in QUERY_METHODS


def _has_eager(node):
    return any(n in EAGER for n in _chain(node))


def _is_orm_iter(node):
    return "objects" in _chain(node)


def _loop_bodies(tree):
    """Yield (loop_var_names, iter_node, body_nodes, lineno) for for-loops and comprehensions."""
    for node in ast.walk(tree):
        if isinstance(node, ast.For):
            names = {n.id for n in ast.walk(node.target) if isinstance(n, ast.Name)}
            yield names, node.iter, node.body, node.lineno
        elif isinstance(node, (ast.ListComp, ast.SetComp, ast.GeneratorExp, ast.DictComp)):
            for gen in node.generators:
                names = {n.id for n in ast.walk(gen.target) if isinstance(n, ast.Name)}
                elt = [node.elt] if not isinstance(node, ast.DictComp) else [node.key, node.value]
                yield names, gen.iter, elt + list(gen.ifs), node.lineno


def find_issues(code):
    """Return a list of findings: {'line', 'loop_line', 'rule'}, at most one per loop, deduplicated by line."""
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return []

    # Track variables assigned from a queryset that already has eager loading
    eager_vars = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and _has_eager(node.value):
            for t in node.targets:
                if isinstance(t, ast.Name):
                    eager_vars.add(t.id)

    issues, seen = [], set()

    def add(line, loop_line, rule):
        if line not in seen:
            seen.add(line)
            issues.append({"line": line, "loop_line": loop_line, "rule": rule})

    for loop_vars, iter_node, body, lineno in _loop_bodies(tree):
        found = False
        # Rule A: ORM query call inside a loop body
        for stmt in body:
            for sub in ast.walk(stmt):
                if not found and _is_orm_query(sub):
                    add(getattr(sub, "lineno", lineno), lineno, "A")
                    found = True
        if found:
            continue

        # Rule B: related-field / related-manager access on the loop variable
        eager = _has_eager(iter_node) or (
            isinstance(iter_node, ast.Name) and iter_node.id in eager_vars)
        if eager or not _is_orm_iter(iter_node):
            continue
        for stmt in body:
            for sub in ast.walk(stmt):
                # o.customer.name  -> Attribute(Attribute(Name(o), 'customer'), 'name')
                if (not found
                        and isinstance(sub, ast.Attribute)
                        and isinstance(sub.value, ast.Attribute)
                        and isinstance(sub.value.value, ast.Name)
                        and sub.value.value.id in loop_vars
                        and not sub.value.attr.endswith("_id")):
                    add(sub.lineno, lineno, "B")
                    found = True
    return sorted(issues, key=lambda i: i["line"])


def detect(code):
    """Return {'flagged': bool, 'line': int|None, 'rule': 'A'|'B'|None} for the first finding."""
    issues = find_issues(code)
    if not issues:
        return {"flagged": False, "line": None, "rule": None}
    return {"flagged": True, "line": issues[0]["line"], "rule": issues[0]["rule"]}
