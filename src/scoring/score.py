"""
Module 1b: score each company out of 100 against fixed, published benchmarks.

The score has two halves (50/50 by default, see config.py):

  Where they are now     emissions per kWh, renewable share, green capex
  Where they're heading  net-zero year, interim target pace, coal exit, SBTi

Each measure earns 0 to 100 points on a straight line between two benchmark
values. config.SCORE_MEASURES lists them, with the source of each one. The
measures in a half count equally. A value the reports don't state earns 0
points and is shown as "Not stated". Scope 2 and 3 emissions are shown on the
website but not scored, because companies count them too differently.

Run it with:

    python -m src.scoring.score

It prints the scores and saves them to data/processed/scores.csv. It uses the
same combined data as the CSV files and the website, including the values
checked by hand. No AI, so it costs nothing and always gives the same answer.
"""

import pandas as pd

from src import config
from src.scoring.combine import combine_company, load_results


# ---------------------------------------------------------------------------
# From a reported value to points
# ---------------------------------------------------------------------------

def interim_pace(field: dict) -> float | None:
    """
    How fast the interim target cuts emissions, in % a year.
    E.g. -80% from 2017 to 2030 -> 80 / 13 = 6.15% a year.
    None if the target doesn't give a percentage, a base year and a target year.
    """
    cut, start, end = field["reduction_pct"], field["base_year"], field["target_year"]
    if cut is None or start is None or end is None or end <= start:
        return None
    return cut / (end - start)


def measure_value(measure: dict, field: dict) -> float | None:
    """The number a measure is scored on, or None if it isn't stated."""
    if field["conflict"]:
        return None  # two reports disagree and nobody has decided by hand
    if measure["field"] == "interim_target":
        return interim_pace(field)
    value = field["value"]
    if isinstance(value, bool):
        return 1 if value else 0  # SBTi: yes = 1, no = 0
    return value


def points(measure: dict, value: float | None) -> float:
    """
    Points on a straight line from measure["zero"] (0 points) to
    measure["full"] (100 points), kept between 0 and 100. Works both ways:
    for emissions per kWh lower is better, for renewables higher is better.
    """
    if value is None:
        return 0.0
    share = (value - measure["zero"]) / (measure["full"] - measure["zero"])
    return round(100 * min(1.0, max(0.0, share)), 1)


def describe(measure: dict, field: dict, value: float | None) -> str:
    """The value as it was scored, in words, e.g. '415 g/kWh' or '-80% over 13 years = 6.2% a year'."""
    if value is None:
        return "Two reports disagree" if field["conflict"] else "Not stated"
    key = measure["key"]
    if key == "intensity":
        return f"{value:g} g/kWh"
    if key in ("renewables", "green_capex"):
        return f"{value:g}%"
    if key == "interim_pace":
        years = field["target_year"] - field["base_year"]
        return (f"−{field['reduction_pct']:g}% from {field['base_year']} to {field['target_year']} "
                f"({years} years) = {value:.1f}% a year")
    if key == "sbti":
        return "Yes" if value else "No"
    return str(value)  # years


# ---------------------------------------------------------------------------
# One company's score
# ---------------------------------------------------------------------------

def score_company(fields: dict, weight_now_pct: float = config.DEFAULT_WEIGHT_NOW_PCT) -> dict:
    """
    Score one company from its combined fields (see combine.py). Returns the
    points for each measure, the score for each half, and the total.
    """
    measures = {}
    for measure in config.SCORE_MEASURES:
        field = fields[measure["field"]]
        value = measure_value(measure, field)
        measures[measure["key"]] = {
            "value": value,
            "stated": value is not None,
            "points": points(measure, value),
            "detail": describe(measure, field, value),
        }

    halves = {}
    for half in config.SCORE_HALVES:
        in_half = [measures[m["key"]]["points"] for m in config.SCORE_MEASURES if m["half"] == half]
        # Equal weights within a half. Kept to 2 decimals, so the total
        # rounds the same way here and on the website.
        halves[half] = round(sum(in_half) / len(in_half), 2)

    weight_now = weight_now_pct / 100
    total = weight_now * halves["now"] + (1 - weight_now) * halves["heading"]
    return {"measures": measures, "halves": halves, "total": round(total, 1)}


# ---------------------------------------------------------------------------
# All companies: terminal table and CSV
# ---------------------------------------------------------------------------

def score_all() -> list[dict]:
    """Score every company with saved results, highest total first."""
    scored = []
    for company, results in load_results().items():
        combined = combine_company(company, results)
        scored.append({"company": company, **score_company(combined["fields"])})
    return sorted(scored, key=lambda s: -s["total"])


def csv_row(score: dict) -> dict:
    row = {"company": score["company"], "total": score["total"]}
    for half, label in config.SCORE_HALVES.items():
        row[f"{half}_score"] = score["halves"][half]
    for measure in config.SCORE_MEASURES:
        result = score["measures"][measure["key"]]
        row[f"{measure['key']}_points"] = result["points"]
        row[f"{measure['key']}_scored_on"] = result["detail"]
    return row


def main() -> None:
    scores = score_all()
    if not scores:
        print("No saved results yet, so nothing to score.")
        return

    weight = config.DEFAULT_WEIGHT_NOW_PCT
    print(f"\nScores out of 100 ({weight}% where they are now, {100 - weight}% where they're heading)\n")
    print(f"  {'Company':12}{'Total':>7}{'Now':>7}{'Heading':>9}   Not stated")
    for score in scores:
        missing = [m["label"] for m in config.SCORE_MEASURES if not score["measures"][m["key"]]["stated"]]
        print(f"  {score['company']:12}{score['total']:7.1f}{score['halves']['now']:7.1f}"
              f"{score['halves']['heading']:9.1f}   {', '.join(missing) or '-'}")

    config.PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    pd.DataFrame([csv_row(s) for s in scores]).to_csv(config.SCORES_CSV, index=False)
    print(f"\nSaved to {config.SCORES_CSV.relative_to(config.PROJECT_ROOT)}")


if __name__ == "__main__":
    main()
