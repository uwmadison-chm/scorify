from importlib.metadata import version

from scorify.api import score

__version__ = version("scorify")

__all__ = ["__version__", "score"]
