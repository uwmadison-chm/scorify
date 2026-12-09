# Part of the scorify package
# Copyright (c) 2024 Board of Regents of the University of Wisconsin System

"""
Reads data files (or CSV objects) into datafile objects.

Datafiles are iterable and indexable by column name. When reading, you pass
in a scoresheet.LayoutSection, which tells you where data and header sections
are.
"""

import logging
from collections.abc import Iterable, Iterator

from scorify.errors import ExclusionError
from scorify.scoresheet import ExcludeSection, LayoutSection, RenameSection

logger = logging.getLogger(__name__)

# One line of data, keyed by column name
Row = dict[str, str]


def is_blank(line: list[str]) -> bool:
    return all(str(cell).strip() == "" for cell in line)


class Datafile:
    def __init__(
        self,
        lines: Iterable[list[str]],
        layout_section: LayoutSection,
        rename_section: RenameSection,
    ) -> None:
        self.lines = lines
        self.layout_section = layout_section
        self.rename_section = rename_section
        self.header: list[str] = []
        self.keep: list[Row] = []
        self.data: list[Row] = []
        super().__init__()

    def read(self) -> None:
        self.header = []
        self.data = []
        self.keep = []
        for line_num, line in enumerate(self.lines):
            # Since we assume layout_section is valid, we only care about
            # header and skip and keep lines -- everything else must be data.
            line_type = ""
            if line_num < len(self.layout_section.directives):
                line_type = self.layout_section.directives[line_num].info
            if line_type == "skip":
                continue
            if line_type == "header":
                self.header = [self.rename_section.map_name(h.strip()) for h in line]
                # Warn if header contains duplicates
                # Don't warn if there's a duplicate blank header, which we see
                # from Excel input sometimes
                seen: set[str] = set()
                duplicates: set[str] = set()
                for x in self.header:
                    if x in seen:
                        duplicates.add(x)
                    elif x != "":
                        seen.add(x)
                if len(duplicates) > 0:
                    logger.warning(f"Duplicates {duplicates} in header {self.header}")
            elif line_type == "keep":
                self.append_keep(line)
            elif is_blank(line):
                # Excel sheets and CSVs often end with empty rows; see #55
                continue
            else:
                self.append_data(line)

    def pad_data(self, data: list[str]) -> list[str]:
        # Force lines of funny length to be the header's length
        len_diff = len(self.header) - len(data)
        padding = [""] * len_diff
        return data + padding

    def append_data(self, data: list[str]) -> None:
        full_line = self.pad_data(data)
        self.data.append(dict(zip(self.header, full_line, strict=False)))

    def append_keep(self, data: list[str]) -> None:
        full_line = self.pad_data(data)
        self.keep.append(dict(zip(self.header, full_line, strict=False)))

    def apply_exclusions(self, exclusion_section: ExcludeSection) -> None:
        new_data: list[Row] = []
        for row in self.data:
            try:
                exclude = any(e.excludes(row) for e in exclusion_section)
            except KeyError as exc:
                # self.data is a list and has no header; see #48
                raise ExclusionError(
                    "data columns",
                    str(exc),
                    self.data.header,  # ty: ignore[missing-attribute]
                ) from exc
            if not exclude:
                new_data.append(row)
        self.data = new_data

    def __len__(self) -> int:
        return len(self.data)

    def __iter__(self) -> Iterator[Row]:
        return iter(self.data)

    def __getitem__(self, item: int) -> Row:
        return self.data[item]
