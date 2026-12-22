# ErrorBuddy changelog

## 1.0.0

The MIT-licensed distribution is named `errorbuddy-offline`. The Python
import and module runner continue to use `errorbuddy`. Install into a clean
environment to avoid the unrelated `errorbuddy` distribution on PyPI.

First implementation of SRS 1.1 for CPython 3.10–3.14. Adds plain-text manual
and automatic diagnostics, a script runner, 10 Python rules, 12 database rules,
9 infrastructure rules and the initial production event schema (version 1).
No migration is needed for the initial schema.

See [release evidence](EVIDENCE.md) for test scope and distribution status.
The [release guide](https://github.com/BilalSajid202/ErrorBuddy/blob/main/RELEASING.md)
describes the verified source archive, wheel and manual PyPI workflow.
