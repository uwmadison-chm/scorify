import csv
import math
import sys
from pathlib import Path

import pytest

from scorify.cli import run, score_data
from scorify.errors import AggregatorError, ScoresheetError

from .base import from_subdir


def run_score_data(scoresheet, data, output, sheet=None):
    args = [
        f"--output={output}",
        from_subdir("input", scoresheet),
        from_subdir("input", data),
    ]
    if sheet:
        args.append(f"--sheet={sheet}")
    score_data.main(args)


def run_test(scoresheet, data, expected, output):
    run_score_data(scoresheet, data, output)

    expected_content = Path(from_subdir("input", expected)).read_text()
    actual_content = output.read_text()
    assert actual_content == expected_content


def run_excel_test(scoresheet, data, expected, output, sheet=None):
    run_score_data(scoresheet, data, output, sheet=sheet)

    with open(from_subdir("input", expected)) as ecsv:
        elist = list(csv.reader(ecsv))

    with output.open() as acsv:
        alist = list(csv.reader(acsv))

    # Compare length
    assert len(elist) == len(alist)
    # Compare content
    assert elist == alist


def test_basic_integration(tmp_path):
    run_test(
        "001_scoresheet.csv", "001_data.csv", "001_expected.csv", tmp_path / "out.csv"
    )


def test_scoresheet_error(tmp_path):
    with pytest.raises(ScoresheetError):
        run_score_data(
            "002_broken_scoresheet.csv", "001_data.csv", tmp_path / "out.csv"
        )


def test_errors_exit_with_status_1(monkeypatch, caplog):
    scoresheet = from_subdir("input", "002_broken_scoresheet.csv")
    data = from_subdir("input", "001_data.csv")
    monkeypatch.setattr(sys, "argv", ["score_data", scoresheet, data])
    with pytest.raises(SystemExit) as e:
        run(score_data.main)
    assert e.value.code == 1
    assert "Line 12" in caplog.text


def test_excel_integration(tmp_path):
    run_excel_test(
        "003_scoresheet.xlsx", "003_data.xlsx", "003_expected.csv", tmp_path / "out.csv"
    )


def test_excel_specific_sheet(tmp_path):
    run_excel_test(
        "003_scoresheet.xlsx",
        "003_data.xlsx",
        "004_expected.csv",
        tmp_path / "out.csv",
        sheet=1,
    )


def test_excel_integration_error(tmp_path):
    # Need to confirm that input with errors gets correctly handled in excel
    # land
    with pytest.raises(ScoresheetError):
        run_score_data(
            "004_broken_scoresheet.xlsx", "003_data.xlsx", tmp_path / "out.csv"
        )


def test_score_column_names(tmp_path):
    run_test(
        "005_scoresheet.csv", "005_data.csv", "005_expected.csv", tmp_path / "out.csv"
    )


def test_ratio_of_untransformed_columns(tmp_path):
    # #47
    scoresheet = tmp_path / "ss.csv"
    scoresheet.write_text(
        'layout,header\nlayout,data\nscore,ppt\nscore,q1,a\nscore,q2,b\nmeasure,r,"ratio(a,b)"\n'
    )
    data = tmp_path / "data.csv"
    data.write_text("ppt,q1,q2\n1,3,4\n2,,4\n")
    output = tmp_path / "out.csv"
    score_data.main([f"--output={output}", str(scoresheet), str(data)])
    rows = list(csv.DictReader(output.open()))
    assert float(rows[0]["r"]) == 0.75
    assert math.isnan(float(rows[1]["r"]))


def test_exclude_missing_column_exits_with_message(tmp_path, monkeypatch, caplog):
    # #48
    scoresheet = tmp_path / "ss.csv"
    scoresheet.write_text(
        "layout,header\nlayout,data\nscore,ppt\nscore,q1,anx\nexclude,PPT,3\n"
    )
    data = tmp_path / "data.csv"
    data.write_text("ppt,q1\n3,1\n")
    monkeypatch.setattr(sys, "argv", ["score_data", str(scoresheet), str(data)])
    with pytest.raises(SystemExit) as e:
        run(score_data.main)
    assert e.value.code == 1
    assert "Can't find 'PPT' in data columns" in caplog.text


def test_ratio_with_wrong_number_of_values_is_an_error(tmp_path):
    # Used to quietly give NaN for every row
    scoresheet = tmp_path / "ss.csv"
    scoresheet.write_text(
        'layout,header\nlayout,data\nscore,ppt\nscore,q1,a\nmeasure,r,"ratio(a)"\n'
    )
    data = tmp_path / "data.csv"
    data.write_text("ppt,q1\n1,3\n")
    output = tmp_path / "out.csv"
    with pytest.raises(AggregatorError, match=r"Can't compute r: ratio\(\) needs two"):
        score_data.main([f"--output={output}", str(scoresheet), str(data)])
