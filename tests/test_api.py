import io
import subprocess
import sys
import unittest
from unittest.mock import Mock, patch

import errorbuddy


def report(error, **kwargs):
    stream = io.StringIO()
    assert errorbuddy.explain(error, file=stream, **kwargs) is None
    return stream.getvalue()


def capture(function):
    try:
        function()
    except Exception as exc:
        return exc
    raise AssertionError("fixture did not fail")


class InterfaceTests(unittest.TestCase):
    def setUp(self):
        self.addCleanup(setattr, sys, "excepthook", sys.excepthook)
        self.addCleanup(errorbuddy.disable)

    def test_import(self):
        subprocess.run([sys.executable, "-c", """
import sys, warnings, logging, threading
def snapshot():
    return (sys.excepthook, threading.excepthook, sys.unraisablehook,
            sys.stdout, sys.stderr, sys.gettrace(), list(warnings.filters),
            list(logging.root.handlers))
before = snapshot()
import errorbuddy
assert before == snapshot()
"""], check=True)

    def test_lifecycle(self):
        previous = sys.excepthook = Mock()
        errorbuddy.enable(suggestions=False)
        wrapper = sys.excepthook
        self.assertIn("Check:", report(ValueError()))
        errorbuddy.enable(show_source=False)
        self.assertIs(wrapper, sys.excepthook)
        error = capture(lambda: 1 / 0)
        with patch("sys.stderr", new_callable=io.StringIO) as output:
            wrapper(type(error), error, error.__traceback__)
            self.assertEqual(output.getvalue().count("Check:"), 1)
            self.assertNotIn("1 / 0", output.getvalue())
        previous.assert_called_once_with(type(error), error, error.__traceback__)
        errorbuddy.disable()
        errorbuddy.disable()
        self.assertIs(sys.excepthook, previous)
        errorbuddy.enable()
        foreign = sys.excepthook = Mock()
        errorbuddy.disable()
        self.assertIs(sys.excepthook, foreign)
        errorbuddy.enable()
        errorbuddy.disable()
        self.assertIs(sys.excepthook, foreign)

    def test_foreign_hook_delegates_to_old_wrapper(self):
        native = sys.excepthook = Mock()
        errorbuddy.enable()
        saved = sys.excepthook
        sys.excepthook = lambda *args: saved(*args)
        errorbuddy.disable()
        errorbuddy.enable()
        error = ValueError()
        with patch("sys.stderr", new_callable=io.StringIO) as output:
            sys.excepthook(ValueError, error, None)
            self.assertEqual(output.getvalue().count("Cause:"), 1)
        native.assert_called_once_with(ValueError, error, None)

    def test_validation(self):
        before = sys.excepthook
        for field in ("language", "suggestions", "show_source", "show_variables"):
            with self.assertRaises(TypeError):
                errorbuddy.enable(**{field: 1})
        with self.assertRaises(ValueError):
            errorbuddy.enable(language="de")
        self.assertIs(sys.excepthook, before)
        with self.assertRaises(TypeError):
            report("bad")
        with self.assertRaises(TypeError):
            errorbuddy.explain(Exception(), file=42)
        stream = io.StringIO()
        stream.close()
        with self.assertRaises(ValueError):
            errorbuddy.explain(Exception(), file=stream)

    def test_hook_failures_and_controls(self):
        sys.excepthook = Mock(side_effect=ValueError())
        errorbuddy.enable()
        with patch("sys.__excepthook__") as native, patch("sys.stderr", new_callable=io.StringIO) as out:
            for cls in (GeneratorExit, SystemExit, KeyboardInterrupt):
                sys.excepthook(cls, cls(), None)
            self.assertEqual(out.getvalue(), "")
            sys.excepthook(Exception, Exception(), None)
            self.assertEqual(native.call_count, 4)
            self.assertEqual(out.getvalue().count("GENERIC"), 1)
            out.close()
            sys.excepthook(Exception, Exception(), None)

    def test_fallback(self):
        for name in ("analyze", "_render"):
            with patch("errorbuddy._api." + name, side_effect=RuntimeError("secret")):
                text = report(capture(lambda: 1 / 0))
                self.assertIn("FALLBACK ZeroDivisionError at", text)
                self.assertNotIn("secret", text)

    def test_core(self):
        age = 20

        def typo():
            username = "alice"
            return usernme
        def add():
            return "Age " + age
        for error, expected in [
            (capture(typo), "username"), (capture(add), '"Age " + str(age)'),
            (capture(lambda: 1 / 0), "Handle zero"), (Exception(), "GENERIC")
        ]:
            self.assertIn(expected, report(error))
            self.assertNotIn("Check:", report(error, suggestions=False))
