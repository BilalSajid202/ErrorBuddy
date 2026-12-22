"""Execute a single trusted Python file with diagnostics enabled."""

import argparse
import os
import sys
from types import ModuleType

from . import __version__, enable


def main():
    parser = argparse.ArgumentParser(
        prog="python -m errorbuddy", allow_abbrev=False,
        description="Run a trusted Python file once with your permissions. No sandbox.",
        epilog=('Example: python -m errorbuddy "my project/main.py" --limit 5\n'
                "Settings affect the added report only. Native tracebacks and the "
                "program can expose sensitive data. No automatic fixes or installs."),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument("--language", choices=["en"], default="en", help="language (default: en)")
    parser.add_argument("--no-suggestions", action="store_true", help="omit hints (default: show)")
    parser.add_argument("--no-source", action="store_true", help="omit source (default: show)")
    parser.add_argument("--show-variables", action="store_true", help="show names and types (default: hide)")
    parser.add_argument("script", help="local source file (use -- before a leading hyphen)")
    parser.add_argument("args", nargs=argparse.REMAINDER, help="arguments forwarded unchanged")
    opts = parser.parse_args()
    path = os.path.abspath(opts.script)
    if opts.script.replace("\\", "/").startswith("//") or not os.path.isfile(path):
        parser.error("expected a local Python source file")
    try:
        with open(path, "rb") as source:
            data = source.read()
    except OSError:
        parser.error("cannot read the target file")

    enable(language=opts.language, suggestions=not opts.no_suggestions,
           show_source=not opts.no_source, show_variables=opts.show_variables)
    sys.argv = [opts.script, *opts.args]
    sys.path[0:1] = [os.path.dirname(os.path.realpath(path))]
    target = ModuleType("__main__")
    target.__file__ = path
    target.__cached__ = None
    sys.modules["__main__"] = target
    code = compile(data, path, "exec", dont_inherit=True)
    del data
    exec(code, target.__dict__)


if __name__ == "__main__":
    main()
