import gc
import os
import tempfile
import unittest
import weakref
from pathlib import Path
from unittest.mock import patch

from errorbuddy._analysis import closest
from errorbuddy._source import MAX_BYTES, source_line
from tests.test_api import capture, report


class AnalysisTests(unittest.TestCase):
    def test_examples(self):
        items = [1, 2, 3]
        user = {"username": "private"}
        text = "secret"
        def conversion():
            return int("three")

        def index():
            return items[5]

        def key():
            return user["usernme"]

        def attribute():
            return text.uppper()

        def missing_module():
            import nonexistent_errorbuddy_module
        cases = [
            (conversion, "03", "valid integer", "input format"),
            (index, "04", "0 through 2 and -3 through -1", "length"),
            (key, "05", "missing", "username"),
            (attribute, "06", "attribute", "meant upper"),
            (lambda: open("missing-errorbuddy-123.file"), "08", "path", "working directory"),
            (missing_module, "09", "resolve", "active interpreter"),
        ]
        for fn, number, cause, check in cases:
            with self.subTest(number=number):
                error = capture(fn)
                text_report = report(error)
                self.assertIn("ERR-" + number, text_report)
                self.assertIn(cause, text_report)
                self.assertIn(check, text_report)
                self.assertNotIn("Check:", report(error, suggestions=False))
                self.assertEqual(report(error), text_report)
                self.assertNotIn("meant", report(error, show_source=False))

    def test_no_evidence(self):
        for cls in (NameError, TypeError, ValueError, IndexError, KeyError,
                    AttributeError, ZeroDivisionError, FileNotFoundError, ModuleNotFoundError):
            text = report(cls("secret"))
            self.assertNotIn("secret", text)
            self.assertNotIn("meant", text)
            self.assertNotIn("Possible fix", text)

    def test_bounds(self):
        items = []
        empty = capture(lambda: items[0])
        self.assertIn("no valid index", report(empty))
        items.extend([0, 1, 2])
        negative = capture(lambda: items[-4])
        self.assertIn("-3 through -1", report(negative))

    def test_matching_limits(self):
        self.assertEqual(closest("abcde", ["abcdf"]), "abcdf")
        self.assertIsNone(closest("abcde", ["abcdf", "abcda", "abcdb"]))
        self.assertIsNone(closest("abcde", ["abc"]))
        names = ["abcdf"] + [str(i) for i in range(499)]
        self.assertEqual(closest("abcde", names), "abcdf")
        self.assertIsNone(closest("abcde", names + ["one"]))
        self.assertIsNone(closest("a" * 129, ["a" * 128]))
        self.assertIsNone(closest("a" * 128, ["a" * 129]))
        self.assertEqual(closest("a" * 128, ["a" * 127]), "a" * 127)

    def test_privacy(self):
        user = {"username": "VALUE_SECRET"}
        unrelated = "LOCAL_SECRET"
        def failure():
            return user["usernme"]  # SOURCE_SECRET
        error = capture(failure)
        for source in (False, True):
            for variables in (False, True):
                text = report(error, show_source=source, show_variables=variables)
                self.assertEqual("SOURCE_SECRET" in text, source)
                self.assertEqual("username" in text, source)
                self.assertEqual("user (dict)" in text, variables)
                for secret in ("VALUE_SECRET", unrelated, "unrelated"):
                    self.assertNotIn(secret, text)

    def test_no_user_callbacks_or_retention(self):
        calls = []
        class Hostile:
            def trap(self, *args):
                calls.append(1)
                raise AssertionError
            __repr__ = __str__ = __dir__ = __eq__ = __iter__ = __len__ = trap
            upper = property(trap)
        def run():
            obj = Hostile()
            ref = weakref.ref(obj)
            error = capture(lambda: obj.uppper())
            self.assertIn("obj (Hostile)", report(error, show_variables=True))
            return ref
        before = Path(__file__).read_bytes()
        ref = run()
        gc.collect()
        self.assertIsNone(ref())
        self.assertEqual(calls, [])
        self.assertEqual(before, Path(__file__).read_bytes())

    def test_custom_filename(self):
        calls = []

        class Filename(str):
            def trap(self, *args):
                calls.append(1)
                raise AssertionError
            __format__ = __str__ = __len__ = startswith = trap

        code = compile("1 / 0", Filename("example.py"), "exec")
        error = capture(lambda: exec(code, {}))
        calls.clear()
        self.assertIn("ERR-07", report(error))
        self.assertEqual(calls, [])

    def test_source_limits(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "src.py"
            path.write_bytes(b"pass\n" + b" " * (MAX_BYTES - 5))
            self.assertEqual(source_line(str(path), 1), "pass")
            path.write_bytes(path.read_bytes() + b" ")
            self.assertIsNone(source_line(str(path), 1))
            self.assertIsNone(source_line(directory, 1))
        with patch("os.stat", side_effect=AssertionError):
            for path in ("<virtual>", "//host/file", r"\\host\file", "https://host/file"):
                self.assertIsNone(source_line(path, 1))

    def test_changed_and_missing_source(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "test.py"
            code = compile('age=1\n"Age " + age', str(path), "exec")
            error = capture(lambda: exec(code, {}))
            for source in ('"NOT " + age', "bad syntax?", "pass"):
                path.write_text("age=1\n" + source)
                self.assertNotIn("Possible fix", report(error))
            os.unlink(path)
            self.assertNotIn("Possible fix", report(error))
