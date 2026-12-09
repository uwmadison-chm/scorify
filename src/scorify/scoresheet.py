# -*- coding: utf-8 -*-
# Part of the scorify package
# Copyright (c) 2024 Board of Regents of the University of Wisconsin System
from __future__ import absolute_import

from collections.abc import Iterator, KeysView
from typing import Generic, TypeVar

from scorify import directives
from scorify import mappings
from scorify.utils import RowReader

D = TypeVar("D")


class Scoresheet(object):
    def __init__(self) -> None:
        self.errors: list[str] = []
        self.layout_section = LayoutSection()
        self.rename_section = RenameSection()
        self.exclude_section = ExcludeSection()
        self.transform_section = TransformSection()
        self.score_section = ScoreSection()
        self.aggregator_section = AggregatorSection()

    def add_error(self, message: str) -> None:
        self.errors.append(message)

    def has_errors(self) -> bool:
        return len(self.errors) > 0


class Reader(object):
    def __init__(self, data: RowReader) -> None:
        """
        data should be a csv.Reader-like object. Notably, it should be
        iterable, return a list per iteration, and support line_num.
        """
        self.data = data

    def ignorable_line(self, stripped_parts: list[str]) -> bool:
        content_parts = [p for p in stripped_parts if len(p) > 0]
        is_comment = False
        try:
            is_comment = stripped_parts[0][0] == "#"
        except IndexError:
            pass  # Obvs not a comment
        return len(content_parts) < 2 or is_comment

    def read_into_scoresheet(self, sheet: Scoresheet | None = None) -> Scoresheet:
        if sheet is None:
            sheet = Scoresheet()
        section_map: dict[str, Section] = {
            "layout": sheet.layout_section,
            "rename": sheet.rename_section,
            "exclude": sheet.exclude_section,
            "transform": sheet.transform_section,
            "score": sheet.score_section,
            "measure": sheet.aggregator_section,
        }

        for line in self.data:
            stripped_parts = [str(p).strip() for p in line]
            if self.ignorable_line(stripped_parts):
                continue
            line_type = stripped_parts[0]
            line_params = stripped_parts[1:]
            try:
                sect = section_map[line_type]
                sect.append_from_strings(line_params)
            except KeyError:
                sheet.add_error(
                    "Line {0}: I don't understand {1}".format(
                        self.data.line_num, line_type
                    )
                )
            except (
                SectionError,
                directives.DirectiveError,
                mappings.MappingError,
            ) as exc:
                sheet.add_error("Line {0}: {1}".format(self.data.line_num, str(exc)))
        if not sheet.layout_section.is_valid():
            for err in sheet.layout_section.errors:
                sheet.add_error(err)
        return sheet


class SectionError(ValueError):
    pass


class Section(Generic[D]):
    def __init__(self, directives: list[D] | None = None) -> None:
        if directives is None:
            directives = []
        super(Section, self).__init__()
        self.directives = directives
        self.errors: list[str] = []

    def append_from_strings(self, string_list: list[str]) -> None:
        raise NotImplementedError()

    def append_directive(self, directive: D) -> None:
        self.directives.append(directive)

    def __iter__(self) -> Iterator[D]:
        return iter(self.directives)

    def __len__(self) -> int:
        return len(self.directives)

    def __getitem__(self, item: int) -> D:
        return self.directives[item]


class LayoutSection(Section[directives.Layout]):
    def __init__(self, directives: list[directives.Layout] | None = None) -> None:
        super(LayoutSection, self).__init__(directives)

    def is_valid(self) -> bool:
        self.errors = []
        headers = [d for d in self.directives if d.info == "header"]
        if len(headers) > 1:
            self.errors.append("You can only have one header in your layout")
        if len(headers) < 1:
            self.errors.append("You must have one header in your layout")

        datas = [d for d in self.directives if d.info == "data"]
        if len(datas) > 1:
            self.errors.append("You can only have one data in your layout")
        if len(datas) < 1:
            self.errors.append("You must have one data in your layout")

        last_entry = self.directives[-1]
        if not last_entry.info == "data":
            self.errors.append("Data needs to come last in your layout")

        return len(self.errors) == 0

    def append_from_strings(self, string_list: list[str]) -> None:
        """
        string_list will have the "layout" stripped off already; it should
        be one of ["header", "data", "skip"] but we'll let directives.Layout
        figure that out.
        """
        if len(string_list) < 1:
            raise directives.DirectiveError(
                "layout must be 'header', 'data', or 'skip'"
            )
        self.append_directive(directives.Layout(string_list[0]))


class RenameSection(Section[directives.Rename]):
    def __init__(self, directives: list[directives.Rename] | None = None) -> None:
        self.mapper: dict[str, str] = {}
        super(RenameSection, self).__init__(directives)

    def append_from_strings(self, string_list: list[str]) -> None:
        if len(string_list) < 2:
            raise directives.DirectiveError(
                "rename needs an original and new column name"
            )
        self.append_directive(directives.Rename(string_list[0], string_list[1]))

    def append_directive(self, directive: directives.Rename) -> None:
        self.__raise_on_conflict(directive)
        self.mapper[directive.original_name] = directive.new_name
        super(RenameSection, self).append_directive(directive)

    def map_name(self, name: str) -> str:
        # Default to the original.
        return self.mapper.get(name, name)

    def __raise_on_conflict(self, directive: directives.Rename) -> None:
        conflict = next(
            (d for d in self.directives if directive.conflicts_with(d)), None
        )
        if conflict:
            raise SectionError("%s conflicts with %s" % (directive, conflict))


class ExcludeSection(Section[directives.Exclude]):
    def __init__(self, directives: list[directives.Exclude] | None = None) -> None:
        super(ExcludeSection, self).__init__(directives)

    def append_from_strings(self, string_list: list[str]) -> None:
        if len(string_list) < 1:
            raise directives.DirectiveError("exclude must have a column name")
        exclude_col = string_list[0]
        exclude_val = ""
        if len(string_list) > 1:
            exclude_val = string_list[1]
        self.append_directive(directives.Exclude(exclude_col, exclude_val))


class TransformSection(Section[directives.Transform]):
    def __init__(self, directive_list: list[directives.Transform] | None = None) -> None:
        super(TransformSection, self).__init__(directive_list)
        self.transform_dict: dict[str, directives.Transform] = {}
        self.identity_transform = directives.Transform("", "")

    def append_from_strings(self, string_list: list[str]) -> None:
        if len(string_list) < 2:
            raise directives.DirectiveError(
                "transform must have a name and transformation"
            )
        name, xform = string_list[0], string_list[1]
        self.append_directive(directives.Transform(name, xform))

    def append_directive(self, directive: directives.Transform) -> None:
        name = directive.name
        dupes = [d for d in self.directives if d.name == name]
        if len(dupes) > 0:
            raise SectionError("there's already a transform called {0}".format(name))
        self.transform_dict[name] = directive
        super(TransformSection, self).append_directive(directive)

    def known_transforms(self) -> KeysView[str]:
        return self.transform_dict.keys()

    # Looked up by name, not position
    def __getitem__(self, name: str) -> directives.Transform:  # ty: ignore[incompatible-method-override]
        if str(name).strip() == "":
            return self.identity_transform
        return self.transform_dict[name]


class ScoreSection(Section[directives.Score]):
    def __init__(self, directives: list[directives.Score] | None = None) -> None:
        super(ScoreSection, self).__init__(directives)
        self.questions_by_measure: dict[str, list[str]] = dict()
        self.all_questions: list[str] = []
        self.participant_id_column_name: str | None = None

    def get_measures(self) -> KeysView[str]:
        return self.questions_by_measure.keys()

    def append_from_strings(self, string_list: list[str]) -> None:
        if len(string_list) < 1:
            raise directives.DirectiveError("score must have a column name")
        col_name = string_list[0]
        measure_name = ""
        transform = ""
        output_name = None
        if self.participant_id_column_name is None:
            if len(string_list) != 1:
                self.errors.append(
                    "first score row should contain only the name of the participant id column"
                )
            self.participant_id_column_name = string_list[0]
        if len(string_list) > 1:
            measure_name = string_list[1]
        if len(string_list) > 2:
            transform = string_list[2]
        if len(string_list) > 3:
            output_name = string_list[3]

        if measure_name:
            if measure_name not in self.questions_by_measure:
                self.questions_by_measure[measure_name] = []
            self.questions_by_measure[measure_name].append(col_name)
            self.all_questions.append(col_name)

        self.append_directive(
            directives.Score(col_name, measure_name, transform, output_name)
        )

    def append_directive(self, directive: directives.Score) -> None:
        column = directive.column
        measure_name = directive.measure_name
        dupes = [
            d
            for d in self.directives
            if d.column == column and d.measure_name == measure_name
        ]
        if len(dupes) > 0:
            raise SectionError(
                "{0} is already part of {1}".format(column, measure_name)
            )
        super(ScoreSection, self).append_directive(directive)


class AggregatorSection(Section[directives.Aggregator]):
    def __init__(self, directives: list[directives.Aggregator] | None = None) -> None:
        super(AggregatorSection, self).__init__(directives)

    def append_from_strings(self, string_list: list[str]) -> None:
        if len(string_list) < 2:
            raise directives.DirectiveError(
                "aggregators must have a name and aggregator function"
            )
        name = string_list[0]
        agg_fx = string_list[1]
        d = directives.Aggregator(name, agg_fx)
        super(AggregatorSection, self).append_directive(d)

    def append_directive(self, directive: directives.Aggregator) -> None:
        name = directive.name
        dupes = [d for d in self.directives if d.name == name]
        if len(dupes) > 0:
            raise SectionError("{0} is already an aggregator name".format(name))
        super(AggregatorSection, self).append_directive(directive)
