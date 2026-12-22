"""Public development APIs. Only enable() changes reporting behavior."""

import sys
import unicodedata
from threading import local

from ._analysis import analyze, syntax_field, type_name
from ._rules import RULES, derives

_installed = None
_busy = local()


def _options(language, suggestions, show_source, show_variables):
    options = suggestions, show_source, show_variables
    if type(language) is not str or any(type(v) is not bool for v in options):
        raise TypeError("Expected a language string and Boolean switches")
    if language != "en":
        raise ValueError("Only English is supported")
    return options


def _short(text):
    # Bound both code points and terminal columns, including escaped controls.
    output = []
    width = 0
    for char in text[:121].expandtabs(8):
        token = char if char.isprintable() else ascii(char)[1:-1]
        columns = 2 if len(token) == 1 and unicodedata.east_asian_width(char) in "WF" else len(token)
        if width + columns > 120:
            while width > 117:
                width -= output.pop()[1]
            return "".join(item for item, _ in output) + "..."
        output.append((token, columns))
        width += columns
    return "".join(item for item, _ in output)


def _render(header, cause, check, line, variables, example, marker=None):
    rows = [header]
    if line:
        rows.append("    " + line[:121].expandtabs(8))
        if marker:
            rows.append("    " + marker)
    rows.append("Cause: " + cause)
    if variables:
        rows.append("Variables: " + ", ".join(variables))
    if check:
        rows.append("Check: " + check)
    if example:
        rows.append("Possible fix: " + example)
    return "".join(_short(row) + "\n" for row in rows)


def _report(error, tb, options):
    while tb and tb.tb_next:
        tb = tb.tb_next
    header = type_name(error)
    if derives(type(error), SyntaxError):
        path = syntax_field(error, "filename")
        number = syntax_field(error, "lineno", int)
        if path:
            header += f" at {path}"
        if number and 0 < number <= sys.maxsize:
            header += f":{number}" if path else f" at line {number}"
    elif tb:
        path = tb.tb_frame.f_code.co_filename
        if type(path) is str and path:
            header += f" at {path}:{tb.tb_lineno}"
        else:
            header += f" at line {tb.tb_lineno}"
    try:
        rule, *parts = analyze(error, tb, *options)
        return _render(f"{rule} {header}", *parts)
    except Exception:
        return _short("FALLBACK " + header) + "\nCause: " + RULES["FALLBACK"][0] + "\n"


def _write(stream, report):
    try:
        stream.write(report)
    except UnicodeEncodeError:
        stream.write(report.encode("ascii", "replace").decode("ascii"))


def explain(error, *, language="en", suggestions=True, show_source=True,
            show_variables=False, file=None):
    """Write one additional report without delegating to any exception hook."""
    options = _options(language, suggestions, show_source, show_variables)
    if not derives(type(error), BaseException):
        raise TypeError("Expected an exception")
    stream = sys.stderr if file is None else file
    if not callable(getattr(stream, "write", None)):
        raise TypeError("Expected a writable text stream")
    if getattr(_busy, "active", False):
        return
    _busy.active = True
    try:
        tb = BaseException.__traceback__.__get__(error)
        _write(stream, _report(error, tb, options))
    finally:
        _busy.active = False


class _Hook:
    def __init__(self, previous, options):
        self.previous = previous
        self.options = options

    def __call__(self, cls, error, tb):
        if self is not _installed:
            # A foreign hook can retain an old wrapper as its delegate. Keep
            # the chain to Python intact without appending a second report.
            return self.previous(cls, error, tb)
        if getattr(_busy, "active", False):
            return
        _busy.active = True
        try:
            try:
                self.previous(cls, error, tb)
            except Exception:
                if self.previous is not sys.__excepthook__:
                    try:
                        sys.__excepthook__(cls, error, tb)
                    except Exception:
                        pass
            if not any(derives(cls, control) for control in (SystemExit, GeneratorExit, KeyboardInterrupt)):
                _write(sys.stderr, _report(error, tb, self.options))
        except BaseException:
            # A broken reporting path must not replace the uncaught failure.
            pass
        finally:
            _busy.active = False


def enable(*, language="en", suggestions=True, show_source=True, show_variables=False):
    """Append reports after the current main-thread hook's native diagnostic."""
    global _installed
    options = _options(language, suggestions, show_source, show_variables)
    if _installed is not None and sys.excepthook is _installed:
        _installed.options = options
    else:
        _installed = _Hook(sys.excepthook, options)
        sys.excepthook = _installed


def disable():
    """Restore the previous hook if this installation still owns it."""
    global _installed
    if _installed is not None and sys.excepthook is _installed:
        sys.excepthook = _installed.previous
    _installed = None
