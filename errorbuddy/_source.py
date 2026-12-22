"""Read a bounded local excerpt and identify the faulting AST node."""

import ast
import io
import os
import stat
import tokenize
from itertools import islice

MAX_BYTES = 256 * 1024


def source_line(path, number):
    if (type(path) is not str or not path or type(number) is not int or number < 1
            or path.startswith("<") or path.replace("\\", "/").startswith("//")
            or "://" in path):
        return None
    try:
        info = os.stat(path)
        if not stat.S_ISREG(info.st_mode) or info.st_size > MAX_BYTES:
            return None
        with open(path, "rb") as stream:
            data = stream.read(MAX_BYTES)
        encoding, _ = tokenize.detect_encoding(io.BytesIO(data).readline)
        with io.TextIOWrapper(io.BytesIO(data), encoding=encoding) as text:
            return next(islice(text, number - 1, number), "").rstrip("\n")
    except (OSError, ValueError, LookupError, SyntaxError, OverflowError):
        return None


def failure_node(line, tb, kind):
    """CPython instruction and AST columns both count UTF-8 bytes."""
    if not line or len(line) > 4096 or kind is None:
        return None
    stripped = line.lstrip()
    indent = len(line) - len(stripped)
    try:
        tree = ast.parse(stripped)
    except (SyntaxError, ValueError, RecursionError):
        return None
    nodes = [n for n in ast.walk(tree) if isinstance(n, kind)]
    code = tb.tb_frame.f_code
    precise = False
    if hasattr(code, "co_positions") and tb.tb_lasti >= 0:
        index = tb.tb_lasti // 2
        position = next(islice(code.co_positions(), index, index + 1), None)
        if position and position[2] is not None:
            precise = True
            start, end, col, stop = position
            if start != end or start != tb.tb_lineno:
                return None
            nodes = [n for n in nodes if n.col_offset + indent == col
                     and n.end_col_offset + indent == stop]
    if not precise:
        if len(tree.body) != 1:
            return None
        # Without instruction columns avoid choosing between sibling expressions.
        for part in ast.walk(tree):
            if isinstance(part, (ast.Tuple, ast.List, ast.BoolOp)) and len(
                    part.values if isinstance(part, ast.BoolOp) else part.elts) > 1:
                return None
            if isinstance(part, ast.Call) and len(part.args) + len(part.keywords) > 1:
                return None
    return nodes[0] if len(nodes) == 1 else None
