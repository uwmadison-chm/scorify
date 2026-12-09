# -*- coding: utf-8 -*-
# Part of the scorify package
# Copyright (c) 2024 Board of Regents of the University of Wisconsin System

"""
Aggregators are functions that condense sets of numbers into single ones.
They're used by measure directives.
"""

from __future__ import absolute_import, division

import logging
import math
import re
from collections.abc import Callable, Sequence

from scorify.mappings import Scored

# An aggregator condenses a measure's scored values into one value
AggregatorFx = Callable[[Sequence[Scored]], Scored]

NaN = float("nan")

expr_re = re.compile(
    r"""
    (\w+)  # Function name
    \(
    ([^)]+) # Yup, you can put anything in the parens
    \)
""",
    re.VERBOSE | re.IGNORECASE,
)


def parse_expr(expr: str) -> tuple[str, AggregatorFx, list[str]]:
    fx_map: dict[str, AggregatorFx] = {
        "sum": ag_sum,
        "sum_imputed": ag_sum_imputed,
        "mean": ag_mean,
        "mean_imputed": ag_mean_imputed,
        "imputed_fraction": ag_imputed_fraction,
        "join": ag_join,
        "ratio": ag_ratio,
        "max": ag_max,
        "min": ag_min,
    }
    match = expr_re.match(expr)
    if match is None:
        raise AggregatorError("I don't understand {0!r}".format(expr))
    fx_name, measure_str = match.groups()
    fx_name = fx_name.lower()
    measure_names = [m.strip() for m in measure_str.split(",")]
    try:
        fx = fx_map[fx_name]
    except KeyError:
        raise AggregatorError("I don't know {0}".format(fx_name))
    return (fx_name, fx, measure_names)


def isfinite(val: Scored | None) -> bool:
    if val is None:
        return False
    try:
        f_val = float(val)
    except (TypeError, ValueError):
        return False
    return not (math.isnan(f_val) or math.isinf(f_val))


def to_f(val: Scored | None) -> float | None:
    if val is None:
        return None
    try:
        return float(val)
    except (TypeError, ValueError):
        return None


def float_or_imputed(value: Scored | None, imputed_value: float) -> float:
    f_val = to_f(value)
    if f_val is not None and isfinite(f_val):
        return f_val
    return imputed_value


def numeric_only(values: Sequence[Scored | None]) -> list[float]:
    floated_vals = [to_f(val) for val in values]
    return [val for val in floated_vals if val is not None and isfinite(val)]


def impute_mean(values: Sequence[Scored | None]) -> list[float]:
    numeric_values = numeric_only(values)
    mean_val = ag_mean(numeric_values)
    return [float_or_imputed(val, mean_val) for val in values]


# sum is a reserved word in python because goddammt
def ag_sum(values: Sequence[Scored]) -> float:
    return math.fsum([float(v) for v in values])


def ag_mean(values: Sequence[Scored]) -> float:
    return ag_sum(values) / (len(values))


def ag_mean_imputed(values: Sequence[Scored | None]) -> float:
    try:
        with_imputed = impute_mean(values)
        mean_val = ag_mean(with_imputed)
        logging.debug("mean({}): {}".format(with_imputed, mean_val))
        return mean_val
    except ZeroDivisionError:
        return NaN


def ag_sum_imputed(values: Sequence[Scored | None]) -> float:
    try:
        with_imputed = impute_mean(values)
        sum_val = ag_sum(with_imputed)
        logging.debug("sum({}): {}".format(with_imputed, sum_val))
        return sum_val
    except ZeroDivisionError:
        return NaN


def ag_imputed_fraction(values: Sequence[Scored | None]) -> float:
    """The fraction of non-float-able items in values"""
    imputed_count = len(values) - len(numeric_only(values))
    return imputed_count / len(values)


def ag_join(values: Sequence[Scored]) -> str:
    # Filters out empty values.
    non_empty = [str(v) for v in values if len(str(v).strip()) > 0]
    return "|".join(non_empty)


def ag_ratio(values: Sequence[Scored]) -> float:
    if len(values) != 2:
        raise AggregatorError("ratio() needs two values")
    try:
        # Fails on untransformed (str) values; see #47
        return float(values[0] / float(values[1]))  # ty: ignore[unsupported-operator]
    except ZeroDivisionError:
        return NaN


def ag_max(values: Sequence[Scored]) -> float:
    return max([float(v) for v in values])


def ag_min(values: Sequence[Scored]) -> float:
    return min([float(v) for v in values])


class AggregatorError(ValueError):
    pass
