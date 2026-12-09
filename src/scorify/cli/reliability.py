# Part of the scorify package
# Copyright (c) 2024 Board of Regents of the University of Wisconsin System

"""Compute reliability metrics for the measures in a scoresheet."""

import logging

from scorify.cli import add_dialect_argument, make_parser, run, setup_logging
from scorify.reliability import compute_reliability

logger = logging.getLogger(__name__)


def main(argv: list[str]) -> None:
    parser = make_parser("reliability", __doc__ or "")
    parser.add_argument("scoresheet")
    parser.add_argument("datafile")
    parser.add_argument(
        "--exclusions",
        metavar="FILE",
        help="a scoresheet with additional exclude commands",
    )
    parser.add_argument(
        "--page-number",
        type=int,
        default=0,
        metavar="NUM",
        help="for an Excel datafile, which sheet to use, counting from 0 (default: 0)",
    )
    add_dialect_argument(parser)
    parser.add_argument(
        "--imputation",
        action="store_true",
        help="use mean substitution for missing values; "
        "the default is list-wise deletion",
    )
    # Accepted but not used yet; see #43
    parser.add_argument(
        "--output",
        metavar="FILE",
        help="not supported yet; results always go to standard output",
    )
    args = parser.parse_args(argv)
    setup_logging(args)
    logger.debug(args)

    compute_reliability(
        args.scoresheet,
        args.datafile,
        exclusions_path=args.exclusions,
        dialect=args.dialect,
        excel_sheet=args.page_number,
        imputation=args.imputation,
    )


def entry_point() -> None:
    run(main)


if __name__ == "__main__":
    entry_point()
