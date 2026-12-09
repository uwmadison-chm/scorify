# Part of the scorify package
# Copyright (c) 2024 Board of Regents of the University of Wisconsin System

import re
from typing import Self

from scorify.errors import MappingError

"""
A set (right now, just two) of functions that can transform cells in input
files.

The two functions are:

Identity: (doesn't change anything)
LinearMapping: Change a variable from one domain to
another (eg, from 1:5 to 5:1)
"""


# What a transform can produce from a cell
Scored = str | float


class Mapping:
    def __init__(self) -> None:
        super().__init__()

    def transform(self, value: Scored) -> Scored:
        raise NotImplementedError()

    @classmethod
    def from_string(cls, fx_string: str) -> "Mapping":
        fx_lower = fx_string.strip().lower()
        if fx_lower in ("", "i", "identity"):
            return Identity()
        if fx_lower.startswith("map("):
            return LinearMapping.from_string(fx_string)
        if fx_lower.startswith("discrete_map("):
            return DiscreteMapping.from_string(fx_string)
        if fx_lower.startswith("passthrough_map("):
            return PassthroughMapping.from_string(fx_string)
        raise MappingError(f"I don't understand {fx_string!r}")


class Identity(Mapping):
    def __init__(self) -> None:
        super().__init__()

    def transform(self, value: Scored) -> Scored:
        return value


linear_mapping_re = re.compile(
    r""" # example: map(1:3,2:4)
map\(\s*
    (-?\d+\.?\d*)\s*:\s*(-?\d+\.?\d*) # 1:5 or -1:5 or 2.5 : -6.3
    \s*,\s*
    (-?\d+\.?\d*)\s*:\s*(-?\d+\.?\d*)
\s*\)
""",
    re.VERBOSE | re.IGNORECASE,
)


class LinearMapping(Mapping):
    def __init__(
        self, input_domain: tuple[float, float], output_domain: tuple[float, float]
    ) -> None:
        super().__init__()
        self.input_domain = input_domain
        self.output_domain = output_domain
        try:
            irange = input_domain[1] - input_domain[0]
        except TypeError as err:
            raise MappingError(
                f"{input_domain[1]} and {input_domain[0]} must both be numbers"
            ) from err
        if irange == 0:
            raise MappingError("Input domain numbers can't be the same")
        try:
            output_domain[1] - output_domain[0]
        except TypeError as err:
            raise MappingError(
                f"{input_domain[1]} and {input_domain[0]} must both be numbers"
            ) from err

    def transform(self, value: Scored) -> float:
        val_float = float(value)
        in_range = self.input_domain[1] - self.input_domain[0]
        out_range = self.output_domain[1] - self.output_domain[0]
        in_first = self.input_domain[0]
        out_first = self.output_domain[0]
        return (val_float - in_first) * (out_range / in_range) + out_first

    @classmethod
    def from_string(cls, fx_string: str) -> "LinearMapping":
        result = linear_mapping_re.match(fx_string)
        if result is None:
            raise MappingError(f"I don't understand {fx_string!r}")
        params = result.groups()
        pn = [float(param) for param in params]
        return LinearMapping((pn[0], pn[1]), (pn[2], pn[3]))

    def __repr__(self) -> str:
        return f"LinearMapping({self.input_domain}, {self.output_domain})"


# Example: string_map("1":"f", "2":"m")
# We'll use this as an iterator to get all the "1":"f" maps
discrete_mapping_re = re.compile(
    r"""
    "((?:[^"\\]|\\.)*)"
    \s*:\s*
    "((?:[^"\\]|\\.)*)"
""",
    re.VERBOSE,
)


class DiscreteMapping(Mapping):
    def __init__(self, map_dict: dict[str, str]) -> None:
        super().__init__()
        self.map_dict = map_dict

    def transform(self, value: Scored) -> Scored:
        # In the case where there's no match, it's probably best to return an
        # empty string. They'll always see the original value in the output
        # anyhow.
        return self.map_dict.get(value, "")

    @classmethod
    def from_string(cls, fx_string: str) -> Self:
        def ues(s: str) -> str:
            # Unescapes strings -- will turn '\"' into '"' and '\\' into '\'
            return re.sub(r"\\(.)", r"\1", s)

        result = {
            ues(match.group(1)): ues(match.group(2))
            for match in re.finditer(discrete_mapping_re, fx_string)
        }
        return cls(result)


class PassthroughMapping(DiscreteMapping):
    def __init__(self, map_dict: dict[str, str]) -> None:
        super().__init__(map_dict)

    def transform(self, value: Scored) -> Scored:
        return self.map_dict.get(value, value)
