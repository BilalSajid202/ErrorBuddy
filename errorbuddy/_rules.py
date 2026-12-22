"""Static family-level explanations shared by the public interfaces."""

RULES = {
    "ERR-01": ("A name is unavailable in this scope.", "Check spelling and where the name is defined."),
    "ERR-02": ("An operation received an incompatible type.", "Check operand and argument types."),
    "ERR-07": ("The divisor was zero.", "Handle zero explicitly before dividing."),
    "GENERIC": ("The specific cause is unknown.", "Inspect the failing operation and its inputs."),
    "GROUP": ("Multiple exceptions were grouped.", "Review individual failures in the native diagnostic."),
    "FALLBACK": ("Further analysis was unavailable.", "Review the original diagnostic."),
}

CORE = ((NameError, "ERR-01"), (TypeError, "ERR-02"), (ZeroDivisionError, "ERR-07"))


def derives(cls, base):
    # Avoid __class__ spoofing and custom metaclass lookups or comparisons.
    return any(item is base for item in type.__dict__["__mro__"].__get__(cls))


def classify(error):
    for base, rule in CORE:
        if derives(type(error), base):
            return rule
    return "GENERIC"
