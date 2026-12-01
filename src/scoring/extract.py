"""
Module 1, part 1: extract ESG data points from sustainability report PDFs.

Run these from the project folder, with the virtual environment active:

    python -m src.scoring.extract --estimate        # cost estimate only (free)
    python -m src.scoring.extract --company rwe     # extract one company
    python -m src.scoring.extract --all             # extract every report
    python -m src.scoring.extract --rebuild-csv     # rebuild the CSVs (free)

"--company rwe" picks every PDF in reports/ whose file name contains "rwe"
(upper/lower case doesn't matter).

Before sending anything to Claude, the script shows the estimated cost and
asks you to type "yes". Results are saved in data/raw/claude_extractions/,
and a report that already has saved results is skipped, so you never pay
twice. Add --force to redo one anyway.
"""

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import anthropic
import pandas as pd
from dotenv import load_dotenv

from src import config
from src.scoring.fields import SYSTEM_PROMPT, ReportExtraction, build_instructions
from src.scoring.pdf_pages import build_page_documents, read_page_texts, select_relevant_pages
from src.scoring.verify import check_quote

# If Opus ever declines a request (very unlikely for ESG reports), this beta
# feature lets the API automatically finish it with a suitable backup model.
# The model that actually answered is recorded in the results.
FALLBACK_BETA = "server-side-fallback-2026-07-01"

# The API rejects requests larger than 32 MB. Stay safely below that.
MAX_REQUEST_MEGABYTES = 28

INTERIM_TARGET_PARTS = ["target_year", "reduction_pct", "base_year", "scopes_covered", "target_type"]


class ExtractionError(Exception):
    """Something went wrong with one report; we skip it and carry on."""


# ---------------------------------------------------------------------------
# Setup helpers
# ---------------------------------------------------------------------------

def make_client() -> anthropic.Anthropic:
    """Load the API key from .env and create the Claude client."""
    load_dotenv(config.PROJECT_ROOT / ".env")
    if not os.getenv("ANTHROPIC_API_KEY"):
        sys.exit(
            "No API key found. Copy .env.example to a new file called .env and "
            "paste your key after ANTHROPIC_API_KEY="
        )
    return anthropic.Anthropic()


def find_reports(company_filter: str | None) -> list[Path]:
    """All PDFs in reports/, optionally only those whose name contains the filter."""
    pdfs = sorted(config.REPORTS_DIR.glob("*.pdf"))
    if company_filter:
        pdfs = [pdf for pdf in pdfs if company_filter.lower() in pdf.name.lower()]
    return pdfs


def saved_result_path(pdf_path: Path) -> Path:
    """Where the result for this report is (or will be) saved."""
    return config.EXTRACTIONS_DIR / f"{pdf_path.stem}.json"


def cost_usd(input_tokens: int, output_tokens: int) -> float:
    """Convert token counts into US dollars using the prices in config.py."""
    return (
        input_tokens * config.PRICE_PER_MILLION_INPUT_TOKENS
        + output_tokens * config.PRICE_PER_MILLION_OUTPUT_TOKENS
    ) / 1_000_000


# ---------------------------------------------------------------------------
# Building the request for one report
# ---------------------------------------------------------------------------

def prepare_request(pdf_path: Path) -> tuple[list[str], list[int], list[dict]]:
    """
    Read the report, pick the relevant pages and build the message for Claude.

    Returns (text of every page, chosen page numbers, messages for the API).
    """
    page_texts = read_page_texts(pdf_path)

    # Scanned PDFs are just pictures, so there is no text to search.
    if sum(len(text) for text in page_texts) < 100 * len(page_texts):
        print(
            f"  WARNING: {pdf_path.name} contains very little text (scanned?). "
            "Keyword search may miss the relevant pages."
        )

    pages = select_relevant_pages(page_texts)
    documents = build_page_documents(pdf_path, pages)

    size_mb = sum(len(doc["source"]["data"]) for doc in documents) / 1_000_000
    if size_mb > MAX_REQUEST_MEGABYTES:
        raise ExtractionError(
            f"The selected pages are {size_mb:.0f} MB, above the API limit. "
            "Lower PAGES_PER_TOPIC in src/config.py and try again."
        )

    messages = [{
        "role": "user",
        "content": [*documents, {"type": "text", "text": build_instructions(pdf_path.name)}],
    }]
    return page_texts, pages, messages


# ---------------------------------------------------------------------------
# Estimating cost (free: token counting doesn't cost anything)
# ---------------------------------------------------------------------------

def estimate_cost(client: anthropic.Anthropic, pdf_path: Path) -> float:
    """Count the exact input tokens for one report and estimate its cost."""
    page_texts, pages, messages = prepare_request(pdf_path)
    count = client.messages.count_tokens(
        model=config.MODEL,
        system=SYSTEM_PROMPT,
        messages=messages,
        output_format=ReportExtraction,
    )
    estimate = cost_usd(count.input_tokens, config.ESTIMATED_OUTPUT_TOKENS_PER_REPORT)
    print(
        f"  {pdf_path.name}: {len(pages)} of {len(page_texts)} pages selected, "
        f"{count.input_tokens:,} input tokens -> about ${estimate:.2f}"
    )
    return estimate


def estimate_all(client: anthropic.Anthropic, pdf_paths: list[Path]) -> float:
    print(f"\nEstimated cost ({config.MODEL}):")
    total = 0.0
    for pdf_path in pdf_paths:
        total += estimate_cost(client, pdf_path)
    print(
        f"  TOTAL: about ${total:.2f} "
        f"(assumes ~{config.ESTIMATED_OUTPUT_TOKENS_PER_REPORT:,} output tokens per report; "
        "the real figure is usually lower)"
    )
    return total


# ---------------------------------------------------------------------------
# Extracting one report
# ---------------------------------------------------------------------------

def extract_report(client: anthropic.Anthropic, pdf_path: Path) -> dict:
    """Send one report's relevant pages to Claude and save the checked result."""
    page_texts, pages, messages = prepare_request(pdf_path)
    print(f"  Sending {len(pages)} pages: {pages}")

    response = client.beta.messages.parse(
        model=config.MODEL,
        max_tokens=config.MAX_OUTPUT_TOKENS,
        system=SYSTEM_PROMPT,
        messages=messages,
        output_format=ReportExtraction,  # guarantees JSON in our exact shape
        output_config={"effort": config.EFFORT},
        betas=[FALLBACK_BETA],
        fallbacks="default",
    )

    if response.stop_reason == "refusal":
        raise ExtractionError("Claude declined this request (stop_reason = refusal).")
    if response.stop_reason == "max_tokens":
        raise ExtractionError("Answer was cut off. Raise MAX_OUTPUT_TOKENS in src/config.py.")
    if response.parsed_output is None:
        raise ExtractionError(f"No usable answer (stop_reason = {response.stop_reason}).")

    # Convert to plain Python dictionaries, then run the automatic quote check
    fields = response.parsed_output.model_dump()
    for field in fields.values():
        field["quote_check"] = check_quote(field["quote"], field["page"], page_texts)

    usage = response.usage
    result = {
        "source_file": pdf_path.name,
        "extracted_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "model": response.model,
        "effort": config.EFFORT,
        "pages_sent": pages,
        "input_tokens": usage.input_tokens,
        "output_tokens": usage.output_tokens,
        "cost_usd": round(cost_usd(usage.input_tokens, usage.output_tokens), 4),
        "request_id": response._request_id,
        "fields": fields,
    }

    config.EXTRACTIONS_DIR.mkdir(parents=True, exist_ok=True)
    saved_result_path(pdf_path).write_text(json.dumps(result, indent=2, ensure_ascii=False))
    return result


# ---------------------------------------------------------------------------
# Displaying and saving results
# ---------------------------------------------------------------------------

def describe_interim_target(target: dict) -> str | None:
    """Turn the interim target parts into one readable line."""
    if target["reduction_pct"] is None and target["target_year"] is None:
        return None
    return (
        f"-{target['reduction_pct']}% by {target['target_year']} vs {target['base_year']} "
        f"(scopes {target['scopes_covered']}, {target['target_type']})"
    )


def display_value(field_name: str, field: dict):
    if field_name == "interim_target":
        return describe_interim_target(field)
    return field["value"]


def print_summary(result: dict) -> None:
    print(f"  Done: ${result['cost_usd']:.2f} "
          f"({result['input_tokens']:,} in / {result['output_tokens']:,} out tokens, {result['model']})")
    for field_name, field in result["fields"].items():
        value = display_value(field_name, field)
        page = f"p.{field['page']}" if field["page"] else ""
        print(f"    {field_name:32} {str(value):45.45} {page:7} {field['quote_check']}")


def wide_row(result: dict) -> dict:
    """One row per company: value + evidence columns for every field."""
    row = {"source_file": result["source_file"]}
    for field_name, field in result["fields"].items():
        if field_name == "interim_target":
            for part in INTERIM_TARGET_PARTS:
                row[f"interim_{part}"] = field[part]
        else:
            row[field_name] = field["value"]
        for evidence in ["page", "quote", "quote_check", "note"]:
            row[f"{field_name}_{evidence}"] = field[evidence]
    row.update({
        "model": result["model"],
        "cost_usd": result["cost_usd"],
        "extracted_at": result["extracted_at"],
    })
    return row


def review_rows(result: dict) -> list[dict]:
    """One row per value: easier to check by hand, top to bottom."""
    company = result["fields"]["company_name"]["value"] or result["source_file"]
    return [
        {
            "company": company,
            "field": field_name,
            "value": display_value(field_name, field),
            "page": field["page"],
            "quote_check": field["quote_check"],
            "quote": field["quote"],
            "note": field["note"],
            "source_file": result["source_file"],
        }
        for field_name, field in result["fields"].items()
    ]


def rebuild_csvs() -> None:
    """Combine every saved result into the two CSV files (costs nothing)."""
    result_files = sorted(config.EXTRACTIONS_DIR.glob("*.json"))
    if not result_files:
        print("No saved results yet, so no CSV written.")
        return
    results = [json.loads(path.read_text()) for path in result_files]

    wide = pd.DataFrame([wide_row(r) for r in results])
    review = pd.DataFrame([row for r in results for row in review_rows(r)])

    # Pandas turns whole numbers into decimals (2030 -> 2030.0) when a column
    # has gaps. "Int64" keeps them as whole numbers that are allowed to be empty.
    whole_number_columns = [col for col in wide.columns if col.endswith(("_page", "_year"))]
    wide[whole_number_columns] = wide[whole_number_columns].astype("Int64")
    review["page"] = review["page"].astype("Int64")

    config.PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    wide.to_csv(config.EXTRACTED_CSV, index=False)
    review.to_csv(config.REVIEW_CSV, index=False)
    print(f"\nSaved {len(results)} report(s) to:")
    print(f"  {config.EXTRACTED_CSV.relative_to(config.PROJECT_ROOT)}  (one row per company)")
    print(f"  {config.REVIEW_CSV.relative_to(config.PROJECT_ROOT)}  (one row per value, for checking)")


# ---------------------------------------------------------------------------
# Command line
# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(description="Extract ESG data from report PDFs with Claude.")
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--estimate", action="store_true", help="show estimated cost only (free)")
    action.add_argument("--company", metavar="NAME", help="extract reports whose file name contains NAME")
    action.add_argument("--all", action="store_true", help="extract every report in reports/")
    action.add_argument("--rebuild-csv", action="store_true", help="rebuild the CSVs from saved results")
    parser.add_argument("--force", action="store_true", help="redo reports that already have results")
    parser.add_argument("--yes", action="store_true", help="skip the 'are you sure?' question")
    args = parser.parse_args()

    if args.rebuild_csv:
        rebuild_csvs()
        return

    reports = find_reports(args.company)
    if not reports:
        where = f" matching '{args.company}'" if args.company else ""
        sys.exit(f"No PDF files{where} found in {config.REPORTS_DIR}")

    client = make_client()
    try:
        run(client, reports, args)
    except anthropic.AuthenticationError:
        sys.exit("Your API key was rejected. Check the key in your .env file.")


def run(client: anthropic.Anthropic, reports: list[Path], args: argparse.Namespace) -> None:
    """Estimate, ask for confirmation, then extract each report."""
    if args.estimate:
        estimate_all(client, reports)
        return

    # Skip reports we've already paid for, unless --force
    to_run = [pdf for pdf in reports if args.force or not saved_result_path(pdf).exists()]
    for pdf in reports:
        if pdf not in to_run:
            print(f"Skipping {pdf.name}: already extracted (use --force to redo it)")
    if not to_run:
        rebuild_csvs()
        return

    # Always show the estimate and ask before spending money
    total_estimate = estimate_all(client, to_run)
    if not args.yes:
        answer = input(f"\nExtract {len(to_run)} report(s) for about ${total_estimate:.2f}? Type 'yes' to go ahead: ")
        if answer.strip().lower() != "yes":
            print("Cancelled. Nothing was sent to Claude.")
            return

    total_cost = 0.0
    for pdf in to_run:
        print(f"\nExtracting {pdf.name} ...")
        try:
            result = extract_report(client, pdf)
        except anthropic.AuthenticationError:
            raise  # a wrong key affects every report, so stop completely
        except (ExtractionError, anthropic.APIError) as error:
            print(f"  FAILED: {error}  (skipping this report)")
            continue
        print_summary(result)
        total_cost += result["cost_usd"]

    print(f"\nActual cost of this run: ${total_cost:.2f}")
    rebuild_csvs()


if __name__ == "__main__":
    main()
