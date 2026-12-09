# Part of the scorify package
# Copyright (c) 2024 Board of Regents of the University of Wisconsin System

"""
Command-line tools. Each module has a main(argv) that parses arguments, calls
the library, and turns a ScorifyError into a message and exit code 1.
"""

import argparse
import logging
import sys
from collections.abc import Callable

import scorify
from scorify.errors import ScorifyError

DIALECTS = ["excel", "excel-tab"]


def make_parser(prog: str, description: str) -> argparse.ArgumentParser:
    """An ArgumentParser with the options every scorify tool shares."""
    parser = argparse.ArgumentParser(
        prog=prog,
        description=description,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--version", action="version", version=f"Scorify {scorify.__version__}"
    )
    verbosity = parser.add_mutually_exclusive_group()
    verbosity.add_argument(
        "-q", "--quiet", action="store_true", help="only print warnings and errors"
    )
    verbosity.add_argument(
        "-v", "--verbose", action="store_true", help="print extra debugging output"
    )
    return parser


def add_dialect_argument(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--dialect",
        type=str.lower,
        choices=DIALECTS,
        default="excel",
        help="the dialect for CSV files (default: excel)",
    )


def setup_logging(args: argparse.Namespace) -> None:
    """Send scorify's log messages to stderr, at the level -q/-v ask for."""
    logger = logging.getLogger("scorify")
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter("%(message)s"))
        logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    if args.quiet:
        logger.setLevel(logging.WARNING)
    elif args.verbose:
        logger.setLevel(logging.DEBUG)


def run(main: Callable[[list[str]], None]) -> None:
    """Run a tool's main() on sys.argv, reporting ScorifyErrors without a traceback."""
    try:
        main(sys.argv[1:])
    except ScorifyError as err:
        logging.getLogger("scorify").error(err)
        sys.exit(1)
