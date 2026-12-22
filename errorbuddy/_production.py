"""Production classification has no dependencies on development reporting."""

from ._rules import DATABASE, RULES, classify, derives

OPERATIONS = frozenset(("connect", "acquire", "read", "write", "commit", "rollback", "unknown"))
CATEGORIES = {"DB": "database", "RT": "runtime", "ERR": "python", "GROUP": "python"}


def _event(rule, operation, evidence):
    summary, next_check = RULES[rule]
    return {
        "schema_version": "1",
        "rule_id": rule,
        "category": CATEGORIES.get(rule.partition("-")[0], "unknown"),
        "operation": operation,
        "evidence": evidence,
        "summary": summary,
        "next_check": next_check,
        "write_outcome": "unknown",
    }


def diagnose(error: Exception, *, db_category: str | None = None,
             operation: str = "unknown") -> dict[str, str]:
    """Return a fresh schema v1 event. The host owns recovery and logging."""
    if not derives(type(error), Exception):
        raise TypeError("Expected an ordinary exception")
    if type(operation) is not str or (db_category is not None and type(db_category) is not str):
        raise TypeError("Expected string options")
    if operation not in OPERATIONS or (db_category is not None and db_category not in DATABASE):
        raise ValueError("Unsupported diagnostic option")
    try:
        rule, evidence = classify(error, db_category)
        return _event(rule, operation, evidence)
    except Exception:
        return _event("FALLBACK", "unknown", "unknown")
