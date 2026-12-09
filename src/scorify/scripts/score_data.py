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

import csv
import logging
import os
import sys
from collections.abc import Mapping
from typing import Any, TextIO

import openpyxl
from docopt import docopt
from schema import And, Or, Schema, SchemaError, Use

import scorify
from scorify import datafile, scorer, scoresheet
from scorify.excel_reader import ExcelReader
from scorify.scorer import ScoredData
from scorify.utils import RowReader, pp

logging.basicConfig(format="%(message)s")
logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)


def open_for_read(fname: str) -> TextIO:
    return open(os.path.expanduser(fname), encoding="utf-8-sig")


def validate_arguments(arguments: dict[str, Any]) -> dict[str, Any]:
    # schema's type hints reject valid Or/And arguments; #60 replaces schema
    s = Schema(
        {
            "<scoresheet>": Use(open_for_read, error="Can't open scoresheet"),
            "<datafile>": Use(open_for_read, error="Can't open datafile"),
            "--sheet": Use(int),
            "--output": Or(str, None),  # ty: ignore[invalid-argument-type]
            "--exclusions": Or(
                None,  # ty: ignore[invalid-argument-type]
                Use(open_for_read, error="Can't open exclusions"),  # ty: ignore[invalid-argument-type]
            ),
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


def read_data(thing: TextIO, dialect: str, sheet_number: int = 0) -> RowReader:
    if thing.name.endswith("xls") or thing.name.endswith("xlsx"):
        wb = openpyxl.load_workbook(thing.name)
        s = wb[wb.sheetnames[sheet_number]]
        return ExcelReader(s)

    else:
        return csv.reader(thing, dialect=dialect)


def score_data(
    scoresheet_file: TextIO,
    data_file: TextIO,
    exclusions: TextIO | None,
    dialect: str,
    sheet: int,
) -> ScoredData:
    # This method is way too long, I know.
    scoresheet_data = read_data(scoresheet_file, dialect=dialect)

    # First, read the scoresheet
    ss = scoresheet.Reader(scoresheet_data).read_into_scoresheet()
    if ss.has_errors():
        logger.error(f"Errors in {scoresheet_file}:")
        for err in ss.errors:
            logger.error(err)
        sys.exit(1)

    # Load the data
    datafile_data = read_data(data_file, dialect=dialect, sheet_number=sheet)
    df = datafile.Datafile(datafile_data, ss.layout_section, ss.rename_section)
    df.read()

    # Load and apply exclusions file
    if exclusions is not None:
        exclusions_data = read_data(exclusions, dialect=dialect)
        exc_ss = scoresheet.Reader(exclusions_data).read_into_scoresheet()
        exc = exc_ss.exclude_section
        df.apply_exclusions(exc)

    # Apply exclusions from scoresheet
    df.apply_exclusions(ss.exclude_section)
    # Actual scoring!
    scored = scorer.Scorer.score(df, ss.transform_section, ss.score_section)
    scorer.Scorer.add_measures(scored, ss.aggregator_section)
    return scored


def print_data(
    scored_data: ScoredData,
    output: str | os.PathLike[str] | None,
    nans_as: str,
    dialect: str,
    header_map: Mapping[str, str] | None = None,
) -> None:
    if output is None:
        out = csv.writer(sys.stdout, dialect=dialect)
    else:
        # Never closed, and missing newline=""; see #52
        outfile = open(output, "w")  # noqa: SIM115
        out = csv.writer(outfile, dialect=dialect)

    if header_map is None:
        headers_mapped = scored_data.header
        logger.debug("No header map provided, using original headers")
    else:
        headers_mapped = [h.format_map(header_map) for h in scored_data.header]
        logger.debug(f"Mapped headers to {headers_mapped}")

    logger.info(f"Writing to {output}")
    out.writerow(headers_mapped)
    for row in scored_data.keep:
        rk = [row.get(h, "") for h in scored_data.header]
        out.writerow(rk)
    for row in scored_data:
        rl = [pp(row[h], none_val=nans_as) for h in scored_data.header]
        out.writerow(rl)


def main(argv: list[str]) -> None:
    args = docopt(__doc__, argv, version=f"Scorify {scorify.__version__}")
    val = validate_arguments(args)
    if val["--verbose"]:
        logger.setLevel(logging.DEBUG)
    elif val["--quiet"]:
        logger.setLevel(logging.WARNING)
    logger.debug(val)

    try:
        scored = score_data(
            val["<scoresheet>"],
            val["<datafile>"],
            val["--exclusions"],
            val["--dialect"],
            val["--sheet"],
        )
    except datafile.ExclusionError as err:
        logger.critical("Error in exclusions")
        logger.critical(err)
        sys.exit(1)
    except (scorer.ScoringError, scorer.TransformError) as err:
        logger.critical("Error in score of {}:".format(val["<scoresheet>"]))
        logger.critical(err)
        sys.exit(1)
    except scorer.AggregationError as err:
        logger.critical("Error in measures of {}:".format(val["<scoresheet>"]))
        logger.critical(err)
        sys.exit(1)

    print_data(scored, val["--output"], val["--nans-as"], val["--dialect"])


def entry_point() -> None:
    main(sys.argv[1:])


if __name__ == "__main__":
    entry_point()
