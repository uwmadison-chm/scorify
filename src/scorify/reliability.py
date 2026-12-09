# Part of the scorify package
# Copyright (c) 2024 Board of Regents of the University of Wisconsin System

"""Compute reliability metrics: Cronbach's alpha and Mahalanobis distances."""

import logging
import sys
from typing import Any, TextIO

import numpy as np
import pandas as pd
import scipy as sp

from scorify import api
from scorify.files import PathLike

logger = logging.getLogger(__name__)


def get_alpha(df: pd.DataFrame) -> float:
    n = df.shape[1]
    if n <= 1:
        return 1.0

    # the 'Sigma_i(v_t)' in the numerator
    sum_variance = df.var().sum()

    # the 'v_t' in the denominator
    total_variance = df.sum(axis=1).var()

    if total_variance == 0:
        logger.warning("Chronbach's alpha failed: returning NaN")
        return float("NaN")

    result = (n / (n - 1)) * (1 - (sum_variance / total_variance))
    return result


# https://www.geeksforgeeks.org/how-to-calculate-mahalanobis-distance-in-python/
def get_mahalanobis(df: pd.DataFrame) -> Any:
    y_mu = df - np.mean(
        df, axis=0
    )  # the axis=0 is mandatory here for newer versions of pandas
    cov = np.cov(df.values.T)

    # apparently, it is possible for linalg.inv(cov) to succeed even though cov is
    # so ill-conditioned that the output is garbage for a floating point representation
    # https://stackoverflow.com/questions/13249108/efficient-pythonic-check-for-singular-matrix/13264934#13264934
    # https://stackoverflow.com/questions/31188979/is-numpy-linalg-inv-giving-the-correct-matrix-inverse-edit-why-does-inv-gi
    if not np.linalg.cond(cov) < 1 / sys.float_info.epsilon:
        logger.warning("Mahalanobis failed: returning NaN")
        return float("NaN")

    try:
        inv_covmat = np.linalg.inv(cov)
    except np.linalg.LinAlgError:
        # its probably singular
        logger.warning("Mahalanobis failed: returning NaN")
        return float("NaN")

    logger.debug(inv_covmat)
    left = np.dot(y_mu, inv_covmat)
    mahal = np.dot(left, y_mu.T)
    return mahal.diagonal()


def isnumber(x: Any) -> bool:
    try:
        float(x)
        return True
    except (TypeError, ValueError):
        return False


def print_row(
    a: object, b: object, c: object, d: object, out: TextIO | None = None
) -> None:
    """Print one row of the report. out=None means standard output."""
    print(f"{a:>15}{b:>13}{c:>13}{d:>13}", file=out)


def make_row(label: str, df: pd.DataFrame, out: TextIO | None = None) -> None:

    numpy = df.to_numpy()
    mean = np.mean(numpy)
    stdev = np.std(numpy)
    alpha = get_alpha(df)

    # we could use pingouin instead
    # (alpha, confidence) = pingouin.cronbach_alpha(df)

    print_row(label, f"{mean:11.4f}", f"{stdev:6.4f}", f"{alpha:6.4f}", out)


def compute_reliability(
    scoresheet_path: PathLike,
    data_path: PathLike,
    exclusions_path: PathLike | None = None,
    dialect: str = "excel",
    excel_sheet: int = 0,
    imputation: bool = False,
    out: TextIO | None = None,
) -> None:
    """Print a reliability report to out (standard output if None)."""
    sheet = api.load_scoresheet(scoresheet_path, dialect)
    id_name = sheet.score_section.participant_id_column_name
    raw_data = api.load_data(
        data_path, sheet, dialect, excel_sheet, exclusions_path
    ).data

    # load the data indo a pandas dataframe
    df = pd.DataFrame(data=raw_data)

    # remove rows with no participant id, e.g. if csv had blank lines
    df = df[df[id_name] != ""]

    # name the rows with the ppt id's
    df.set_index(df[id_name], inplace=True)

    # remove metadata columns
    df = df[sheet.score_section.all_questions]

    # turn any empty cells, string, etc. into NaNs
    df = df[df.applymap(isnumber)]

    # turn everything into floats
    df = df.applymap(float)

    # get rid of NaNs
    if imputation:
        df.fillna(df.mean(), inplace=True)
    else:
        df.dropna(inplace=True)

    # print header for measures section
    print("", file=out)
    print_row("", "mean", "stdev", "alpha", out)

    # handle the measures one at a time
    for measure in sheet.score_section.get_measures():
        questions = sheet.score_section.questions_by_measure[measure]
        # print mean, stdev, alpha for the measure
        make_row(measure, df[questions], out)
        for q in questions:
            # print mean, stdev, alpha for the measure omitting the question
            make_row("omit " + q, df[questions].drop(q, axis=1, inplace=False), out)

    # print header for participants section
    print("", file=out)
    print_row("participant", "measure", "mahalanobis", "p", out)

    # handle the measures one at a time
    for measure in sheet.score_section.get_measures():
        questions = sheet.score_section.questions_by_measure[measure]
        df_measure = df[questions].copy()

        # get the Mahalanobis distance for each participant
        df_measure["mahal"] = get_mahalanobis(df_measure)

        # calculate p-value for each mahalanobis distance
        df_measure["p"] = 1 - sp.stats.chi2.cdf(df_measure["mahal"], 3)

        # print out mahalanobis distance and p value for each participant
        for participant, row in df_measure.iterrows():
            print_row(
                participant, measure, f"{row['mahal']:6.4f}", f"{row['p']:6.4f}", out
            )
