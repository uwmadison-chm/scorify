# Part of the scorify package
# Copyright (c) 2024 Board of Regents of the University of Wisconsin System

"""
The main way to use scorify from Python: score a data file with a scoresheet.

    import scorify
    scored = scorify.score("scoresheet.csv", "data.csv")

All errors caused by bad input are raised as scorify.errors.ScorifyError
subclasses, with messages meant for users.
"""

import csv
from collections.abc import Mapping
from typing import TextIO

from scorify import datafile, scoresheet
from scorify.errors import ScoresheetError
from scorify.files import PathLike, read_rows
from scorify.scorer import ScoredData, Scorer
from scorify.utils import pp


def load_scoresheet(path: PathLike, dialect: str = "excel") -> scoresheet.Scoresheet:
    """Read a scoresheet, raising ScoresheetError if it has any errors."""
    sheet = scoresheet.Reader(read_rows(path, dialect)).read_into_scoresheet()
    if sheet.has_errors():
        raise ScoresheetError(str(path), sheet.errors)
    return sheet


def load_exclusions(
    path: PathLike, dialect: str = "excel"
) -> scoresheet.ExcludeSection:
    """Read the exclude lines from a file. Other errors in the file are ignored."""
    sheet = scoresheet.Reader(read_rows(path, dialect)).read_into_scoresheet()
    return sheet.exclude_section


def load_data(
    path: PathLike,
    sheet: scoresheet.Scoresheet,
    dialect: str = "excel",
    excel_sheet: int = 0,
    exclusions_path: PathLike | None = None,
) -> datafile.Datafile:
    """Read a data file laid out as the scoresheet says, and apply exclusions."""
    data = datafile.Datafile(
        read_rows(path, dialect, excel_sheet),
        sheet.layout_section,
        sheet.rename_section,
    )
    data.read()
    if exclusions_path is not None:
        data.apply_exclusions(load_exclusions(exclusions_path, dialect))
    data.apply_exclusions(sheet.exclude_section)
    return data


def score(
    scoresheet_path: PathLike,
    data_path: PathLike,
    exclusions_path: PathLike | None = None,
    dialect: str = "excel",
    excel_sheet: int = 0,
    ignore_missing: bool = False,
) -> ScoredData:
    """
    Score a data file with a scoresheet. If ignore_missing is True, scored
    columns that aren't in the data file are left blank instead of raising
    ScoringError.
    """
    sheet = load_scoresheet(scoresheet_path, dialect)
    data = load_data(data_path, sheet, dialect, excel_sheet, exclusions_path)
    scored = Scorer.score(
        data, sheet.transform_section, sheet.score_section, ignore_missing
    )
    Scorer.add_measures(scored, sheet.aggregator_section)
    return scored


def write_scored(
    scored: ScoredData,
    out: TextIO,
    nans_as: str = "NaN",
    dialect: str = "excel",
    header_map: Mapping[str, str] | None = None,
) -> None:
    """
    Write scored data as CSV. If header_map is given, each output header is
    formatted with str.format_map(header_map).
    """
    writer = csv.writer(out, dialect=dialect)
    if header_map is None:
        writer.writerow(scored.header)
    else:
        writer.writerow([h.format_map(header_map) for h in scored.header])
    for row in scored.keep:
        writer.writerow([row.get(h, "") for h in scored.header])
    for row in scored:
        writer.writerow([pp(row[h], none_val=nans_as) for h in scored.header])
