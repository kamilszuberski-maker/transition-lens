"""
Combine each company's PDFs into one row, and flag conflicts between them.

Each PDF is extracted on its own (see extract.py). Then, for every company
and every field, this file:

  1. ignores PDFs that don't state the value;
  2. sets aside values from PDFs covering a different year than the company's
     latest one (they are mentioned in the note but not compared);
  3. compares the remaining values:
       - they agree, allowing for rounding -> keep the value and record which
         file it came from (other files that confirm it go in the note)
       - they disagree -> leave the value EMPTY, set conflict = True and list
         every figure with its file and page, so you can decide by hand.
  4. applies any decisions made by hand (data/hand_checks.csv), which
     replace the AI's value and keep the reason.

The rounding rules are in config.py. This is plain Python, not AI, so it
costs nothing and always gives the same answer.
"""

import json
import re

import pandas as pd

from src import config
from src.scoring.fields import ReportExtraction
from src.scoring.hand_checks import apply_hand_checks

INTERIM_TARGET_PARTS = ["target_year", "reduction_pct", "base_year", "scopes_covered", "target_type"]

# These describe the report rather than the company's performance, so they
# are never flagged as conflicts (e.g. "E.ON SE" vs "E.ON" is fine).
DESCRIPTIVE_FIELDS = ["company_name", "reporting_year"]

# When several files agree, the evidence shown comes from the file whose quote
# check was best ("exact" first, then "close", then anything else).
QUOTE_CHECK_RANK = {"exact": 0, "close": 1}


# ---------------------------------------------------------------------------
# Loading saved results
# ---------------------------------------------------------------------------

def load_results() -> dict[str, list[dict]]:
    """Read every saved per-PDF result, grouped by company folder name."""
    companies: dict[str, list[dict]] = {}
    for path in sorted(config.EXTRACTIONS_DIR.glob("*/*.json")):
        companies.setdefault(path.parent.name, []).append(json.loads(path.read_text()))
    return companies


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------

def has_value(field_name: str, field: dict) -> bool:
    if field_name == "interim_target":
        return any(field[part] is not None for part in INTERIM_TARGET_PARTS)
    return field["value"] is not None


def display_value(field_name: str, field: dict) -> str | None:
    """A readable version of a value, e.g. '51,890,000' or '78.5%'."""
    if not has_value(field_name, field):
        return None
    if field_name == "interim_target":
        return (
            f"-{field['reduction_pct']}% by {field['target_year']} vs {field['base_year']} "
            f"(scopes {field['scopes_covered']}, {field['target_type']})"
        )
    value = field["value"]
    if field_name.endswith("_tco2e"):
        return f"{value:,.0f}"
    if field_name.endswith("_per_kwh"):
        return f"{value:g} g/kWh"
    if field_name.endswith("_pct"):
        return f"{value:g}%"
    return str(value)


def numbers_close(a, b, field_name: str) -> bool:
    """Are two numbers the same once rounding is allowed for?"""
    if a is None or b is None:
        return a is None and b is None
    if field_name.endswith(("_tco2e", "_per_kwh")):
        return abs(a - b) <= config.CONFLICT_TOLERANCE_RELATIVE * max(abs(a), abs(b))
    if field_name.endswith("_pct") or field_name == "reduction_pct":
        return abs(a - b) <= config.CONFLICT_TOLERANCE_PERCENTAGE_POINTS
    return a == b  # years and yes/no answers must match exactly


def same_scopes(a: str | None, b: str | None) -> bool:
    """'1+2', '1 + 2' and '1, 2' all mean the same thing."""
    digits = lambda text: sorted(re.findall(r"\d", text or ""))
    return digits(a) == digits(b)


def values_agree(field_name: str, a: dict, b: dict) -> bool:
    """Do two files give the same value for this field?"""
    if field_name == "interim_target":
        return (
            a["target_year"] == b["target_year"]
            and a["base_year"] == b["base_year"]
            and numbers_close(a["reduction_pct"], b["reduction_pct"], "reduction_pct")
            and same_scopes(a["scopes_covered"], b["scopes_covered"])
            and a["target_type"] == b["target_type"]
        )
    return numbers_close(a["value"], b["value"], field_name)


def where(result: dict, field: dict) -> str:
    """E.g. 'Annual_Report.pdf p.114'"""
    return f"{result['source_file']} p.{field['page']}"


def empty_field(field_name: str, note: str | None, conflict: bool = False) -> dict:
    field = {"value": None}
    if field_name == "interim_target":
        field = {part: None for part in INTERIM_TARGET_PARTS}
    field.update({
        "source_file": None, "page": None, "quote": None, "quote_check": "no quote",
        "conflict": conflict, "note": note, "candidates": [],
    })
    return field


# ---------------------------------------------------------------------------
# Combining one field across a company's files
# ---------------------------------------------------------------------------

def combine_field(field_name: str, results: list[dict], company_year: int | None) -> dict:
    same_year, notes = [], []

    for result in results:
        field = result["fields"].get(field_name)
        if field is None:
            continue  # this report was read before the field was added to fields.py
        file_year = result["fields"]["reporting_year"]["value"]
        if not has_value(field_name, field):
            if field["note"]:
                notes.append(f"[{result['source_file']}] {field['note']}")
        elif file_year is not None and company_year is not None and file_year != company_year:
            notes.append(
                f"Not compared, {result['source_file']} covers {file_year}: "
                f"{display_value(field_name, field)} on p.{field['page']}"
            )
        else:
            same_year.append((result, field))

    # Nobody states the value: keep every file's note (they explain what WAS found)
    if not same_year:
        return empty_field(field_name, " | ".join(notes) or None)

    # Best evidence first
    same_year.sort(key=lambda pair: QUOTE_CHECK_RANK.get(pair[1]["quote_check"], 2))

    all_agree = all(
        values_agree(field_name, first[1], second[1])
        for i, first in enumerate(same_year)
        for second in same_year[i + 1:]
    )

    if not all_agree:
        listing = "; ".join(
            f"{display_value(field_name, field)} in {where(result, field)}"
            for result, field in same_year
        )
        other_year_notes = [n for n in notes if n.startswith("Not compared")]
        combined = empty_field(
            field_name, " | ".join([f"CONFLICT between reports: {listing}", *other_year_notes]), conflict=True
        )
        combined["candidates"] = [
            {**field, "source_file": result["source_file"]} for result, field in same_year
        ]
        return combined

    # Everyone agrees: keep the best-evidenced value and record its source.
    # Notes from files that DIDN'T state the value are dropped here, because
    # they only explain an absence that no longer matters.
    best_result, best_field = same_year[0]
    note_parts = [best_field["note"]] if best_field["note"] else []
    for result, field in same_year[1:]:
        note_parts.append(f"Also stated in {where(result, field)}: {display_value(field_name, field)}")
    note_parts += [n for n in notes if n.startswith("Not compared")]

    return {
        **best_field,
        "source_file": best_result["source_file"],
        "conflict": False,
        "note": " | ".join(note_parts) or None,
        "candidates": [],
    }


def combine_descriptive_field(field_name: str, results: list[dict], company_year: int | None) -> dict:
    """Company name and reporting year: take them from the best file, never flag."""
    usable = [r for r in results if r["fields"][field_name]["value"] is not None]
    if field_name == "reporting_year":
        usable = [r for r in usable if r["fields"][field_name]["value"] == company_year]
    if not usable:
        return empty_field(field_name, None)

    usable.sort(key=lambda r: QUOTE_CHECK_RANK.get(r["fields"][field_name]["quote_check"], 2))
    best = usable[0]
    combined = {**best["fields"][field_name], "source_file": best["source_file"], "conflict": False, "candidates": []}

    if field_name == "reporting_year":
        years = {r["source_file"]: r["fields"]["reporting_year"]["value"] for r in results}
        if len(set(years.values())) > 1:
            listing = ", ".join(f"{name}: {year}" for name, year in years.items())
            combined["note"] = f"Reports cover different years ({listing}). Latest year used."
    return combined


def combine_company(company: str, results: list[dict]) -> dict:
    """Merge all of one company's per-PDF results into a single record."""
    years = [r["fields"]["reporting_year"]["value"] for r in results]
    known_years = [year for year in years if year is not None]
    company_year = max(known_years) if known_years else None

    # Every field in fields.py, in its order there. A field added after a
    # report was read starts empty, so a hand check can still fill it in.
    fields = {}
    for field_name in ReportExtraction.model_fields:
        if field_name in DESCRIPTIVE_FIELDS:
            fields[field_name] = combine_descriptive_field(field_name, results, company_year)
        else:
            fields[field_name] = combine_field(field_name, results, company_year)

    # Values decided by a person (data/hand_checks.csv) replace the AI's
    apply_hand_checks(company, fields)

    return {
        "company": company,
        "files": [r["source_file"] for r in results],
        "models": sorted({r["model"] for r in results}),
        "cost_usd": round(sum(r["cost_usd"] for r in results), 4),
        "extracted_at": max(r["extracted_at"] for r in results),
        "fields": fields,
    }


# ---------------------------------------------------------------------------
# Output: terminal summary and CSV files
# ---------------------------------------------------------------------------

def print_company_summary(combined: dict) -> None:
    print(f"\n  {combined['company']}: {len(combined['files'])} report(s), total ${combined['cost_usd']:.2f}")
    for field_name, field in combined["fields"].items():
        if field["conflict"]:
            print(f"    {field_name:32} {'** CONFLICT - see note **':45} ")
            continue
        value = display_value(field_name, field)
        source = f"{field['source_file']} p.{field['page']}" if field["page"] else ""
        print(f"    {field_name:32} {str(value):30.30} {source:35.35} {field['quote_check']}")


def wide_row(combined: dict) -> dict:
    """One row per company: value + evidence columns for every field."""
    row = {"company": combined["company"], "files": "; ".join(combined["files"])}
    for field_name, field in combined["fields"].items():
        if field_name == "interim_target":
            for part in INTERIM_TARGET_PARTS:
                row[f"interim_{part}"] = field[part]
        else:
            row[field_name] = field["value"]
        for evidence in ["source_file", "page", "quote", "quote_check", "conflict", "note"]:
            row[f"{field_name}_{evidence}"] = field[evidence]
    row.update({
        "models": "; ".join(combined["models"]),
        "cost_usd": combined["cost_usd"],
        "extracted_at": combined["extracted_at"],
    })
    return row


def review_rows(combined: dict) -> list[dict]:
    """
    One row per value, easier to check by hand from top to bottom.
    A conflict gets one row per report, so you can compare the figures.
    """
    rows = []
    for field_name, field in combined["fields"].items():
        if field["conflict"]:
            entries = [("CONFLICT", candidate) for candidate in field["candidates"]]
        elif field.get("hand_checked"):
            entries = [("checked by hand", field)]
        else:
            entries = [("found" if has_value(field_name, field) else "not found", field)]
        for status, entry in entries:
            rows.append({
                "company": combined["company"],
                "field": field_name,
                "status": status,
                "value": display_value(field_name, entry),
                "source_file": entry["source_file"],
                "page": entry["page"],
                "quote_check": entry["quote_check"],
                "quote": entry["quote"],
                "note": entry["note"],
            })
    return rows


def rebuild_csvs() -> list[dict]:
    """Combine every saved result into the two CSV files (costs nothing)."""
    companies = load_results()
    if not companies:
        print("No saved results yet, so no CSV written.")
        return []
    combined = [combine_company(company, results) for company, results in companies.items()]

    wide = pd.DataFrame([wide_row(c) for c in combined])
    review = pd.DataFrame([row for c in combined for row in review_rows(c)])

    # Pandas turns whole numbers into decimals (2030 -> 2030.0) when a column
    # has gaps. "Int64" keeps them as whole numbers that are allowed to be empty.
    whole_number_columns = [col for col in wide.columns if col.endswith(("_page", "_year"))]
    wide[whole_number_columns] = wide[whole_number_columns].astype("Int64")
    review["page"] = review["page"].astype("Int64")

    config.PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    wide.to_csv(config.EXTRACTED_CSV, index=False)
    review.to_csv(config.REVIEW_CSV, index=False)

    conflicts = int(sum(field["conflict"] for c in combined for field in c["fields"].values()))
    print(f"\nSaved {len(combined)} compan{'y' if len(combined) == 1 else 'ies'} "
          f"({conflicts} conflict{'s' if conflicts != 1 else ''} to check) to:")
    print(f"  {config.EXTRACTED_CSV.relative_to(config.PROJECT_ROOT)}  (one row per company)")
    print(f"  {config.REVIEW_CSV.relative_to(config.PROJECT_ROOT)}  (one row per value, for checking)")
    return combined
