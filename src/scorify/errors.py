# Part of the scorify package
# Copyright (c) 2024 Board of Regents of the University of Wisconsin System

"""
Exceptions for scorify.

Everything scorify raises on purpose is a ScorifyError, and its message is
meant to be shown to the user as-is. Library code raises these; only the
command-line tools turn them into exit codes.
"""

from collections.abc import Iterable


class ScorifyError(Exception):
    """Base class for errors caused by bad input, not by bugs in scorify."""


class FileError(ScorifyError):
    """A file couldn't be opened, read, or written."""


class ScoresheetError(ScorifyError):
    """A scoresheet had one or more errors."""

    def __init__(self, source: str, errors: Iterable[str]) -> None:
        self.source = source
        self.errors = list(errors)
        lines = [f"Errors in {source}:", *self.errors]
        super().__init__("\n".join(lines))


class HaystackError(ScorifyError, LookupError):
    """Something wasn't found among a list of known values."""

    def __init__(
        self, haystack_name: str, needle: str, haystack: Iterable[str]
    ) -> None:
        msg = "Can't find {} in {}.\nPossible values: {}".format(
            needle, haystack_name, ", ".join(haystack)
        )
        super().__init__(msg)


# Errors in individual scoresheet lines


class DirectiveError(ScorifyError, ValueError):
    pass


class SectionError(ScorifyError, ValueError):
    pass


class MappingError(ScorifyError, ValueError):
    pass


class AggregatorError(ScorifyError, ValueError):
    pass


# Errors while applying a scoresheet to data


class ExclusionError(HaystackError):
    pass


class TransformError(HaystackError):
    pass


class ScoringError(HaystackError):
    pass


class AggregationError(HaystackError):
    pass
