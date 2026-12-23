# ErrorBuddy

[![PyPI version](https://img.shields.io/pypi/v/errorbuddy-offline)](https://pypi.org/project/errorbuddy-offline/)
[![Monthly PyPI downloads](https://img.shields.io/pypi/dm/errorbuddy-offline)](https://pypistats.org/packages/errorbuddy-offline)
[![Build status on main](https://img.shields.io/github/actions/workflow/status/BilalSajid202/ErrorBuddy/acceptance.yml?branch=main&label=build)](https://github.com/BilalSajid202/ErrorBuddy/actions/workflows/acceptance.yml?query=branch%3Amain)

**Offline Python diagnostics for local development and production exception handlers.**

ErrorBuddy adds a short explanation and a next check to a Python failure.
During development it can point to the failing line, show relevant variable
types and suggest a possible edit. In a service or worker it can instead
return a small JSON-compatible event without including the exception message,
SQL, source code or local values.

**CPython 3.10–3.14** · **Windows, macOS and Linux** · **MIT** · **Zero runtime dependencies**

Install [ErrorBuddy from PyPI](https://pypi.org/project/errorbuddy-offline/) in a fresh virtual environment.

```sh
pip install errorbuddy-offline
```

[Install](#installation) · [Quick start](#quick-start) · [CLI](#command-line-runner) ·
[Python API](#development-api) · [Production](#production-diagnostics) ·
[Coverage](#rule-coverage) · [Privacy](#privacy-and-limits) ·
[Troubleshooting](#troubleshooting) · [Verification](#verification)

## Choose an interface

| What you need | Use | Result |
| --- | --- | --- |
| Find a syntax error before a script can run | `python -m errorbuddy app.py` | Python's diagnostic followed by an explanation on stderr |
| Explain uncaught exceptions in a local program | `errorbuddy.enable()` | One additional report after the previous main-thread hook |
| Inspect a caught exception without changing hooks | `errorbuddy.explain(error)` | One text report to stderr or a stream you choose |
| Classify a failure at an API, worker or transaction boundary | `errorbuddy.diagnose(error)` | A fresh dictionary with a stable rule ID and a next check |

Importing ErrorBuddy leaves exception hooks, streams and logging unchanged.
All analysis runs locally. The library needs no API keys, account, configuration
files, model downloads or background service.

## Installation

The **distribution** is `errorbuddy-offline`. The **Python import** and
**module runner** use `errorbuddy`. The separate PyPI distribution named
`errorbuddy` uses the same import path. Install this project in a fresh
environment and keep the two distributions separate.

### Create a virtual environment

Run the commands for your shell. Use the same interpreter for installation
and execution. On systems where Python 3 is called `python3`, use that
command to create the environment.

**Windows PowerShell**

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

**macOS or Linux**

```sh
python3 -m venv .venv
source .venv/bin/activate
```

You can also skip activation and call the environment's interpreter directly
as `.\.venv\Scripts\python.exe` on Windows or `.venv/bin/python` on macOS and Linux.

### Install from PyPI

Install the latest release and check the version using the same interpreter.

```sh
python -m pip install errorbuddy-offline
python -m errorbuddy --version
```

To pin [version 1.0.1](https://pypi.org/project/errorbuddy-offline/1.0.1/),
use `python -m pip install errorbuddy-offline==1.0.1`.

### Install from a wheel

Download the wheel from [PyPI's release files](https://pypi.org/project/errorbuddy-offline/1.0.1/#files)
and copy it to the working directory on the offline machine. No build tools or
package index are needed on the target.

```sh
python -m pip install --no-index --no-deps ./errorbuddy_offline-1.0.1-py3-none-any.whl
```

The [GitHub Actions workflow](https://github.com/BilalSajid202/ErrorBuddy/actions/workflows/acceptance.yml)
produces a `distributions` artifact containing the wheel and source archive.
Extract the artifact before installing the wheel.

### Install from a checkout

From the repository root, install the local project with pip. This may fetch
build dependencies. To build without a network connection, see
[Verification](#verification).

```sh
python -m pip install .
```

### Verify the installation

Run these checks **outside the repository** so the local source tree cannot
mask a missing installation.

```sh
python -m errorbuddy --version
python -c "from importlib.metadata import version; import errorbuddy; print(version('errorbuddy-offline'), errorbuddy.__file__)"
```

The version should be `1.0.1`, and the module path should point into the
environment you installed into.

## Quick start

Save the following as `demo.py`. The last line intentionally combines a
string and an integer.

```python
age = 20
print("Age " + age)
```

Run the file with variable types enabled.

```sh
python -m errorbuddy --show-variables demo.py
```

Python prints its normal traceback. ErrorBuddy then adds the following
report, with the path shortened here for readability.

```text
ERR-02 TypeError at demo.py:2
    print("Age " + age)
Cause: The + operator received str and int operands.
Variables: age (int)
Check: If the intended output is text, convert the integer to str.
Possible fix: "Age " + str(age)
```

The command exits with status 1. If your goal is to display the age, replace
the last line with `print("Age " + str(age))` and run it again. The program
prints `Age 20`, exits with status 0 and receives no extra output.

The report separates the observed cause from a possible correction. If the
intended operation was arithmetic, converting the integer to text would
change the meaning of your program. ErrorBuddy never applies the edit.

## Command-line runner

```text
python -m errorbuddy [OPTIONS] SCRIPT [SCRIPT_ARGS ...]
python -m errorbuddy --help
python -m errorbuddy --version
```

| Option | Default | Effect |
| --- | --- | --- |
| `--language en` | `en` | Select English, the language supported in 1.0 |
| `--no-suggestions` | Suggestions on | Hide checks, spelling candidates and possible fixes |
| `--no-source` | Source shown | Hide excerpts, carets, spelling candidates and example edits from the added report |
| `--show-variables` | Off | Show names and types of relevant variables when identifiable |
| `--` | — | End runner options before a filename beginning with a hyphen |
| `-h`, `--help` | — | Print help to stdout and exit |
| `--version` | — | Print the package version to stdout and exit |

Put runner options **before the script path**. Everything after it goes to
the script, including options that look like ErrorBuddy flags.

```sh
python -m errorbuddy "my project/main.py" --limit 5
python -m errorbuddy --no-source --show-variables worker.py --help
python -m errorbuddy -- -daily-job.py
```

In the second command, `worker.py` receives `--help`. Its own output and
argument handling remain under its control.

### Catch a syntax error before execution

An `enable()` call inside a file cannot execute if Python cannot parse it.
Save these two lines as `broken.py` and run `python -m errorbuddy broken.py`.

```python
if ready
    print("Start")
```

When the parser identifies the missing colon, the report includes
`ERR-10` and `Possible fix: if ready:`. That edit addresses the syntax only.
The program still needs a definition for `ready` before it can run.

### Execution and exit status

The runner reads a local source file, respects its declared encoding and
executes it once as `__main__`. It sets `__file__` to the absolute path,
keeps the supplied path in `sys.argv[0]` and puts the script directory first
on the import path. The working directory and standard input stay unchanged.

| Outcome | Exit behavior |
| --- | --- |
| Success, help or version | `0` |
| Uncaught ordinary exception or syntax failure | `1` |
| Invalid runner arguments, missing file, directory or unreadable target | `2` |
| Explicit `SystemExit` or interruption | Python's normal behavior |

The runner adds diagnostics to stderr. The target can still write to either
stream. Redirecting stderr captures **both** the native diagnostic and the
added report. Use `explain(file=...)` when you need the report alone.

Use the runner only with trusted local files. It executes code with your
permissions, including access to the filesystem and network. It accepts a
script path. Module targets, command strings and programs read from stdin
are outside the runner interface.

## Development API

### Explain a caught exception

```python
import io
import errorbuddy

buffer = io.StringIO()
try:
    int("three")
except ValueError as error:
    errorbuddy.explain(error, show_source=False, file=buffer)

print(buffer.getvalue(), end="")
```

`explain()` writes one report and returns `None`. It leaves the exception,
hooks and control flow with the caller. A caught exception carries a traceback
that may support a more precise explanation. A newly constructed exception
such as `ValueError()` still gets a family-level report.

```text
explain(error, *, language="en", suggestions=True, show_source=True,
        show_variables=False, file=None) -> None
enable(*, language="en", suggestions=True, show_source=True,
       show_variables=False) -> None
disable() -> None
```

| Argument | Contract |
| --- | --- |
| `error` | A `BaseException` instance for `explain()` |
| `language` | Only `"en"` is supported |
| `suggestions` | Set to `False` to keep the cause and omit checks and edits |
| `show_source` | Set to `False` to hide source-derived snippets and spelling candidates in the report |
| `show_variables` | Set to `True` to include relevant names and types, even when source display is disabled |
| `file` | A writable text stream for `explain()`. `None` selects the current `sys.stderr` |

Options are keyword-only. Switches require actual booleans. Invalid types
raise `TypeError` and unsupported language strings raise `ValueError`.
Manual stream failures propagate to the caller.

### Explain uncaught main-thread failures

Place the hook near the start of a development entry point.

```python
import errorbuddy

errorbuddy.enable(show_variables=True)
items = ["red", "green", "blue"]
print(items[5])
```

For this list, the report can show length 3, the nonnegative range 0 through 2
and the negative range −3 through −1. It leaves the choice of index to you.

- The first `enable()` remembers the current `sys.excepthook`. On an uncaught
  exception, it delegates to that hook first and then appends one report.
- Repeating `enable()` replaces **all** options. Omitted options return to
  defaults. This also applies to scripts launched with the runner. Leave out
  the in-script `enable()` if the runner should control the settings.
- `disable()` restores the previous hook only while ErrorBuddy owns the current
  hook. Repeated calls are harmless. Disabling before an exception escapes
  also disables automatic reporting for that exception.
- Automatic reports skip `KeyboardInterrupt`, `SystemExit` and `GeneratorExit`.
  Chained exceptions retain their native traceback. The added report explains
  the final failure. Exception groups get a single summary.
- Worker threads, async event loops and notebooks can handle exceptions
  independently. Call `explain()` or `diagnose()` at the boundary you control.

## Production diagnostics

```text
diagnose(error: Exception, *, db_category: str | None = None,
         operation: str = "unknown") -> dict[str, str]
```

Use `diagnose()` in a request handler, job or worker when you want a structured
event without enabling a hook. It performs no logging, source reading or
network I/O. Each call returns a new dictionary. It accepts ordinary
exceptions. Process-control exceptions and `asyncio.CancelledError` stay
with the caller.

### Distinguish an operation from a confirmed database failure

```python
import json
import errorbuddy

failure = TimeoutError()
generic = errorbuddy.diagnose(failure, operation="commit")
assert generic["rule_id"] == "RT-01"

event = errorbuddy.diagnose(
    failure, db_category="timeout", operation="commit"
)
assert event["rule_id"] == "DB-05"
print(json.dumps(event, separators=(",", ":")))
```

The operation tells ErrorBuddy what your code was doing. The explicit
category tells it that the host has identified a database timeout. The
second call produces this event, formatted here for readability.

```json
{
  "schema_version": "1",
  "rule_id": "DB-05",
  "category": "database",
  "operation": "commit",
  "evidence": "caller_category",
  "summary": "Database operation timed out.",
  "next_check": "Check transaction state and reconcile the result before replay.",
  "write_outcome": "unknown"
}
```

**A commit timeout leaves the outcome unknown.** The database may have
committed before the acknowledgement was lost. Check authoritative transaction
state or reconcile the operation using your application's identifiers before
deciding whether to replay it.

### Preserve the original failure

This example assumes the surrounding code has established that a
`TimeoutError` here is a database timeout. Adapt the exception type to your
driver's documented behavior.

```python
import json
import errorbuddy

def commit_order(connection, logger):
    try:
        connection.commit()
    except TimeoutError as error:
        try:
            event = errorbuddy.diagnose(
                error, db_category="timeout", operation="commit"
            )
            logger.error("%s", json.dumps(event, separators=(",", ":")),
                         exc_info=False, stack_info=False)
        except Exception:
            # A reporting failure must leave the transaction error intact.
            pass
        raise
```

The bare `raise` preserves the original timeout. The host owns logging,
transactions, retries, alert thresholds and client responses. Keep the
event in a restricted internal destination. Check outer exception handlers
and log formatters separately because they can still record a raw traceback.

### Event schema and accepted inputs

Schema 1 always has eight string fields. The compact ASCII JSON encoding
fits in 1,024 bytes. Use `rule_id` and `operation` for grouping. Keep unique
request IDs and user data out of metric labels.

| Field | Meaning |
| --- | --- |
| `schema_version` | `"1"` |
| `rule_id` | Stable rule ID or `GENERIC`, `GROUP`, `FALLBACK` |
| `category` | `python`, `database`, `runtime` or `unknown` |
| `operation` | `connect`, `acquire`, `read`, `write`, `commit`, `rollback` or `unknown` |
| `evidence` | `caller_category`, `native_code`, `exception_class` or `unknown` |
| `summary` | Fixed description from the catalog |
| `next_check` | Fixed investigation step |
| `write_outcome` | Always `unknown` in schema 1 |

Pass `db_category=None` for automatic classification. The accepted explicit
categories are `integrity`, `connection`, `authentication`, `permission`,
`timeout`, `contention`, `statement`, `deadlock`, `pool_timeout`,
`unknown_database`, `read_only` and `serialization`. Unknown strings raise
`ValueError`. Invalid argument types raise `TypeError`.

### How classification works

1. An exception group gets `GROUP` without inspecting its members.
2. An explicit database category takes precedence over driver and runtime evidence.
3. SQLite primary codes identify busy or locked resources, integrity violations
   and read-only storage. Extended codes are reduced to their primary code.
4. Without a recognized code, SQLite `IntegrityError` maps to `DB-01`,
   `ProgrammingError` to `DB-07` and other SQLite errors to `DB-10`.
5. Recognized operating-system codes and exception classes select runtime
   and core Python rules. Unsupported exceptions receive `GENERIC`.
   An internal classification failure returns `FALLBACK` with unknown
   operation and evidence.

A generic SQLite `OperationalError` alone cannot establish a deadlock,
authentication failure or missing table. The classifier never reads driver
messages or executes diagnostic SQL. If SQLite support is absent, the other
rules remain available.

## Rule coverage

The [event catalog](https://github.com/BilalSajid202/ErrorBuddy/blob/main/CATALOG.md)
lists every rule, database input, fixed summary and next check. Development
reports can refine these explanations with local evidence.

| Rule | Python family | Example or check |
| --- | --- | --- |
| `ERR-01` | `NameError` | Compare a misspelled name with visible names in scope |
| `ERR-02` | `TypeError` | Explain string and integer addition and suggest a conditional conversion |
| `ERR-03` | `ValueError` | Check text format before integer conversion |
| `ERR-04` | `IndexError` | Explain zero-based indexing and show bounds when available |
| `ERR-05` | `KeyError` | Compare a literal lookup with string keys in a built-in dictionary |
| `ERR-06` | `AttributeError` | Check static names on supported built-in types |
| `ERR-07` | `ZeroDivisionError` | Handle zero explicitly before dividing |
| `ERR-08` | `FileNotFoundError` | Check path spelling and the process working directory |
| `ERR-09` | `ModuleNotFoundError` | Check the module name, interpreter and installed packages |
| `ERR-10` | `SyntaxError` and indentation errors | Check the parser location, block alignment or missing colon |

The 12 database rules cover constraints, connectivity, access, locking,
pooling, statement usage and transaction conflicts. The nine runtime rules
cover timeouts, refused or broken connections, permissions, storage and
descriptor limits, memory exhaustion, recursion and general runtime failures.

## Privacy and limits

| Behavior | Development reports | Production events |
| --- | --- | --- |
| Reads traceback and local source | When available and useful for analysis | Never |
| Can display paths, source literals or spelling candidates | Yes, depending on the available evidence and options | Never |
| Uses runtime values | Selected built-in facts such as type names and sequence lengths | Only trusted numeric error codes alongside class identity and validated inputs |
| Output | Plain text on a stream | Dictionary returned to the caller |
| Recovery actions | None | None |

**Hiding source changes the added report only.** It does not prevent local
source analysis or redact native diagnostics, previous hooks or application
output. Source literals, filenames, dictionary keys and variable names may
be sensitive. Review terminal output before sharing it.

- Development reports use the innermost traceback location or Python's syntax
  location. Virtual paths, identifiable network paths and unavailable files
  can leave the report without a source excerpt.
- Source analysis reads at most 256 KiB per report. Runtime expression analysis
  skips lines over 4,096 characters. Missing or ambiguous evidence can result
  in a general check. A file edited after execution may no longer match the
  traceback.
- Spelling uses case-sensitive `difflib.SequenceMatcher` with `autojunk=False`.
  A unique best score of at least 0.80 is required. Pools over 500 candidates
  or strings over 128 characters skip matching.
- Added reports are plain text, limited to 20 lines and 120 displayed characters
  per line. Truncated text ends in `...`. Native output retains Python's own format.
- The package does not persist reports, transmit telemetry, install dependencies
  or edit source files. It cannot diagnose external process kills, hangs or
  native crashes that never produce a Python exception.

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| `No module named errorbuddy` | Run `python -m pip show errorbuddy-offline` with the same interpreter. From a fresh checkout, use `python -m errorbuddy examples/manual.py` or install the package first. |
| The import succeeds but `diagnose` is missing | Inspect `errorbuddy.__file__`. Check for a local `errorbuddy.py` or a conflicting distribution. Recreate the environment with only `errorbuddy-offline`. |
| The program fails before `enable()` | Use the runner to catch a parse failure in the entry file. |
| The exception has no automatic report | It may have been caught, handled by a worker or intercepted by another hook. Call `explain()` inside the handler. |
| A CLI option appears to have no effect | Put it before the script path. Check for an in-script `enable()` that resets settings. |
| The report has a cause but no proposed edit | Check source availability, report options, expression ambiguity and spelling limits. |
| Source still appears after `--no-source` | Inspect the added report separately from the native traceback. Use `diagnose()` for internal structured events. |
| A database timeout appears as `RT-01` | Supply `db_category="timeout"` only when your application has identified the failing dependency. |

## Verification

From the repository root, run the tests and the three example programs.

```sh
python -m unittest discover -v
python -m errorbuddy examples/manual.py
python -m errorbuddy examples/production.py
python -m errorbuddy examples/automatic.py
```

The manual example catches its error and exits successfully. The production
example simulates a commit timeout without a database. The automatic example
intentionally exits with status 1 after displaying the traceback and report.

With pip and setuptools 77 or newer already installed, build a wheel offline
and check it in a temporary environment. The check needs pip's `--python`
option and a single matching wheel in `dist/`.

```sh
python -m pip wheel --no-index --no-deps --no-build-isolation --wheel-dir dist .
python -m tools.offline
```

The offline check verifies metadata, examples and the installed test suite
with a read-only package, an unusable home path and a Python network audit
hook. Run `python -m tools.benchmark` to measure loop overhead and report
latency. This replaces the local timing samples in `evidence/`.

[Verification results](https://github.com/BilalSajid202/ErrorBuddy/blob/main/EVIDENCE.md) ·
[Release guide](https://github.com/BilalSajid202/ErrorBuddy/blob/main/RELEASING.md) ·
[Changelog](https://github.com/BilalSajid202/ErrorBuddy/blob/main/CHANGELOG.md) ·
[Requirements](https://github.com/BilalSajid202/ErrorBuddy/blob/main/ErrorBuddy-SRS.md) ·
[Milestones](https://github.com/BilalSajid202/ErrorBuddy/blob/main/MILESTONES.md)

## License

ErrorBuddy is distributed under the [MIT License](https://github.com/BilalSajid202/ErrorBuddy/blob/main/LICENSE).
