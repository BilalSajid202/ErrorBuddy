"""Generate the portable event reference directly from the shipped rules."""

from pathlib import Path

from errorbuddy._production import OPERATIONS, _event
from errorbuddy._rules import DATABASE, RULES


def catalog():
    lines = [
        "# Production event catalog", "",
        "Schema version 1 uses eight string fields. Compact ASCII JSON is limited to 1,024 bytes.",
        "Every event has `schema_version` set to `1` and `write_outcome` set to `unknown`.",
        "The host supplies `operation` from " + ", ".join(f"`{op}`" for op in sorted(OPERATIONS)) + ".",
        "The `evidence` field is one of `caller_category`, `native_code`, `exception_class` or `unknown`.",
        "The remaining four fields appear below. The optional `db_category` input defaults to `None`.",
        "Groups are summarized without inspecting members. Otherwise an explicit database category",
        "takes precedence over SQLite codes, SQLite classes, runtime and Python rules, in that order.",
        "Unexpected classifier failures reset operation and evidence to unknown.", "",
        "| rule_id | category | db_category input | summary | next_check |",
        "| --- | --- | --- | --- | --- |",
    ]
    inputs = {value: key for key, value in DATABASE.items()}
    for rule, (summary, check) in RULES.items():
        category = _event(rule, "unknown", "unknown")["category"]
        lines.append(f"| {rule} | {category} | {inputs.get(rule, '—')} | {summary} | {check} |")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    Path("CATALOG.md").write_text(catalog(), encoding="utf-8")
