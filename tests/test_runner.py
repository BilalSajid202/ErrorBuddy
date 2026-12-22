import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import errorbuddy
from tests.test_api import capture, report


def run(*args, direct=False, cwd=None):
    prefix = [] if direct else ["-m", "errorbuddy"]
    env = dict(os.environ, PYTHONPATH=str(Path(errorbuddy.__file__).resolve().parent.parent),
               PYTHONIOENCODING="utf-8", PYTHON_COLORS="0")
    return subprocess.run([sys.executable, *prefix, *args], input="hello\n",
                          capture_output=True, encoding="utf-8", env=env, cwd=cwd, timeout=15)


class RunnerTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(prefix="folder with spaces ")
        self.addCleanup(folder.cleanup)
        self.script = Path(folder.name) / "program.py"

    def test_success(self):
        self.script.with_name("sibling.py").write_text("x = 42")
        self.script.write_text("""
import os, sibling, sys, __main__
print(os.getcwd(), __file__, __name__, __main__.__file__, sys.argv, input(), sibling.x)
print('existing stderr', file=sys.stderr)
""")
        args = self.script, "--help", "--version", "--", "two words"
        native = run(*args, direct=True)
        result = run(*args)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, native.stdout)
        self.assertEqual(result.stderr, native.stderr)
        self.script.rename(self.script.with_name("-script.py"))
        result = run("--", "-script.py", cwd=self.script.parent)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_usage(self):
        self.assertEqual(run("--version").stdout.strip(), errorbuddy.__version__)
        help_text = run("--help").stdout
        for option in ("--show-variables", "--no-source", "--no-suggestions", "Example", "default"):
            self.assertIn(option, help_text)
        for args in ([], ["--oops"], [self.script], [self.script.parent], ["--language", "fr"]):
            result = run(*args)
            self.assertEqual(result.returncode, 2)
            self.assertNotIn("Traceback", result.stderr)
            self.assertEqual(result.stdout, "")

    def test_bad_syntax(self):
        self.script.write_text("if ready\n    import errorbuddy")
        result = run(self.script)
        self.assertEqual(result.returncode, 1)
        self.assertIn("SyntaxError", result.stderr)
        added = result.stderr.split("ERR-10 ", 1)[1]
        self.assertIn("program.py:1", added)
        self.assertIn("Possible fix: if ready:", added)
        self.assertNotIn("__main__.py", added)
        self.assertNotIn("Possible fix", run("--no-suggestions", self.script).stderr)
        self.assertNotIn("if ready", run("--no-source", self.script).stderr.split("ERR-10 ")[1])
        self.script.write_bytes(b"# coding: latin-1\n# \xe9\n  pass\n")
        result = run(self.script)
        self.assertIn("ERR-10 IndentationError", result.stderr)
        self.assertIn("block", result.stderr)

    def test_chain_and_repeat_enable(self):
        self.script.write_text("""
import errorbuddy
errorbuddy.enable()
print("once")
try:
    raise ValueError("original")
except ValueError as e:
    raise LookupError("last") from e
""")
        result = run(self.script)
        self.assertEqual(result.stdout, "once\n")
        self.assertEqual(result.returncode, 1)
        self.assertIn("ValueError: original", result.stderr)
        self.assertIn("LookupError: last", result.stderr)
        self.assertIn("GENERIC LookupError", result.stderr)
        self.assertEqual(result.stderr.count("Cause:"), 1)

    def test_exit(self):
        for statement in ("raise SystemExit(7)", "raise KeyboardInterrupt", "raise GeneratorExit"):
            self.script.write_text(statement)
            result = run(self.script)
            self.assertEqual(result.returncode, run(self.script, direct=True).returncode)
            self.assertNotIn("Cause:", result.stderr)

    def test_options(self):
        self.script.write_text('age = 20\nprint("Age " + age)')
        result = run("--no-source", "--show-variables", "--no-suggestions", self.script)
        self.assertEqual(result.returncode, 1)
        self.assertIn("TypeError", result.stderr)
        added = result.stderr.split("ERR-02 ")[1]
        self.assertIn("age (int)", added)
        self.assertNotIn("Age ", added)
        self.assertNotIn("Check:", added)

    @unittest.skipUnless(sys.version_info >= (3, 11), "groups require Python 3.11")
    def test_group(self):
        text = report(ExceptionGroup("secret", [ValueError("secret")]))
        self.assertIn("GROUP", text)
        self.assertNotIn("secret", text)

    def test_syntax_without_context(self):
        self.assertNotIn("colon", report(SyntaxError("expected ':'")))
        virtual = capture(lambda: exec(compile("1/0", "<virtual>", "exec")))
        self.assertIn("ERR-07", report(virtual))
        self.assertNotIn("1/0", report(virtual))
