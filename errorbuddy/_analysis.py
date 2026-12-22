"""Use only static syntax and exact built-in values as development evidence."""

import ast
import difflib
import sys

from ._rules import RULES, classify, derives
from ._source import failure_node, source_line

MISSING = object()
KINDS = {
    "ERR-01": ast.Name, "ERR-02": ast.BinOp, "ERR-03": ast.Call,
    "ERR-04": ast.Subscript, "ERR-05": ast.Subscript,
    "ERR-06": ast.Attribute, "ERR-07": ast.BinOp,
    "ERR-08": ast.Call, "ERR-09": (ast.Import, ast.ImportFrom),
}


def _locals_type():
    # Optimized frames expose a native proxy starting in CPython 3.13.
    return type(sys._getframe().f_locals)


_LOCAL_TYPE = _locals_type()


def scopes(frame):
    for scope in (frame.f_locals, frame.f_globals, frame.f_builtins):
        if type(scope) is dict or type(scope) is _LOCAL_TYPE:
            yield scope


def lookup(frame, name):
    # A dictionary lookup can invoke an unrelated key's custom __eq__.
    for scope in scopes(frame):
        for key, value in scope.items():
            if type(key) is str and key == name:
                return value
    return MISSING


def closest(query, names):
    if type(query) is not str or len(query) > 128:
        return None
    pool = set()
    for index, name in enumerate(names):
        if index >= 500:
            return None
        if type(name) is str:
            if len(name) > 128:
                return None
            pool.add(name)
    best, winner = 0.0, None
    for name in pool:
        score = difflib.SequenceMatcher(None, query, name, autojunk=False).ratio()
        if score > best:
            winner, best = name, score
        elif score == best:
            winner = None
    return winner if best >= 0.8 and winner != query else None


def type_name(value):
    name = type.__dict__["__name__"].__get__(type(value))
    return name if type(name) is str else "unknown"


def _argument(error):
    args = BaseException.args.__get__(error)
    if type(args) is tuple and len(args) == 1 and type(args[0]) is str:
        return args[0]
    return None


def _candidate(rule, error, node, frame):
    if rule == "ERR-01":
        name = NameError.name.__get__(error)
        if type(name) is str and node.id == name and isinstance(node.ctx, ast.Load):
            return closest(name, (key for scope in scopes(frame) for key in scope))
    elif rule == "ERR-05" and isinstance(node.value, ast.Name):
        mapping = lookup(frame, node.value.id)
        key = node.slice
        if (type(mapping) is dict and len(mapping) <= 500 and isinstance(key, ast.Constant)
                and type(key.value) is str and _argument(error) == key.value
                and all(type(k) is str for k in mapping)):
            return closest(key.value, mapping)
    elif rule == "ERR-06":
        name = AttributeError.name.__get__(error)
        obj = AttributeError.obj.__get__(error)
        if (type(name) is str and node.attr == name
                and any(type(obj) is t for t in (str, bytes, list, tuple, dict, set, int, float))):
            return closest(name, vars(type(obj)))
    return None


def _bounds(node, frame):
    if not isinstance(node.value, ast.Name):
        return ""
    value = lookup(frame, node.value.id)
    if not any(type(value) is t for t in (list, tuple, str, bytes, bytearray, range)):
        return ""
    index = node.slice
    sign = 1
    if isinstance(index, ast.UnaryOp) and isinstance(index.op, ast.USub):
        sign, index = -1, index.operand
    if isinstance(index, ast.Constant):
        number = index.value
    elif isinstance(index, ast.Name):
        number = lookup(frame, index.id)
    else:
        return ""
    if type(number) is not int:
        return ""
    try:
        size = len(value)
    except OverflowError:
        return ""
    if -size <= sign * number < size:
        return ""
    if size == 0:
        return " The sequence is empty and has no valid index."
    return f" Length {size}. Valid indices are 0 through {size - 1} and -{size} through -1."


def _variables(node, frame):
    names = {}
    for part in ast.walk(node):
        if isinstance(part, ast.Name) and isinstance(part.ctx, ast.Load):
            value = lookup(frame, part.id)
            if value is not MISSING:
                names[part.id] = f"{part.id} ({type_name(value)})"
    return list(names.values())


def syntax_field(error, key, expected=str):
    value = vars(SyntaxError)[key].__get__(error)
    return value if type(value) is expected else None


def _syntax(error, suggestions, show_source):
    cause, check = RULES["ERR-10"]
    line = syntax_field(error, "text")
    line = line.rstrip("\r\n") if line else None
    example = marker = None
    offset = syntax_field(error, "offset", int)
    if line and offset and 1 <= offset <= min(120, len(line) + 1):
        prefix = line[:offset - 1].expandtabs(8)
        if len(prefix) < 115 and prefix.isprintable():
            marker = " " * len(prefix) + "^"
    if derives(type(error), IndentationError):
        cause = "The indentation does not match the block structure."
        check = "Align the block consistently and check tabs and spaces."
    elif (line and len(line) <= 4096 and syntax_field(error, "msg") == "expected ':'"
          and not line.rstrip().endswith(":")):
        candidate = line.strip() + ":"
        try:
            tree = ast.parse(candidate + "\n    pass")
        except (SyntaxError, ValueError, RecursionError):
            pass
        else:
            if len(tree.body) == 1 and isinstance(tree.body[0], (ast.If, ast.For, ast.While,
                                                                  ast.With, ast.FunctionDef, ast.ClassDef)):
                cause = "The block header is missing a colon."
                check = "Add a colon at the end of the header."
                if show_source and suggestions:
                    example = candidate
    return ("ERR-10", cause, check if suggestions else None, line if show_source else None,
            [], example, marker if show_source else None)


def analyze(error, tb, suggestions, show_source, show_variables):
    rule, _ = classify(error)
    if rule == "ERR-10":
        return _syntax(error, suggestions, show_source)
    cause, check = RULES[rule]
    variables = []
    example = line = None
    if tb and rule not in ("RT-07", "RT-08", "GROUP") and (show_source or rule in KINDS):
        frame = tb.tb_frame
        line = source_line(frame.f_code.co_filename, tb.tb_lineno)
        node = failure_node(line, tb, KINDS.get(rule))
        edits = suggestions and show_source
        if node and show_variables:
            variables = _variables(node, frame)
        if node and rule == "ERR-02" and isinstance(node.op, ast.Add):
            left, right = node.left, node.right
            if (isinstance(left, ast.Constant) and type(left.value) is str
                    and isinstance(right, ast.Name) and type(lookup(frame, right.id)) is int
                    and any(type(c) is str and c == left.value for c in frame.f_code.co_consts)
                    and _argument(error) == 'can only concatenate str (not "int") to str'):
                cause = "The + operator received str and int operands."
                if edits:
                    check = "If the intended output is text, convert the integer to str."
                    example = f"{ast.get_source_segment(line.lstrip(), left)} + str({right.id})"
        elif node and rule == "ERR-03":
            if (isinstance(node.func, ast.Name) and lookup(frame, node.func.id) is int
                    and (_argument(error) or "").startswith("invalid literal for int()")):
                cause = "The text was not a valid integer."
                check = "Check the input format before conversion."
        elif node and rule == "ERR-04":
            cause += _bounds(node, frame)
        elif node and edits:
            match = _candidate(rule, error, node, frame)
            if match:
                check = f"Check whether you meant {match}."
    return rule, cause, check if suggestions else None, line if show_source else None, variables, example
