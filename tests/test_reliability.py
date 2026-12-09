import io

import numpy as np
import pandas as pd
import scipy as sp

from scorify import reliability


def test_alpha():

    # https://www.youtube.com/watch?v=G0RblT5qkFQ
    df = pd.DataFrame(
        data=[
            [2, 1, 1],
            [6, 5, 5],
            [8, 6, 9],
            [3, 2, 4],
            [2, 3, 2],
            [8, 6, 6],
            [5, 6, 4],
        ]
    )
    assert abs(reliability.get_alpha(df) - 0.94) < 0.01

    # https://www.youtube.com/watch?v=G0RblT5qkFQ
    df = pd.DataFrame(
        data=[
            [4, 4, 3, 5, 3],
            [3, 5, 1, 4, 1],
            [3, 4, 4, 4, 4],
            [3, 3, 5, 2, 1],
            [3, 4, 5, 4, 3],
            [4, 5, 5, 3, 2],
            [2, 5, 5, 3, 4],
            [3, 4, 4, 2, 4],
            [3, 5, 4, 4, 3],
            [3, 3, 2, 3, 2],
            [3, 3, 2, 3, 2],
            [3, 4, 1, 4, 2],
            [2, 5, 3, 3, 1],
            [4, 4, 4, 4, 2],
            [3, 3, 5, 5, 1],
            [3, 4, 5, 4, 3],
            [4, 4, 1, 3, 1],
            [3, 3, 5, 4, 4],
            [2, 5, 3, 4, 2],
            [3, 3, 2, 3, 2],
        ]
    )
    assert abs(reliability.get_alpha(df) - 0.289826) < 0.000001


def test_mahalanobis():

    # https://www.geeksforgeeks.org/how-to-calculate-mahalanobis-distance-in-python/
    df = pd.DataFrame(
        data=[
            [
                100000,
                800000,
                650000,
                700000,
                860000,
                730000,
                400000,
                870000,
                780000,
                400000,
            ],
            [16000, 60000, 300000, 10000, 252000, 350000, 260000, 510000, 2000, 5000],
            [300, 400, 1230, 300, 400, 104, 632, 221, 142, 267],
            [60, 88, 90, 87, 83, 81, 72, 91, 90, 93],
            [76, 89, 89, 57, 79, 84, 78, 99, 97, 99],
        ]
    )
    df = df.T
    mahal = reliability.get_mahalanobis(df)
    expected = [
        6.055764,
        2.579036,
        6.762529,
        7.482670,
        2.027900,
        2.380654,
        2.147466,
        4.915337,
        4.025548,
        6.623069,
    ]
    assert np.sum(np.abs(np.subtract(mahal, expected))) < 0.0001


def test_make_row_writes_to_out():
    df = pd.DataFrame({"q1": [1.0, 2.0, 3.0], "q2": [1.0, 2.0, 4.0]})
    out = io.StringIO()
    reliability.make_row("m", df, out)
    assert out.getvalue().split() == ["m", "2.1667", "1.0672", "0.9474"]


SCORESHEET = """\
layout,header
layout,data
score,ppt
score,q1,anx
score,q2,anx,rev
score,q3,anx
score,q1,pair
score,q3,pair
transform,rev,"map(1:5,5:1)"
measure,anx_mean,mean(anx)
"""

DATA = """\
ppt,q1,q2,q3
1,1,5,2
2,2,4,1
3,4,2,5
4,5,1,4
5,3,3,3
6,2,5,1
,,,
7,3,,2
"""


def run_reliability(tmp_path, **kwargs):
    scoresheet = tmp_path / "scoresheet.csv"
    scoresheet.write_text(SCORESHEET)
    data = tmp_path / "data.csv"
    data.write_text(DATA)
    out = io.StringIO()
    reliability.compute_reliability(scoresheet, data, out=out, **kwargs)
    return [line.split() for line in out.getvalue().splitlines() if line.strip()]


def test_compute_reliability_applies_transforms(tmp_path):
    rows = run_reliability(tmp_path)
    # q2 is reverse-scored, so the three anx items agree closely
    assert rows[:8] == [
        ["mean", "stdev", "alpha"],
        ["anx", "2.7222", "1.4455", "0.9530"],
        ["omit", "q1", "2.6667", "1.4907", "0.9189"],
        ["omit", "q2", "2.7500", "1.4216", "0.8889"],
        ["omit", "q3", "2.7500", "1.4216", "0.9825"],
        ["pair", "2.7500", "1.4216", "0.8889"],
        ["omit", "q1", "2.6667", "1.4907", "1.0000"],
        ["omit", "q3", "2.8333", "1.3437", "1.0000"],
    ]
    # participant 7 is missing q2, so list-wise deletion drops them
    assert rows[8] == ["participant", "measure", "mahalanobis", "p"]
    assert [r[0] for r in rows[9:]] == ["1", "2", "3", "4", "5", "6"] * 2


def test_compute_reliability_mahalanobis_df_is_item_count(tmp_path):
    rows = run_reliability(tmp_path)
    for _participant, measure, mahal, p in rows[9:]:
        n_items = {"anx": 3, "pair": 2}[measure]
        expected = 1 - sp.stats.chi2.cdf(float(mahal), n_items)
        assert abs(float(p) - expected) < 0.0001


def test_compute_reliability_imputation_keeps_incomplete_rows(tmp_path):
    rows = run_reliability(tmp_path, imputation=True)
    participants = [r[0] for r in rows[9:]]
    assert participants == ["1", "2", "3", "4", "5", "6", "7"] * 2
