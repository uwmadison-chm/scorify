# -*- coding: utf-8 -*-
# Part of the scorify package
# Copyright (c) 2024 Board of Regents of the University of Wisconsin System
from __future__ import absolute_import

import math
import re
from collections.abc import Iterator
from typing import Any, Protocol

float_stripper = re.compile(r"\.0*$")


class RowReader(Protocol):
    """
    Anything that reads tabular data like csv.reader: iterating yields one
    list of cell strings per line, and line_num is the current line number.
    """

    @property
    def line_num(self) -> int: ...

    def __iter__(self) -> Iterator[list[str]]: ...


def pp(val: Any, float_places: int = 2, none_val: str = "NaN") -> str:
    mapping = {float: float_pp}
    mapper = mapping.get(type(val))
    if mapper:
        return mapper(val, float_places, none_val)
    else:
        if val is None:
            return none_val
    return str(val)


def float_pp(num: float, float_places: int = 2, none_val: str = "NaN") -> str:
    if math.isnan(num) or math.isinf(num):
        return none_val
    rounded = str(round(num, float_places))
    return float_stripper.sub("", rounded)
