# -*- coding: utf-8 -*-
# Part of the scorify package
# Copyright (c) 2024 Board of Regents of the University of Wisconsin System

"""
A set of exceptions for scorify.
"""

from collections.abc import Iterable


class HaystackError(KeyError):
    def __init__(self, haystack_name: str, needle: str, haystack: Iterable[str]) -> None:
        msg = "Can't find {0} in {1}.\nPossible values: {2}".format(
            needle, haystack_name, ", ".join(haystack)
        )
        super(LookupError, self).__init__(msg)
