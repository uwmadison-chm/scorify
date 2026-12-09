#!/usr/bin/env python
# Part of the scorify package
# Copyright (c) 2024 Board of Regents of the University of Wisconsin System

"""Score multiple data files at once.

score_multi takes a spreadsheet that lists data files and scoresheets and
scores all of them at once. The input is a CSV file with one row per scoring
command, and literally whatever columns you want -- as long as the column
headers don't contain spaces.

When each row is processed, the options for scoresheet, data, output, and sheet
will all be formatted with python's str.format_map() method, with the row
as a dict passed in. This is so you can use the columns in the file to define
what data to score, where to find the scoresheet, and where to write the output.

In addition, unless --no-format-headers is passed, the header of the output data
will also be similarly formatted, so you can, for example, use the same
scoresheet to score data for multiple events.

Unlike score_data, score_multi does not support writing to STDOUT.

Usage:
    score_multi [options] <multi_csv> <scoresheet> <data> <output>
    score_multi -h | --help

Options:
    -h --help             Show this screen
    --version             Show version
    --dry-run             Don't actually write any output
    --sheet=<num>         If using an Excel datafile as input, what sheet
                          should we use? Indexed from 0. [default: 0]
    --no-format-headers   Don't do string replacement in output headers
    --nans-as=<string>    Print NaNs as this [default: NaN]
    -q --quiet            Only print errors
    -v, --verbose         Print extra debugging output
"""

import logging
import sys
from csv import DictReader
from pathlib import Path
from typing import Any, TextIO

from docopt import docopt
from schema import Schema, SchemaError, Use

import scorify
from scorify import api
from scorify.errors import ScorifyError
from scorify.files import open_output

logging.basicConfig(format="%(message)s")
logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)


def open_for_read(fname: str) -> TextIO:
    return Path(fname).expanduser().open("r", encoding="utf-8-sig")


def validate_arguments(args: dict[str, Any]) -> dict[str, Any]:
    s = Schema(
        {
            "<multi_csv>": Use(open_for_read),
            "<scoresheet>": str,
            "<data>": str,
            "<output>": str,
            "--sheet": str,
            "--nans-as": str,
            "--dry-run": bool,
            "--no-format-headers": bool,
            "--quiet": bool,
            "--verbose": bool,
            str: object,  # Ignore extras
        }
    )
    try:
        validated = s.validate(args)
    except SchemaError as e:
        logger.error(f"Error: {e}")
        sys.exit(1)
    validated["--format-headers"] = not validated["--no-format-headers"]
    return validated


def format_str_or_none(value: str | None, row: dict[str, str]) -> str | None:
    """
    Format a string with a row from our CSV file, or return None if the value's
    not defined.
    """
    return value.format_map(row) if value else None


def format_int_or_none(value: str | None, row: dict[str, str]) -> int | None:
    """
    Format an int (and return it as int type) or return None if the value's not
    defined.
    """
    return int(value.format_map(row)) if value else None


def score_multi(
    multi_csv: TextIO,
    scoresheet: str,
    data: str,
    output: str,
    sheet: str,
    dry_run: bool,
    format_headers: bool,
    nans_as: str,
) -> int:
    """Score each row of multi_csv. Returns the number of rows that failed."""
    failures = 0
    for row in DictReader(multi_csv):
        logger.debug(f"Processing row: {row}")
        scoresheet_filename = Path(scoresheet.format_map(row)).expanduser()
        data_filename = Path(data.format_map(row)).expanduser()
        output_filename = Path(output.format_map(row)).expanduser()
        sheet_num = format_int_or_none(sheet, row) or 0

        logger.info(f"Scoring {data_filename} with {scoresheet_filename}")
        try:
            scored = api.score(
                scoresheet_filename, data_filename, excel_sheet=sheet_num
            )
            if dry_run:
                logger.info(f"--dry-run: would have written to {output_filename}")
                continue
            header_map = row if format_headers else None
            with open_output(output_filename) as out:
                api.write_scored(scored, out, nans_as, header_map=header_map)
        except ScorifyError as e:
            logger.error(f"Error scoring {data_filename}:\n{e}")
            failures += 1
        except Exception:
            # A bug in scorify; show the traceback but keep going
            logger.exception(f"Unexpected error scoring {data_filename}")
            failures += 1
    return failures


def main(argv: list[str]) -> None:
    args = docopt(__doc__, argv, version=f"Scorify {scorify.__version__}")
    val = validate_arguments(args)
    if val["--quiet"]:
        logger.setLevel(logging.WARNING)
    if val["--verbose"]:
        logger.setLevel(logging.DEBUG)
    logger.debug(f"validated arguments: {val}")
    failures = score_multi(
        val["<multi_csv>"],
        val["<scoresheet>"],
        val["<data>"],
        val["<output>"],
        val["--sheet"],
        val["--dry-run"],
        val["--format-headers"],
        val["--nans-as"],
    )
    if failures:
        logger.error(f"{failures} file(s) could not be scored")
        sys.exit(1)


def entry_point() -> None:
    main(sys.argv[1:])


if __name__ == "__main__":
    entry_point()
