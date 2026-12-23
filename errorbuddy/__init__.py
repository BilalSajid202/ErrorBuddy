"""Local, opt-in Python diagnostics."""

from ._api import disable, enable, explain
from ._production import diagnose

__version__ = "1.0.1"
__all__ = ["enable", "disable", "explain", "diagnose", "__version__"]
