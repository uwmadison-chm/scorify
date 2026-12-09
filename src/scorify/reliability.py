"""Compute reliability metrics

Usage:
  reliability [options] <scoresheet> <datafile>
  reliability -h | --help

Options:
  -h --help              Show this screen
  --version              Show version
  --exclusions=<file>    A scoresheet with additional exclude commands
  --page-number=<num>    If using an Excel datafile as input, what sheet
                         should we use? Indexed from 0. [default: 0]
  --dialect=<dialect>    The dialect for CSV files; options are 'excel' or
                         'excel-tab' [default: excel]
  --imputation           Use mean substitution for missing values; the
                         default is to use list-wise deletion
  --output=<file>        An output file to write to [default: STDOUT]
  -q --quiet             Don't print errors
  -v, --verbose          Print extra debugging output
"""

import logging
import sys
from typing import Any

import numpy as np
import pandas as pd
import scipy as sp
from docopt import docopt
from schema import And, Or, Schema, SchemaError, Use

import scorify
from scorify import api
from scorify.errors import ScorifyError


def validate_arguments(arguments: dict[str, Any]) -> dict[str, Any]:
    # schema's type hints reject valid Or/And arguments; #60 replaces schema
    s = Schema(
        {
            "--page-number": Use(int),
            "--output": str,
            "--exclusions": Or(str, None),  # ty: ignore[invalid-argument-type]
            "--dialect": And(
                Use(str.lower),  # ty: ignore[invalid-argument-type]
                lambda s: s in ["excel", "excel-tab"],
                error="Dialect must be excel or excel-tab",
            ),
            str: object,  # Ignore extras
        }
    )
    try:
        validated = s.validate(arguments)
    except SchemaError as e:
        logging.error("Error: " + str(e))
        sys.exit(1)
    if validated["--quiet"]:
        logging.root.setLevel(logging.CRITICAL)
    if validated["--verbose"]:
        logging.root.setLevel(logging.DEBUG)
    return validated


def parse_arguments(argv: list[str] | None = None) -> dict[str, Any]:
    return docopt(__doc__, argv, version=f"Scorify {scorify.__version__}")


def main() -> None:
    logging.basicConfig(format="%(message)s", stream=sys.stderr, level=logging.INFO)
    main_test(sys.argv[1:])


def main_test(test_args: list[str]) -> None:
    try:
        compute_reliability(parse_arguments(test_args))
    except ScorifyError as err:
        logging.error(err)
        sys.exit(1)


def get_alpha(df: pd.DataFrame) -> float:
    n = df.shape[1]
    if n <= 1:
        return 1.0

    # the 'Sigma_i(v_t)' in the numerator
    sum_variance = df.var().sum()

    # the 'v_t' in the denominator
    total_variance = df.sum(axis=1).var()

    if total_variance == 0:
        logging.warning("Chronbach's alpha failed: returning NaN")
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
        logging.warning("Mahalanobis failed: returning NaN")
        return float("NaN")

    try:
        inv_covmat = np.linalg.inv(cov)
    except np.linalg.LinAlgError:
        # its probably singular
        logging.warning("Mahalanobis failed: returning NaN")
        return float("NaN")

    logging.debug(inv_covmat)
    left = np.dot(y_mu, inv_covmat)
    mahal = np.dot(left, y_mu.T)
    return mahal.diagonal()


def isnumber(x: Any) -> bool:
    try:
        float(x)
        return True
    except (TypeError, ValueError):
        return False


def print_row(a: object, b: object, c: object, d: object) -> None:
    print(f"{a:>15}{b:>13}{c:>13}{d:>13}")


def make_row(label: str, df: pd.DataFrame) -> None:

    numpy = df.to_numpy()
    mean = np.mean(numpy)
    stdev = np.std(numpy)
    alpha = get_alpha(df)

    # we could use pingouin instead
    # (alpha, confidence) = pingouin.cronbach_alpha(df)

    print_row(label, f"{mean:11.4f}", f"{stdev:6.4f}", f"{alpha:6.4f}")


def compute_reliability(arguments: dict[str, Any]) -> None:

    # process inputs
    validated = validate_arguments(arguments)
    logging.debug(validated)
    sheet = api.load_scoresheet(validated["<scoresheet>"], validated["--dialect"])
    id_name = sheet.score_section.participant_id_column_name
    raw_data = api.load_data(
        validated["<datafile>"],
        sheet,
        validated["--dialect"],
        validated["--page-number"],
        validated["--exclusions"],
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
    if validated["--imputation"]:
        df.fillna(df.mean(), inplace=True)
    else:
        df.dropna(inplace=True)

    # print header for measures section
    print("")
    print_row("", "mean", "stdev", "alpha")

    # handle the measures one at a time
    for measure in sheet.score_section.get_measures():
        questions = sheet.score_section.questions_by_measure[measure]
        # print mean, stdev, alpha for the measure
        make_row(measure, df[questions])
        for q in questions:
            # print mean, stdev, alpha for the measure omitting the question
            make_row("omit " + q, df[questions].drop(q, axis=1, inplace=False))

    # print header for participants section
    print("")
    print_row("participant", "measure", "mahalanobis", "p")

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
            print_row(participant, measure, f"{row['mahal']:6.4f}", f"{row['p']:6.4f}")


if __name__ == "__main__":
    main()
