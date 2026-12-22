"""Local, opt-in Python diagnostics."""

from ._api import disable, enable, explain

__version__ = "0.2.0"
__all__ = ["enable", "disable", "explain", "__version__"]
