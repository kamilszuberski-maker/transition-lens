"""
Values decided by a person, which replace what the AI extracted.

Some values need a judgement the AI can't make reliably, for example when a
company has one net-zero year for Scopes 1 and 2 and a later one for Scope 3.
Each decision is one row in data/hand_checks.csv (it opens in Excel), with:

  company, field     which value it replaces, e.g. "eon", "net_zero_target_year"
  value              the decided value (for interim_target, fill in the five
                     target_... columns instead)
  source_file, page  where the evidence is
  quote              the exact words from that page
  reason             why the decision was made, in plain English
  checked_on         the date of the decision

The quote is checked against the PDF page in the same way as the AI's quotes,
so a hand check can be verified like everything else. combine.py applies the
hand checks after combining each company's reports, so they appear in the CSV
files and on the website, marked as checked by hand.
"""

import csv
from functools import lru_cache

from pypdf import PdfReader

from src import config
from src.scoring.verify import match_quality

INTERIM_PARTS = ["target_year", "reduction_pct", "base_year", "scopes_covered", "target_type"]


def to_number(text: str) -> float | int | None:
    """'2030' -> 2030, '71.1' -> 71.1, '' -> None"""
    text = text.strip().replace(",", "")
    if not text:
        return None
    number = float(text)
    return int(number) if number.is_integer() else number


def parse_value(field_name: str, text: str):
    """Turn the text in the CSV into the right kind of value for the field."""
    text = text.strip()
    if not text:
        return None
    if field_name == "sbti_validated":
        return text.lower() in ("true", "yes")
    if field_name == "company_name":
        return text
    number = to_number(text)
    if field_name.endswith("_year"):
        return int(number)
    return float(number)


def load_hand_checks() -> dict[tuple[str, str], dict]:
    """Read data/hand_checks.csv, keyed by (company, field). {} if there's no file."""
    if not config.HAND_CHECKS_CSV.exists():
        return {}
    with open(config.HAND_CHECKS_CSV, newline="", encoding="utf-8") as file:
        return {(row["company"].strip(), row["field"].strip()): row for row in csv.DictReader(file)}


@lru_cache(maxsize=None)
def page_text(company: str, file_name: str, page: int) -> str | None:
    """Text of one page of a report, or None if the PDF isn't on this computer."""
    path = config.REPORTS_DIR / company / file_name
    if not path.exists():
        return None
    try:
        return PdfReader(path).pages[page - 1].extract_text() or ""
    except Exception:
        return None


def check_hand_quote(company: str, row: dict) -> str:
    """Same results as the AI's quote check: 'exact', 'close' or 'not found'."""
    quote, page = row["quote"].strip(), to_number(row["page"])
    if not quote or not page:
        return "no quote"
    text = page_text(company, row["source_file"].strip(), int(page))
    if text is None:
        return "not checked"  # the PDF isn't available
    result = match_quality(quote, text)
    return "not found" if result == "none" else result


def ai_answer(field_name: str, field: dict) -> str:
    """A short description of what the AI said, kept for transparency."""
    if field["conflict"]:
        return "different values in different reports (" + "; ".join(
            f"{c['value'] if field_name != 'interim_target' else c['reduction_pct']} on p.{c['page']} "
            f"of {c['source_file']}" for c in field["candidates"]) + ")"
    if field_name == "interim_target":
        if field["target_year"] is None:
            return "no value"
        parts = [f"-{field['reduction_pct']:g}%" if field["reduction_pct"] is not None else "no %",
                 f"by {field['target_year']}"]
        if field["base_year"]:
            parts.append(f"vs {field['base_year']}")
        if field["scopes_covered"]:
            parts.append(f"Scopes {field['scopes_covered']}")
        if field["target_type"]:
            parts.append(field["target_type"])
        return " ".join(parts) + (f", p.{field['page']} of {field['source_file']}" if field["page"] else "")
    if field["value"] is None:
        return "no value"
    return f"{field['value']}, p.{field['page']} of {field['source_file']}"


def apply_hand_checks(company: str, fields: dict) -> None:
    """Replace AI values with hand-checked ones, in place."""
    for (checked_company, field_name), row in load_hand_checks().items():
        if checked_company != company or field_name not in fields:
            continue
        before = fields[field_name]
        checked = {
            "page": int(to_number(row["page"])) if row["page"].strip() else None,
            "quote": row["quote"].strip() or None,
            "source_file": row["source_file"].strip() or None,
            "quote_check": check_hand_quote(company, row),
            "conflict": False,
            "candidates": [],
            "hand_checked": True,
            "reason": row["reason"].strip(),
            "checked_on": row.get("checked_on", "").strip() or None,
            "ai_answer": ai_answer(field_name, before),
        }
        checked["note"] = f"Checked by hand: {checked['reason']} (The AI's answer was: {checked['ai_answer']}.)"
        if field_name == "interim_target":
            for part in INTERIM_PARTS:
                text = row.get(part, "").strip()
                if part in ("scopes_covered", "target_type"):
                    checked[part] = text or None
                else:
                    checked[part] = to_number(text) if text else None
        else:
            checked["value"] = parse_value(field_name, row["value"])
        fields[field_name] = checked
