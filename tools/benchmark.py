"""Run from the checkout with python -m tools.benchmark."""

import errno
import gzip
import hashlib
import io
import json
import platform
from pathlib import Path
from statistics import median
import sys
from time import perf_counter_ns

import errorbuddy
from errorbuddy._rules import DATABASE

ROOT = Path(__file__).resolve().parent.parent


def loop():
    total = 0
    for i in range(1_000_000):
        total += i
    return total


def timed(function, *args, **kwargs):
    start = perf_counter_ns()
    function(*args, **kwargs)
    return perf_counter_ns() - start


def fixtures():
    username = "user"
    age = 20
    items = [1, 2, 3]
    user = {"username": "user"}
    text = ""
    count = 0
    for example in range(1, 11):
        try:
            if example == 1:
                print(usernme)
            elif example == 2:
                print("Age " + age)
            elif example == 3:
                int("three")
            elif example == 4:
                print(items[5])
            elif example == 5:
                print(user["usernme"])
            elif example == 6:
                text.uppper()
            elif example == 7:
                print(age / count)
            elif example == 8:
                open("errorbuddy-nonexistent-001.txt")
            elif example == 9:
                import errorbuddy_nonexistent_module
            else:
                compile("if ready\n    pass", "example.py", "exec")
        except Exception as error:
            yield f"ERR-{example:02}", error
        else:
            raise RuntimeError("Expected a failure")


def samples():
    results = {"enabled": [], "disabled": []}
    loop()
    for i in range(15):
        for enabled in (bool(i % 2), not i % 2):
            if enabled:
                errorbuddy.enable()
            else:
                errorbuddy.disable()
            results["enabled" if enabled else "disabled"].append(timed(loop))
    errorbuddy.disable()
    for rule, error in fixtures():
        output = io.StringIO()
        for _ in range(10):
            errorbuddy.explain(error, file=output)
        assert output.getvalue().startswith(rule)
        results[rule] = [timed(errorbuddy.explain, error, file=io.StringIO()) for _ in range(100)]
    cases = [(Exception(), category) for category in DATABASE]
    cases.extend((error, None) for error in (
        TimeoutError(), ConnectionRefusedError(), ConnectionResetError(), PermissionError(),
        OSError(errno.ENOSPC, ""), OSError(errno.EMFILE, ""), MemoryError(),
        RecursionError(), RuntimeError(),
    ))
    times = []
    for i in range(10100):
        error, category = cases[i % len(cases)]
        times.append(timed(errorbuddy.diagnose, error, db_category=category))
    results["production"] = times[100:]
    return results


def main():
    raw = samples()
    ratio = median(raw["enabled"]) / median(raw["disabled"])
    p95 = {key: sorted(values)[len(values) * 95 // 100 - 1] / 1e6
           for key, values in raw.items() if key not in ("enabled", "disabled")}
    summary = {
        "python": sys.version, "platform": platform.platform(), "cpu": platform.processor(),
        "version": errorbuddy.__version__,
        "benchmark_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "enabled_median_ms": median(raw["enabled"]) / 1e6,
        "disabled_median_ms": median(raw["disabled"]) / 1e6,
        "ratio": ratio, "p95_ms": p95,
    }
    print(json.dumps(summary, indent=2))
    directory = ROOT / "evidence"
    directory.mkdir(exist_ok=True)
    (directory / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    with gzip.open(directory / "samples-ns.json.gz", "wt", encoding="utf-8") as stream:
        json.dump(raw, stream)
    if abs(ratio - 1) > 0.05 or p95["production"] > 2 or max(p95.values()) > 100:
        raise SystemExit("Timing gate failed")


if __name__ == "__main__":
    main()
