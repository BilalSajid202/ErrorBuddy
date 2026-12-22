import asyncio
from concurrent.futures import ThreadPoolExecutor
import errno
import json
import subprocess
import sys
import unittest
from unittest.mock import Mock, patch

from errorbuddy import diagnose
from errorbuddy._rules import CORE, DATABASE, RULES, sqlite3
from tests.test_api import report

RUNTIME = [
    (TimeoutError(), "01", "deadline"), (ConnectionRefusedError(), "02", "listener"),
    (ConnectionResetError(), "03", "peer"), (BrokenPipeError(), "03", "peer"),
    (PermissionError(), "04", "permissions"), (OSError(errno.ENOSPC, ""), "05", "inode"),
    (OSError(errno.EMFILE, ""), "06", "descriptor"), (OSError(errno.ENFILE, ""), "06", "descriptor"),
    (MemoryError(), "07", "memory"), (RecursionError(), "08", "termination"),
    (RuntimeError("out of memory"), "09", "application state"),
]


class ProductionTests(unittest.TestCase):
    def check_event(self, event, rule):
        self.assertEqual(set(event), {"schema_version", "rule_id", "operation", "category",
                                      "summary", "evidence", "next_check", "write_outcome"})
        self.assertEqual(event["rule_id"], rule)
        self.assertEqual(event["schema_version"], "1")
        self.assertEqual(event["write_outcome"], "unknown")
        self.assertIn(event["category"], ("python", "runtime", "database", "unknown"))
        self.assertIn(event["evidence"], ("unknown", "native_code", "exception_class", "caller_category"))
        self.assertTrue(all(type(v) is str and v.isascii() and len(v.splitlines()) == 1 for v in event.values()))
        encoded = json.dumps(event, separators=(",", ":"))
        self.assertLessEqual(len(encoded), 1024)
        self.assertNotIn("SECRET", encoded)

    def test_database(self):
        categories = ("integrity", "connection", "authentication", "permission", "timeout",
                      "contention", "statement", "deadlock", "pool_timeout", "unknown_database",
                      "read_only", "serialization")
        for number, category in enumerate(categories, 1):
            error = TimeoutError("SECRET")
            event = diagnose(error, db_category=category, operation="write")
            self.check_event(event, f"DB-{number:02}")
            self.assertEqual(event["evidence"], "caller_category")
            self.assertEqual(event["category"], "database")
            self.assertEqual(diagnose(error, operation="write")["rule_id"], "RT-01")
            if category in ("connection", "timeout"):
                self.assertIn("reconcile", event["next_check"].lower())

    @unittest.skipUnless(sqlite3, "SQLite unavailable")
    def test_sqlite(self):
        connection = sqlite3.connect(":memory:")
        self.addCleanup(connection.close)
        connection.execute("CREATE TABLE SECRET (value UNIQUE)")
        connection.execute("INSERT INTO SECRET VALUES (1)")
        with self.assertRaises(sqlite3.IntegrityError) as ctx:
            connection.execute("INSERT INTO SECRET VALUES (1)")
        statements = []
        connection.set_trace_callback(statements.append)
        self.check_event(diagnose(ctx.exception), "DB-01")
        self.assertEqual(statements, [])
        for code, rule in [(5, "06"), (6, "06"), (8, "11"), (2067, "01"), (517, "06")]:
            error = sqlite3.ProgrammingError("SECRET")
            error.sqlite_errorcode = code
            self.check_event(diagnose(error), "DB-" + rule)
            self.assertEqual(diagnose(error)["evidence"], "native_code")
            self.assertEqual(diagnose(error, db_category="deadlock")["rule_id"], "DB-08")
            self.assertNotIn("Check:", report(error, suggestions=False))
        for cls, rule in [(sqlite3.OperationalError, "10"), (sqlite3.IntegrityError, "01"),
                          (sqlite3.ProgrammingError, "07")]:
            self.check_event(diagnose(cls("deadlock timeout SECRET")), "DB-" + rule)

    def test_no_sqlite(self):
        subprocess.run([sys.executable, "-c", """
import sys
sys.modules['sqlite3'] = None
import errorbuddy
assert errorbuddy.diagnose(TimeoutError())['rule_id'] == 'RT-01'
"""], check=True)

    def test_runtime_and_core(self):
        for error, suffix, check in RUNTIME:
            event = diagnose(error)
            self.check_event(event, "RT-" + suffix)
            self.assertIn(check, event["next_check"])
            self.assertIn("RT-" + suffix, report(error))
            self.assertNotIn("Check:", report(error, suggestions=False))
            self.check_event(diagnose(OSError("SECRET " + check)), "GENERIC")
        for cls, rule in CORE:
            self.check_event(diagnose(cls("SECRET")), rule)
        self.assertEqual(len(RULES), 34)

    def test_restricted_evidence(self):
        calls = []
        class SECRET(Exception):
            def trap(self, *args):
                calls.append(1)
                raise AssertionError
            __getattribute__ = __str__ = __repr__ = trap
        error = SECRET("SELECT SECRET", "url/SECRET", {"token": "SECRET"})
        with patch("builtins.open", side_effect=AssertionError), patch("sys.stderr") as stream:
            event = diagnose(error, operation="commit")
            stream.write.assert_not_called()
        self.check_event(event, "GENERIC")
        self.assertEqual(calls, [])
        if sys.version_info >= (3, 11):
            self.check_event(diagnose(ExceptionGroup("SECRET", [error])), "GROUP")
        with patch("errorbuddy._production.classify", side_effect=RuntimeError("SECRET")):
            event = diagnose(error, operation="write")
            self.check_event(event, "FALLBACK")
            self.assertEqual(event["operation"], "unknown")

    def test_invalid(self):
        for error in (None, asyncio.CancelledError(), KeyboardInterrupt(), SystemExit(), GeneratorExit()):
            with self.assertRaises(TypeError):
                diagnose(error)
        for key in ("db_category", "operation"):
            for value, expected in [(1, TypeError), ("SECRET", ValueError), (type("X", (str,), {})("SECRET"), TypeError)]:
                with self.assertRaises(expected) as caught:
                    diagnose(ValueError(), **{key: value})
                self.assertNotIn("SECRET", str(caught.exception))

    def test_concurrency(self):
        options = list(DATABASE.items())
        hook = sys.excepthook
        def check(index):
            category, rule = options[index % len(options)]
            operation = ("read", "commit", "write")[index % 3]
            event = diagnose(Exception(), db_category=category, operation=operation)
            self.assertEqual((event["rule_id"], event["operation"]), (rule, operation))
            event.clear()
        with ThreadPoolExecutor(max_workers=8) as pool:
            list(pool.map(check, range(10000)))
        async def task(start):
            for i in range(100):
                check(start + i)
                await asyncio.sleep(0)
        async def run():
            await asyncio.gather(*(task(i) for i in range(100)))
        asyncio.run(run())
        self.assertIs(sys.excepthook, hook)

    def test_commit_boundary(self):
        connection = Mock()
        original = TimeoutError("SECRET")
        connection.commit.side_effect = original
        log = Mock(side_effect=OSError("unavailable"))
        with self.assertRaises(TimeoutError) as caught:
            try:
                connection.commit()
            except TimeoutError as error:
                try:
                    log(diagnose(error, db_category="timeout", operation="commit"))
                except Exception:
                    pass
                raise
        self.assertIs(caught.exception, original)
        connection.commit.assert_called_once_with()
        self.assertEqual(len(connection.mock_calls), 1)
        self.check_event(log.call_args.args[0], "DB-05")
