# Part of the scorify package
# Copyright (c) 2024 Board of Regents of the University of Wisconsin System

"""Score questionnaire responses."""

import logging
import sys

from scorify import api
from scorify.cli import add_dialect_argument, make_parser, run, setup_logging
from scorify.files import open_output

logger = logging.getLogger(__name__)


def main(argv: list[str]) -> None:
    parser = make_parser("score_data", __doc__ or "")
    parser.add_argument("scoresheet")
    parser.add_argument("datafile")
    parser.add_argument(
        "--exclusions",
        metavar="FILE",
        help="a scoresheet with additional exclude commands",
    )
    parser.add_argument(
        "--sheet",
        type=int,
        default=0,
        metavar="NUM",
        help="for an Excel datafile, which sheet to use, counting from 0 (default: 0)",
    )
    parser.add_argument(
        "--nans-as",
        default="NaN",
        metavar="STRING",
        help="print NaNs as this (default: NaN)",
    )
    add_dialect_argument(parser)
    parser.add_argument(
        "--ignore-missing",
        action="store_true",
        help="leave scored columns that aren't in the data blank, "
        "instead of stopping with an error",
    )
    parser.add_argument(
        "--output",
        metavar="FILE",
        help="a file to write to (default: standard output)",
    )
    args = parser.parse_args(argv)
    setup_logging(args)
    logger.debug(args)

    scored = api.score(
        args.scoresheet,
        args.datafile,
        exclusions_path=args.exclusions,
        dialect=args.dialect,
        excel_sheet=args.sheet,
        ignore_missing=args.ignore_missing,
    )
    if args.output is None:
        api.write_scored(scored, sys.stdout, args.nans_as, args.dialect)
    else:
        logger.info(f"Writing to {args.output}")
        with open_output(args.output) as out:
            api.write_scored(scored, out, args.nans_as, args.dialect)


def entry_point() -> None:
    run(main)


if __name__ == "__main__":
    entry_point()
