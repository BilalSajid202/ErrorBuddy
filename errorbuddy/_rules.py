"""Static family-level explanations shared by the public interfaces."""

import errno

try:
    import sqlite3
except ImportError:
    sqlite3 = None


RULES = {
    "ERR-01": ("A name is unavailable in this scope.", "Check spelling and where the name is defined."),
    "ERR-02": ("An operation received an incompatible type.", "Check operand and argument types."),
    "ERR-03": ("A value was unsuitable for the operation.", "Check the required format and range."),
    "ERR-04": ("An index was out of range. Indexing starts at zero.", "Check the index against the sequence length."),
    "ERR-05": ("A mapping key was missing.", "Check which keys are available."),
    "ERR-06": ("An attribute was unavailable.", "Check the attribute name and object type."),
    "ERR-07": ("The divisor was zero.", "Handle zero explicitly before dividing."),
    "ERR-08": ("The path could not be found.", "Check path spelling and the working directory."),
    "ERR-09": ("Python could not resolve a module.", "Check the module name, active interpreter and local package availability."),
    "ERR-10": ("Python could not parse the source.", "Check the syntax near the indicated line."),
    "DB-01": ("A database constraint failed.", "Check uniqueness, references and required fields against the intended schema."),
    "DB-02": ("Database connection failed or was lost.", "Check endpoint availability and connection health. Reconcile writes before replay."),
    "DB-03": ("Database authentication failed.", "Check configured identity and credential rotation without printing secrets."),
    "DB-04": ("Database access was denied.", "Verify the active role and required object privileges."),
    "DB-05": ("Database operation timed out.", "Check transaction state and reconcile the result before replay."),
    "DB-06": ("A database resource is busy or locked.", "Check blocking transactions and lock duration."),
    "DB-07": ("Statement or driver usage failed.", "Check parameter binding, schema version and API usage."),
    "DB-08": ("The host reported a deadlock.", "Check transaction state and lock acquisition order."),
    "DB-09": ("Connection checkout timed out.", "Check pool occupancy, long-held connections and release paths."),
    "DB-10": ("Unclassified database failure.", "Review restricted driver diagnostics and transaction state."),
    "DB-11": ("Write access is unavailable.", "Check database mode and storage permissions."),
    "DB-12": ("Concurrent transactions conflicted.", "Verify isolation level and transaction boundaries."),
    "RT-01": ("An operation timed out. Completion is uncertain.", "Check the operation deadline and dependency latency."),
    "RT-02": ("A connection was refused.", "Check the configured endpoint, service availability and listener."),
    "RT-03": ("The connection was reset or a pipe broke.", "Check peer disconnects and request lifecycle. Verify completion before repeating a write."),
    "RT-04": ("Resource access was denied.", "Check runtime identity and resource permissions."),
    "RT-05": ("No storage space was available.", "Check free storage, inode availability and volume limits."),
    "RT-06": ("A file descriptor limit was reached.", "Check descriptor usage, limits and resource cleanup."),
    "RT-07": ("Memory allocation failed.", "Check process memory, workload size and container limits."),
    "RT-08": ("The recursion limit was reached.", "Check recursion termination and call depth."),
    "RT-09": ("Runtime failure with unknown cause.", "Check application state and the failing operation."),
    "GENERIC": ("The specific cause is unknown.", "Inspect the failing operation and its inputs."),
    "GROUP": ("Multiple exceptions were grouped.", "Review individual failures in the native diagnostic."),
    "FALLBACK": ("Further analysis was unavailable.", "Review the original diagnostic."),
}

CORE = (
    (NameError, "ERR-01"), (TypeError, "ERR-02"), (ValueError, "ERR-03"),
    (IndexError, "ERR-04"), (KeyError, "ERR-05"), (AttributeError, "ERR-06"),
    (ZeroDivisionError, "ERR-07"), (FileNotFoundError, "ERR-08"),
    (ModuleNotFoundError, "ERR-09"), (SyntaxError, "ERR-10"),
)

try:
    GROUP_TYPE = BaseExceptionGroup
except NameError:  # Python 3.10
    GROUP_TYPE = None


def derives(cls, base):
    # Avoid __class__ spoofing and custom metaclass lookups or comparisons.
    return any(item is base for item in type.__dict__["__mro__"].__get__(cls))


DATABASE = {
    "integrity": "DB-01", "connection": "DB-02", "authentication": "DB-03",
    "permission": "DB-04", "timeout": "DB-05", "contention": "DB-06",
    "statement": "DB-07", "deadlock": "DB-08", "pool_timeout": "DB-09",
    "unknown_database": "DB-10", "read_only": "DB-11", "serialization": "DB-12",
}
RUNTIME = (
    (TimeoutError, "RT-01"), (ConnectionRefusedError, "RT-02"),
    (ConnectionResetError, "RT-03"), (BrokenPipeError, "RT-03"),
    (PermissionError, "RT-04"), (MemoryError, "RT-07"),
    (RecursionError, "RT-08"), (RuntimeError, "RT-09"),
)
CLASS_RULES = RUNTIME + CORE
OS_CODES = {errno.ENOSPC: "RT-05", errno.EMFILE: "RT-06", errno.ENFILE: "RT-06"}
# SQLite primary result codes are stable, including on Python 3.10 where the
# module does not export symbolic constants for them.
SQLITE_CODES = {5: "DB-06", 6: "DB-06", 19: "DB-01", 8: "DB-11"}


def _sqlite_rule(error):
    # sqlite_errorcode lives in the native exception dictionary. Bypass
    # subclass properties and avoid hashing or comparing untrusted keys.
    fields = BaseException.__dict__["__dict__"].__get__(error)
    if type(fields) is dict:
        for key, code in fields.items():
            if type(key) is str and key == "sqlite_errorcode" and type(code) is int:
                rule = SQLITE_CODES.get(code & 0xff) if 0 <= code <= 0x7fffffff else None
                if rule:
                    return rule, "native_code"
    if derives(type(error), sqlite3.IntegrityError):
        return "DB-01", "exception_class"
    if derives(type(error), sqlite3.ProgrammingError):
        return "DB-07", "exception_class"
    return "DB-10", "exception_class"


def classify(error, db_category=None):
    cls = type(error)
    if GROUP_TYPE and derives(cls, GROUP_TYPE):
        return "GROUP", "exception_class"
    if db_category is not None:
        return DATABASE[db_category], "caller_category"
    if sqlite3 and derives(cls, sqlite3.Error):
        return _sqlite_rule(error)
    if derives(cls, OSError):
        code = OSError.errno.__get__(error)
        if type(code) is int and 0 <= code <= 0x7fffffff and code in OS_CODES:
            return OS_CODES[code], "native_code"
    for base, rule in CLASS_RULES:
        if derives(cls, base):
            return rule, "exception_class"
    return "GENERIC", "unknown"
