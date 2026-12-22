"""Short-lived source evidence for development reports."""

import ast
import difflib
import io
import os
import stat
import tokenize

from ._rules import RULES, classify

MAX_BYTES = 256 * 1024


def source_line(path, number):
    if not path or path.startswith(("<", "//", "\\\\")) or "://" in path:
        return None
    try:
        info = os.stat(path)
        if not stat.S_ISREG(info.st_mode) or info.st_size > MAX_BYTES:
            return None
        with open(path, "rb") as stream:
            data = stream.read(MAX_BYTES)
        encoding, _ = tokenize.detect_encoding(io.BytesIO(data).readline)
        return data.decode(encoding).splitlines()[number - 1]
    except (OSError, ValueError, LookupError, SyntaxError):
        return None


def lookup(frame, name):
    for scope in (frame.f_locals, frame.f_globals, frame.f_builtins):
        if type(scope) is dict:
            for key, value in scope.items():
                if type(key) is str and key == name:
                    return value
    return MISSING


MISSING = object()


def closest(query, names):
    if type(query) is not str or len(query) > 128:
        return None
    pool = set()
    for name in names:
        if type(name) is str:
            if len(name) > 128 or len(pool) >= 500:
                return None
            pool.add(name)
    best, winner = 0.8, None
    for name in pool:
        score = difflib.SequenceMatcher(None, query, name, autojunk=False).ratio()
        if score > best or (score == best and best == 0.8 and winner is None):
            winner, best = name, score
        elif score == best:
            winner = None
    return winner if winner != query else None


def type_name(value):
    return type.__dict__["__name__"].__get__(type(value))


def analyze(error, tb, suggestions, show_source, show_variables):
    rule = classify(error)
    cause, check = RULES[rule]
    variables = []
    example = line = None
    if tb and (show_source or show_variables):
        frame = tb.tb_frame
        line = source_line(frame.f_code.co_filename, tb.tb_lineno)
    if line:
        try:
            nodes = list(ast.walk(ast.parse(line.strip())))
        except (SyntaxError, ValueError, RecursionError):
            nodes = []
        if show_variables:
            for node in nodes:
                if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load):
                    value = lookup(frame, node.id)
                    if value is not MISSING:
                        variables.append(f"{node.id} ({type_name(value)})")
        edits = suggestions and show_source
        if rule == "ERR-01" and edits:
            name = NameError.name.__get__(error)
            if type(name) is str and any(isinstance(n, ast.Name) and n.id == name for n in nodes):
                scopes = (frame.f_locals, frame.f_globals, frame.f_builtins)
                match = closest(name, (k for scope in scopes if type(scope) is dict for k in scope))
                if match:
                    check = f"Check whether you meant {match}."
        if rule == "ERR-02":
            adds = [n for n in nodes if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Add)]
            if len(adds) == 1:
                left, right = adds[0].left, adds[0].right
                if (isinstance(left, ast.Constant) and type(left.value) is str
                        and isinstance(right, ast.Name) and type(lookup(frame, right.id)) is int):
                    cause = "The + operator received str and int operands."
                    if edits:
                        check = "If the intended output is text, convert the integer to str."
                        example = f"{ast.get_source_segment(line.strip(), left)} + str({right.id})"
    return rule, cause, check if suggestions else None, line if show_source else None, variables, example
