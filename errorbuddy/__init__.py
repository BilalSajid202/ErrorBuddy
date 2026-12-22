"""Local, opt-in Python diagnostics."""

from ._api import disable, enable, explain

from ._production import diagnose

__version__ = "0.4.0"
__all__ = ["enable", "disable", "explain", "diagnose", "__version__"]
