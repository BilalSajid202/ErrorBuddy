"""Static family-level explanations shared by the public interfaces."""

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


def classify(error):
    if GROUP_TYPE and derives(type(error), GROUP_TYPE):
        return "GROUP"
    for base, rule in CORE:
        if derives(type(error), base):
            return rule
    return "GENERIC"
