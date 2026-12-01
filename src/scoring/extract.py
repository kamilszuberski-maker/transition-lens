"""
Module 1, part 1: extract ESG data points from sustainability report PDFs.

Reports are organised one folder per company, e.g.

    reports/eon/Integrated_Annual_Report_2025.pdf
    reports/eon/Sustainability_Factbook_2025.pdf
    reports/rwe/Annual_Report_2025.pdf

(A PDF placed directly in reports/ also works: it counts as a company with
one report.)

Run these from the project folder, with the virtual environment active:

    python -m src.scoring.extract --estimate        # cost estimate only (free)
    python -m src.scoring.extract --company eon     # extract one company
    python -m src.scoring.extract --all             # extract every company
    python -m src.scoring.extract --rebuild-csv     # rebuild the CSVs (free)

"--company eon" picks every company whose folder name contains "eon".

Each PDF is extracted separately; combine.py then merges a company's PDFs
and flags conflicts. Before sending anything to Claude, the script shows the
estimated cost and asks you to type "yes". Every PDF's result is saved in
data/raw/claude_extractions/<company>/, and a PDF that already has a saved
result is skipped, so you never pay twice. Add --force to redo it anyway.
"""

import argparse
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import anthropic
from dotenv import load_dotenv

from src import config
from src.scoring.combine import (
    combine_company,
    has_value,
    load_results,
    print_company_summary,
    rebuild_csvs,
)
from src.scoring.fields import SYSTEM_PROMPT, ReportExtraction, build_instructions
from src.scoring.pdf_pages import build_selected_pages_document, read_page_texts, select_relevant_pages
from src.scoring.verify import check_quote

# If Opus ever declines a request (very unlikely for ESG reports), this beta
# feature lets the API automatically finish it with a suitable backup model.
# The model that actually answered is recorded in the results.
FALLBACK_BETA = "server-side-fallback-2026-07-01"

# The API rejects requests larger than 32 MB. Stay safely below that.
MAX_REQUEST_MEGABYTES = 28


class ExtractionError(Exception):
    """Something went wrong with one PDF; we skip it and carry on."""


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


def is_pdf(path: Path) -> bool:
    return path.is_file() and path.suffix.lower() == ".pdf"  # .pdf or .PDF


def find_companies(company_filter: str | None) -> dict[str, list[Path]]:
    """
    Find every company and its PDFs: {"eon": [pdf, pdf, ...], "rwe": [pdf]}.
    Optionally keep only companies whose folder name contains the filter.
    """
    companies: dict[str, list[Path]] = {}
    if not config.REPORTS_DIR.exists():
        return companies

    for item in sorted(config.REPORTS_DIR.iterdir()):
        if item.is_dir():
            pdfs = sorted(path for path in item.iterdir() if is_pdf(path))
            if pdfs:
                companies[item.name] = pdfs
        elif is_pdf(item):
            companies.setdefault(item.stem, [item])  # a loose PDF = one-report company

    if company_filter:
        companies = {name: pdfs for name, pdfs in companies.items() if company_filter.lower() in name.lower()}
    return companies


def saved_result_path(company: str, pdf_path: Path) -> Path:
    """Where the result for this PDF is (or will be) saved."""
    return config.EXTRACTIONS_DIR / company / f"{pdf_path.stem}.json"


def cost_usd(input_tokens: int, output_tokens: int) -> float:
    """Convert token counts into US dollars using the prices in config.py."""
    return (
        input_tokens * config.PRICE_PER_MILLION_INPUT_TOKENS
        + output_tokens * config.PRICE_PER_MILLION_OUTPUT_TOKENS
    ) / 1_000_000


# ---------------------------------------------------------------------------
# Building the request for one PDF
# ---------------------------------------------------------------------------

def prepare_request(pdf_path: Path) -> tuple[list[str], list[int], list[dict]]:
    """
    Read the PDF, pick the relevant pages and build the message for Claude.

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
    document = build_selected_pages_document(pdf_path, pages)

    size_mb = len(document["source"]["data"]) / 1_000_000
    if size_mb > MAX_REQUEST_MEGABYTES:
        raise ExtractionError(
            f"The selected pages are {size_mb:.0f} MB, above the API limit. "
            "Lower PAGES_PER_TOPIC in src/config.py and try again."
        )

    messages = [{
        "role": "user",
        "content": [document, {"type": "text", "text": build_instructions(pdf_path.name, len(pages))}],
    }]
    return page_texts, pages, messages


def original_page(position: int | None, pages: list[int]) -> int | None:
    """
    Claude cites pages by their position in the PDF we sent (1, 2, 3...).
    Translate that back to the page number in the full report, e.g. with
    pages = [1, 75, 130], position 2 -> page 75.
    """
    if position is None or not 1 <= position <= len(pages):
        return None  # missing or impossible: the quote check will search every page
    return pages[position - 1]


def translate_page_mentions(note: str | None, pages: list[int]) -> str | None:
    """Rewrite 'attachment page 2' inside a note as the real page, e.g. 'p.75'."""
    if not note:
        return note

    def replace(match: re.Match) -> str:
        page = original_page(int(match.group(1)), pages)
        return f"p.{page}" if page else match.group(0)

    return re.sub(r"attachment page (\d+)", replace, note, flags=re.IGNORECASE)


# ---------------------------------------------------------------------------
# Estimating cost (free: token counting doesn't cost anything)
# ---------------------------------------------------------------------------

def estimate_cost(client: anthropic.Anthropic, pdf_path: Path) -> float:
    """Count the exact input tokens for one PDF and estimate its cost."""
    page_texts, pages, messages = prepare_request(pdf_path)
    count = client.messages.count_tokens(
        model=config.MODEL,
        system=SYSTEM_PROMPT,
        messages=messages,
        output_format=ReportExtraction,
    )
    estimate = cost_usd(count.input_tokens, config.ESTIMATED_OUTPUT_TOKENS_PER_REPORT)
    print(
        f"    {pdf_path.name}: {len(pages)} of {len(page_texts)} pages selected, "
        f"{count.input_tokens:,} input tokens -> about ${estimate:.2f}"
    )
    return estimate


def estimate_all(client: anthropic.Anthropic, jobs: list[tuple[str, Path]]) -> float:
    print(f"\nEstimated cost ({config.MODEL}):")
    total = 0.0
    current_company = None
    for company, pdf_path in jobs:
        if company != current_company:
            print(f"  {company}")
            current_company = company
        total += estimate_cost(client, pdf_path)
    print(
        f"  TOTAL: about ${total:.2f} for {len(jobs)} PDF(s) "
        f"(assumes ~{config.ESTIMATED_OUTPUT_TOKENS_PER_REPORT:,} output tokens per PDF; "
        "the real figure is usually lower)"
    )
    return total


# ---------------------------------------------------------------------------
# Extracting one PDF
# ---------------------------------------------------------------------------

def extract_report(client: anthropic.Anthropic, company: str, pdf_path: Path) -> dict:
    """Send one PDF's relevant pages to Claude and save the checked result."""
    page_texts, pages, messages = prepare_request(pdf_path)
    print(f"  {pdf_path.name}: sending {len(pages)} pages {pages}")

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

    # Convert to plain Python dictionaries, translate page positions back to
    # the full report's page numbers, then run the automatic quote check
    fields = response.parsed_output.model_dump()
    for field in fields.values():
        field["page"] = original_page(field["page"], pages)
        field["note"] = translate_page_mentions(field["note"], pages)
        field["quote_check"] = check_quote(field["quote"], field["page"], page_texts)

    usage = response.usage
    result = {
        "company": company,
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

    save_path = saved_result_path(company, pdf_path)
    save_path.parent.mkdir(parents=True, exist_ok=True)
    save_path.write_text(json.dumps(result, indent=2, ensure_ascii=False))

    found = sum(has_value(name, field) for name, field in fields.items())
    print(f"    done: ${result['cost_usd']:.2f}, {found} of {len(fields)} fields found")
    return result


# ---------------------------------------------------------------------------
# Command line
# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(description="Extract ESG data from report PDFs with Claude.")
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--estimate", action="store_true", help="show estimated cost only (free)")
    action.add_argument("--company", metavar="NAME", help="extract companies whose folder name contains NAME")
    action.add_argument("--all", action="store_true", help="extract every company in reports/")
    action.add_argument("--rebuild-csv", action="store_true", help="rebuild the CSVs from saved results")
    parser.add_argument("--force", action="store_true", help="redo PDFs that already have results")
    parser.add_argument("--yes", action="store_true", help="skip the 'are you sure?' question")
    args = parser.parse_args()

    if args.rebuild_csv:
        rebuild_csvs()
        return

    companies = find_companies(args.company)
    if not companies:
        where = f" matching '{args.company}'" if args.company else ""
        sys.exit(
            f"No company reports{where} found. Put each company's PDFs in its own "
            f"folder inside {config.REPORTS_DIR}, e.g. reports/eon/report.pdf"
        )

    client = make_client()
    try:
        run(client, companies, args)
    except anthropic.AuthenticationError:
        sys.exit("Your API key was rejected. Check the key in your .env file.")


def run(client: anthropic.Anthropic, companies: dict[str, list[Path]], args: argparse.Namespace) -> None:
    """Estimate, ask for confirmation, then extract each PDF."""
    all_jobs = [(company, pdf) for company, pdfs in companies.items() for pdf in pdfs]

    if args.estimate:
        estimate_all(client, all_jobs)
        return

    # Skip PDFs we've already paid for, unless --force
    jobs = [(c, pdf) for c, pdf in all_jobs if args.force or not saved_result_path(c, pdf).exists()]
    for company, pdf in all_jobs:
        if (company, pdf) not in jobs:
            print(f"Skipping {company}/{pdf.name}: already extracted (use --force to redo it)")

    if jobs:
        # Always show the estimate and ask before spending money
        total_estimate = estimate_all(client, jobs)
        if not args.yes:
            answer = input(f"\nExtract {len(jobs)} PDF(s) for about ${total_estimate:.2f}? Type 'yes' to go ahead: ")
            if answer.strip().lower() != "yes":
                print("Cancelled. Nothing was sent to Claude.")
                return

        total_cost = 0.0
        for company, pdf in jobs:
            print(f"\nExtracting {company}/{pdf.name} ...")
            try:
                result = extract_report(client, company, pdf)
            except anthropic.AuthenticationError:
                raise  # a wrong key affects every PDF, so stop completely
            except (ExtractionError, anthropic.APIError) as error:
                print(f"    FAILED: {error}  (skipping this PDF)")
                continue
            total_cost += result["cost_usd"]
        print(f"\nActual cost of this run: ${total_cost:.2f}")

    # Show the combined result for each company we just worked on
    saved = load_results()
    for company in companies:
        if company in saved:
            print_company_summary(combine_company(company, saved[company]))

    rebuild_csvs()


if __name__ == "__main__":
    main()
