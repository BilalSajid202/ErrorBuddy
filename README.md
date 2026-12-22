# ErrorBuddy

ErrorBuddy explains Python failures locally. Use a development report to find
an error in your code, or a small structured event to classify a failure inside
a production exception handler. The package uses only the Python standard
library. It needs no network connection, configuration, API key or account.

## Install offline

Use CPython 3.10–3.14 on Windows, macOS or Linux. From a directory containing
the wheel, run

```sh
python -m pip install --no-index --no-deps ./errorbuddy-1.0.0-py3-none-any.whl
python -m errorbuddy --version
```

From a checkout with pip and setuptools 77 or newer installed, build locally
with the following command. The wheel appears in `dist/`.

```sh
python -m pip wheel --no-index --no-deps --no-build-isolation --wheel-dir dist .
```

## Explain failures during development

```python
import errorbuddy

try:
    int("three")
except ValueError as error:
    errorbuddy.explain(error, show_source=False)
```

`explain(error, *, language="en", suggestions=True, show_source=True,
show_variables=False, file=None)` writes one report to a text stream (current
stderr by default) and returns `None`. It works with caught exceptions and
exceptions without a traceback. A broken manual stream raises its write error.

Call `errorbuddy.enable()` before running code to append a report after the
current main-thread exception hook. It takes the same keyword options except
`file`. Calling it again resets omitted settings to defaults.
`errorbuddy.disable()` restores the previous hook while ErrorBuddy owns it.
Importing the package leaves hooks unchanged.

- English (`en`) is the only language. Switches accept booleans.
- `suggestions=False` removes hints and example edits.
- `show_source=False` hides excerpts, spelling matches and code edits in the added report.
- `show_variables=True` includes relevant variable names and types when safely identifiable, even with source hidden. Values are omitted.

## Run a file

Use the runner to see parsing errors before any code in a file can execute.

```sh
python -m errorbuddy --help
python -m errorbuddy "my project/main.py" --limit 5
python -m errorbuddy --language en --no-source --no-suggestions --show-variables script.py
python -m errorbuddy -- -script.py
```

Arguments after the file belong to the program. Success returns 0, an ordinary
uncaught error or syntax failure returns 1, and invalid usage or an unavailable
file returns 2. Explicit exits and interrupts retain Python's behavior.
The runner executes trusted files once with your permissions and provides no
isolation. Target code can access files and the network. Diagnostics never
apply edits, install packages, run SQL or persist reports.

For example, `python -m errorbuddy examples/automatic.py` intentionally fails.
The native traceback is followed by a report like this one.

```text
ERR-02 TypeError at examples/automatic.py:5
    print("Age " + age)
Cause: The + operator received str and int operands.
Check: If the intended output is text, convert the integer to str.
Possible fix: "Age " + str(age)
```

## Classify production exceptions

```python
from errorbuddy import diagnose

event = diagnose(TimeoutError(), db_category="timeout", operation="commit")
assert event["rule_id"] == "DB-05"
assert event["write_outcome"] == "unknown"
```

`diagnose(error, *, db_category=None, operation="unknown")` accepts an ordinary
exception and returns a fresh dictionary. It does no logging, traceback
inspection or source reading. See the [event catalog](CATALOG.md) for accepted
values and stable IDs. Invalid types raise `TypeError` and unknown option
strings raise `ValueError`. A database category is a host assertion.
**A timeout cannot establish whether a write took effect.** Reconcile the
result before replay. The host owns transactions, retries, logging and client
responses. [The commit example](examples/production.py) preserves the original
exception if the log handler fails.

Keep events internal and responses generic. Use rule ID and operation for
grouping. Disable exception and stack formatting in logs. Outer handlers,
tracebacks, previous hooks and source literals can disclose credentials,
values or paths. Source settings affect only the added report. Avoid sharing
terminal output without reviewing it.

## Troubleshooting and limits

- For missing hints, check that source is local, unchanged and readable.
  Analysis reads at most 256 KiB. Ambiguous expressions, unsupported syntax
  and unavailable source receive more general guidance. Matching requires a
  unique case-sensitive score of at least 0.80, at most 500 candidates and
  strings of at most 128 characters. Edits are conditional examples.
- For missing automatic reports, check whether the exception was caught or
  another library replaced the hook. Use manual reporting in workers, threads
  and async handlers. Exception groups get one summary. External kills, hangs
  and native crashes require host monitoring.
- If SQLite support is absent, use a validated host category. Generic driver
  messages never establish a specific database error.
- For import errors, install the wheel with the same interpreter used to run
  your program. Registry publication is outside this checkout.

## Verification

Run these from the checkout after building the wheel. The offline check
requires a recent pip with the `--python` option.

```sh
python -m unittest discover -v
python -m tools.offline
python -m tools.benchmark
```

See [milestones](MILESTONES.md), [requirements](ErrorBuddy-SRS.md),
[release evidence](EVIDENCE.md) and [changes](CHANGELOG.md).
