#!/usr/bin/env python
# Part of the scorify package
# Copyright (c) 2024 Board of Regents of the University of Wisconsin System

"""Score questionnaire responses.

Usage:
  score_data [options] <scoresheet> <datafile>
  score_data -h | --help

Options:
  -h --help            Show this screen
  --version            Show version
  --exclusions=<file>  A scoresheet with additional exclude commands
  --sheet=<num>        If using an Excel datafile as input, what sheet
                       should we use? Indexed from 0. [default: 0]
  --nans-as=<string>   Print NaNs as this [default: NaN]
  --dialect=<dialect>  The dialect for CSV files; options are 'excel' or
                       'excel-tab' [default: excel]
  --output=<file>      An output file to write to (if blank, writes to STDOUT)
  -q --quiet           Only print errors
  -v, --verbose        Print extra debugging output
"""

import logging
import sys
from typing import Any

from docopt import docopt
from schema import And, Or, Schema, SchemaError, Use

import scorify
from scorify import api
from scorify.errors import ScorifyError
from scorify.files import open_output

logging.basicConfig(format="%(message)s")
logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)


def validate_arguments(arguments: dict[str, Any]) -> dict[str, Any]:
    # schema's type hints reject valid Or/And arguments; #60 replaces schema
    s = Schema(
        {
            "--sheet": Use(int, error="--sheet must be a number"),
            "--output": Or(str, None),  # ty: ignore[invalid-argument-type]
            "--exclusions": Or(str, None),  # ty: ignore[invalid-argument-type]
            "--dialect": And(
                Use(str.lower),  # ty: ignore[invalid-argument-type]
                lambda s: s in ["excel", "excel-tab"],
                error="Dialect must be excel or excel-tab",
            ),
            "--nans-as": str,
            str: object,  # Ignore extras
        }
    )
    try:
        validated = s.validate(arguments)
    except SchemaError as e:
        logger.error("Error: " + str(e))
        sys.exit(1)
    return validated


def main(argv: list[str]) -> None:
    args = docopt(__doc__, argv, version=f"Scorify {scorify.__version__}")
    val = validate_arguments(args)
    if val["--verbose"]:
        logger.setLevel(logging.DEBUG)
    elif val["--quiet"]:
        logger.setLevel(logging.WARNING)
    logger.debug(val)

    output = val["--output"]
    try:
        scored = api.score(
            val["<scoresheet>"],
            val["<datafile>"],
            exclusions_path=val["--exclusions"],
            dialect=val["--dialect"],
            excel_sheet=val["--sheet"],
        )
        if output is None:
            api.write_scored(scored, sys.stdout, val["--nans-as"], val["--dialect"])
        else:
            logger.info(f"Writing to {output}")
            with open_output(output) as out:
                api.write_scored(scored, out, val["--nans-as"], val["--dialect"])
    except ScorifyError as err:
        logger.error(err)
        sys.exit(1)


def entry_point() -> None:
    main(sys.argv[1:])


if __name__ == "__main__":
    entry_point()
