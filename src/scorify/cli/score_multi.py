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
"""

import logging
from csv import DictReader
from pathlib import Path
from typing import TextIO

from scorify import api
from scorify.cli import make_parser, run, setup_logging
from scorify.errors import FileError, ScorifyError
from scorify.files import open_output

logger = logging.getLogger(__name__)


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
    ignore_missing: bool = False,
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
                scoresheet_filename,
                data_filename,
                excel_sheet=sheet_num,
                ignore_missing=ignore_missing,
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
    parser = make_parser("score_multi", __doc__ or "")
    parser.add_argument("multi_csv", help="CSV file with one row per scoring command")
    parser.add_argument("scoresheet", help="scoresheet path template")
    parser.add_argument("data", help="data file path template")
    parser.add_argument("output", help="output file path template")
    parser.add_argument(
        "--dry-run", action="store_true", help="don't actually write any output"
    )
    parser.add_argument(
        "--sheet",
        default="0",
        metavar="NUM",
        help="for Excel data files, which sheet to use, counting from 0; "
        "may be a template (default: 0)",
    )
    parser.add_argument(
        "--no-format-headers",
        dest="format_headers",
        action="store_false",
        help="don't do string replacement in output headers",
    )
    parser.add_argument(
        "--nans-as",
        default="NaN",
        metavar="STRING",
        help="print NaNs as this (default: NaN)",
    )
    parser.add_argument(
        "--ignore-missing",
        action="store_true",
        help="leave scored columns that aren't in the data blank, "
        "instead of stopping with an error",
    )
    args = parser.parse_args(argv)
    setup_logging(args)
    logger.debug(args)

    multi_path = Path(args.multi_csv).expanduser()
    try:
        multi_csv = multi_path.open(encoding="utf-8-sig", newline="")
    except OSError as err:
        raise FileError(f"Can't open {multi_path}: {err.strerror}") from err
    with multi_csv:
        failures = score_multi(
            multi_csv,
            args.scoresheet,
            args.data,
            args.output,
            args.sheet,
            args.dry_run,
            args.format_headers,
            args.nans_as,
            args.ignore_missing,
        )
    if failures:
        raise ScorifyError(f"{failures} file(s) could not be scored")


def entry_point() -> None:
    run(main)


if __name__ == "__main__":
    entry_point()
