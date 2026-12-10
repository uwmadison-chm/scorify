# Part of the scorify package
# Copyright (c) 2024 Board of Regents of the University of Wisconsin System

"""
Reading input files (CSV or Excel) and writing output CSV files.
"""

import csv
import io
import os
import zipfile
from pathlib import Path
from typing import TextIO

from scorify.errors import FileError
from scorify.utils import RowReader

PathLike = str | os.PathLike[str]

EXCEL_SUFFIXES = {".xlsx", ".xlsm", ".xltx", ".xltm"}


def read_rows(path: PathLike, dialect: str = "excel", sheet: int = 0) -> RowReader:
    """
    Read a CSV or Excel file into a csv.reader-like object. For Excel files,
    sheet is the 0-based index of the worksheet to read.
    """
    path = Path(path).expanduser()
    suffix = path.suffix.lower()
    if suffix == ".xls":
        raise FileError(
            f"Can't read {path}: old .xls files aren't supported. "
            "Save it as .xlsx or .csv instead."
        )
    if suffix in EXCEL_SUFFIXES:
        return _read_excel(path, sheet)
    return _read_csv(path, dialect)


def _read_csv(path: Path, dialect: str) -> RowReader:
    try:
        text = path.read_text(encoding="utf-8-sig")
    except OSError as err:
        raise FileError(f"Can't open {path}: {err.strerror}") from err
    except UnicodeDecodeError as err:
        raise FileError(f"Can't read {path}: it isn't UTF-8 text") from err
    return csv.reader(io.StringIO(text), dialect=dialect)


def _read_excel(path: Path, sheet: int) -> RowReader:
    # openpyxl is slow to import (it pulls in numpy when available), so only
    # load it when we're actually reading an Excel file.
    import openpyxl
    from openpyxl.utils.exceptions import InvalidFileException

    from scorify.excel_reader import ExcelReader

    try:
        workbook = openpyxl.load_workbook(path)
    except OSError as err:
        raise FileError(f"Can't open {path}: {err.strerror}") from err
    except (InvalidFileException, zipfile.BadZipFile) as err:
        raise FileError(f"Can't read {path}: {err}") from err
    if not 0 <= sheet < len(workbook.sheetnames):
        raise FileError(
            f"{path} has {len(workbook.sheetnames)} sheet(s); "
            f"there is no sheet {sheet} (sheets are numbered from 0)"
        )
    return ExcelReader(workbook[workbook.sheetnames[sheet]])


def open_output(path: PathLike) -> TextIO:
    """Open a file for writing CSV output. Use it in a with block."""
    path = Path(path).expanduser()
    try:
        return path.open("w", newline="", encoding="utf-8")
    except OSError as err:
        raise FileError(f"Can't write to {path}: {err.strerror}") from err
