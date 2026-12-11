# Part of the scorify package
# Copyright (c) 2024 Board of Regents of the University of Wisconsin System

"""
Command-line tools. Each module has a main(argv) that parses arguments, calls
the library, and turns a ScorifyError into a message and exit code 1.
"""

import argparse
import io
import logging
import os
import sys
from collections.abc import Callable

import scorify
from scorify.errors import ScorifyError

DIALECTS = ["excel", "excel-tab"]


class _VersionAction(argparse.Action):
    """Like action="version", but only looks up the version when it's used."""

    def __init__(self, option_strings: list[str], dest: str, **kwargs: object) -> None:
        super().__init__(
            option_strings,
            dest,
            nargs=0,
            default=argparse.SUPPRESS,
            help="show program's version number and exit",
        )

    def __call__(
        self,
        parser: argparse.ArgumentParser,
        namespace: argparse.Namespace,
        values: object,
        option_string: str | None = None,
    ) -> None:
        print(f"Scorify {scorify.__version__}")
        parser.exit()


def make_parser(prog: str, description: str) -> argparse.ArgumentParser:
    """An ArgumentParser with the options every scorify tool shares."""
    parser = argparse.ArgumentParser(
        prog=prog,
        description=description,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--version", action=_VersionAction)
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
    # Write UTF-8 like open_output does, whatever the console's encoding is
    # (on Windows it's often cp1252). newline="" so CSV rows don't get \r\r\n.
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(encoding="utf-8", newline="")
    try:
        main(sys.argv[1:])
        sys.stdout.flush()
    except ScorifyError as err:
        logging.getLogger("scorify").error(err)
        sys.exit(1)
    except BrokenPipeError:
        # Output was piped into something like head, which stopped reading.
        # Point stdout at devnull so Python's flush at exit doesn't fail again.
        # https://docs.python.org/3/library/signal.html#note-on-sigpipe
        devnull = os.open(os.devnull, os.O_WRONLY)
        os.dup2(devnull, sys.stdout.fileno())
        sys.exit(1)
