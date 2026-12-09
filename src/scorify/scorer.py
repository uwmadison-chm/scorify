# Part of the scorify package
# Copyright (c) 2024 Board of Regents of the University of Wisconsin System

from collections import defaultdict
from collections.abc import Iterable, Iterator

from scorify.datafile import Datafile
from scorify.directives import Score
from scorify.errors import (
    AggregationError,
    AggregatorError,
    ScoringError,
    TransformError,
)
from scorify.mappings import Scored
from scorify.scoresheet import AggregatorSection, ScoreSection, TransformSection

# One line of scored output, keyed by output column name
ScoredRow = dict[str, Scored]

NaN = float("nan")


class ScoredData:
    def __init__(
        self,
        header: list[str] | None = None,
        keep: list[dict[str, str]] | None = None,
        data: list[ScoredRow] | None = None,
        measure_columns: dict[str, list[str]] | None = None,
    ) -> None:
        self.header = header or []
        self.data = data or []
        self.keep = keep or []
        self.measure_columns: dict[str, list[str]] = measure_columns or defaultdict(
            list
        )

    def columns_for(self, measure_list: Iterable[str]) -> list[str]:
        out: list[str] = []
        for name in measure_list:
            if name in self.measure_columns:
                out.extend(self.measure_columns[name])
            elif name in self.header:
                out.append(name)
            else:
                raise KeyError(name)
        return out

    def known_measures(self) -> list[str]:
        return [m for m in self.measure_columns if len(m.strip()) > 0]

    def __len__(self) -> int:
        return len(self.data)

    def __iter__(self) -> Iterator[ScoredRow]:
        return iter(self.data)


class Scorer:
    @classmethod
    def score_name(cls, directive: Score) -> str:
        if directive.output_name:
            return directive.output_name
        name = directive.column
        if directive.measure_name != "None" and len(directive.measure_name) > 0:
            name += ": " + directive.measure_name
        if len(directive.transform) > 0:
            name += ": " + directive.transform
        return name

    @classmethod
    def make_measure_columns(cls, score_section: ScoreSection) -> dict[str, list[str]]:
        mc: dict[str, list[str]] = defaultdict(list)
        for d in score_section.directives:
            mc[d.measure_name].append(cls.score_name(d))
        return mc

    @classmethod
    def score(
        cls,
        datafile: Datafile,
        transform_section: TransformSection,
        score_section: ScoreSection,
        ignore_missing: bool = False,
    ) -> ScoredData:
        out = ScoredData()
        out.header = [cls.score_name(d) for d in score_section.directives]
        out.measure_columns = cls.make_measure_columns(score_section)

        for k in datafile.keep:
            kept: dict[str, str] = {}
            for d in score_section.directives:
                name = cls.score_name(d)
                try:
                    kept[name] = k[d.column]
                except KeyError:
                    # No kept data for this column? No worries, just blank is fine
                    kept[name] = ""

            out.keep.append(kept)

        for r in datafile.data:
            scored: ScoredRow = {}
            for s in score_section.directives:
                try:
                    tx = transform_section[s.transform]
                except KeyError as exc:
                    raise TransformError(
                        "transforms",
                        "Key not found: " + s.transform,
                        transform_section.known_transforms(),
                    ) from exc

                name = cls.score_name(s)
                sval: Scored
                if ignore_missing and s.column not in r:
                    sval = ""
                else:
                    try:
                        sval = tx.transform(r[s.column])
                    except KeyError as err:
                        raise ScoringError(
                            "data columns", str(err), datafile.header
                        ) from err
                    except ValueError:
                        sval = NaN
                scored[name] = sval
            out.data.append(scored)

        return out

    @classmethod
    def add_measures(
        cls, scored_data: ScoredData, aggregatror_section: AggregatorSection
    ) -> None:
        for m in aggregatror_section.directives:
            scored_data.header.append(m.name)
        for row in scored_data.data:
            for m in aggregatror_section.directives:
                try:
                    cols = scored_data.columns_for(m.to_use)
                except KeyError as exc:
                    raise AggregationError(
                        "measures", str(exc), scored_data.known_measures()
                    ) from exc
                vals = [row[col] for col in cols]
                try:
                    row[m.name] = m.agg_fx(vals)
                except AggregatorError as err:
                    # A scoresheet mistake, like ratio() of three columns.
                    # AggregatorError is a ValueError, so catch it first.
                    raise AggregatorError(f"Can't compute {m.name}: {err}") from err
                except ValueError:
                    row[m.name] = NaN
