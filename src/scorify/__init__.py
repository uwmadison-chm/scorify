from scorify.api import score

__all__ = ["__version__", "score"]


def __getattr__(name: str) -> str:
    # importlib.metadata is slow to import, so look up the version only when
    # someone asks for it.
    if name == "__version__":
        from importlib.metadata import version

        value = version("scorify")
        globals()["__version__"] = value
        return value
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
