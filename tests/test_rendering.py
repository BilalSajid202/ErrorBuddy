import io
import sys
from types import SimpleNamespace
import unittest

import errorbuddy
from errorbuddy._api import _short
from errorbuddy._source import failure_node
from tests.test_api import capture, report
import ast


class RenderingTests(unittest.TestCase):
    def test_controls_and_encoding(self):
        err = SyntaxError("bad", ("é\x1b[31m\n.py", 1, 2, "\t☃\x1b" + "x" * 300))
        output = report(err)
        self.assertNotIn("\x1b", output)
        self.assertNotIn("\t", output)
        self.assertIn("...", output)
        self.assertIn("Cause:", output)
        lines = output.splitlines()
        self.assertEqual(lines[1].index("☃"), lines[2].index("^"))
        self.assertLessEqual(len(lines), 20)
        self.assertTrue(all(len(row) <= 120 for row in lines))
        self.assertLessEqual(len(_short("界" * 200)), 62)
        with io.TextIOWrapper(io.BytesIO(), encoding="ascii") as stream:
            errorbuddy.explain(err, file=stream)
            stream.flush()
            self.assertIn(b"Cause:", stream.buffer.getvalue())

    def test_terminal_equivalence_and_order(self):
        class Terminal(io.StringIO):
            def isatty(self):
                return True
        age = 20
        def fail():
            return "age" + age
        error = capture(fail)
        stream = Terminal()
        errorbuddy.explain(error, file=stream, show_variables=True)
        text = stream.getvalue()
        self.assertEqual(text, report(error, show_variables=True))
        sections = ("ERR-02", "return", "Cause:", "Variables:", "Check:", "Possible fix:")
        offsets = [text.index(section) for section in sections]
        self.assertEqual(offsets, sorted(offsets))

    def test_ambiguous_line(self):
        tb = SimpleNamespace(tb_frame=SimpleNamespace(f_code=object()))
        for line in ('"a" + x; "b" + y', 'fn("a" + x, missing())'):
            self.assertIsNone(failure_node(line, tb, ast.BinOp))

    def test_previous_hook_recursion(self):
        previous = sys.excepthook
        try:
            def recursive(cls, error, tb):
                sys.excepthook(cls, error, tb)
            sys.excepthook = recursive
            errorbuddy.enable()
            from contextlib import redirect_stderr
            with redirect_stderr(io.StringIO()) as stream:
                sys.excepthook(Exception, Exception(), None)
            self.assertEqual(stream.getvalue().count("Cause:"), 1)
        finally:
            errorbuddy.disable()
            sys.excepthook = previous
