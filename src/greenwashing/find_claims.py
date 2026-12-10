"""
Module 2, stage 1: find each company's climate claims and check them against
its own figures.

Run these from the project folder, with the virtual environment active:

    python -m src.greenwashing.find_claims --estimate        # cost estimate only (free)
    python -m src.greenwashing.find_claims --company eon     # one company
    python -m src.greenwashing.find_claims --all             # every company

For each company, ALL its reports go to Claude in one request, so a claim
made in one report can be checked against figures in another (e.g. E.ON's
annual report against its Sustainability Factbook). Claude picks up to
config.MAX_CLAIMS_PER_COMPANY claims, sorts each one (see claims.py), and
gives the page and exact words for the claim and for the evidence. This
script then checks every quote against the PDF page, the same way Module 1
does.

Before sending anything, the script shows the estimated cost and asks you to
type "yes". Each company's result is saved in data/raw/claim_extractions/,
and a company that already has a saved result is skipped, so you never pay
twice (add --force to redo it anyway). At the end it runs credibility.py,
which applies your reviews and writes the CSV files (free).
"""

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import anthropic

from src import config
from src.greenwashing.claims import SYSTEM_PROMPT, ClaimsResult, build_instructions
from src.greenwashing.credibility import rebuild_outputs
from src.greenwashing.pages import select_claim_pages
from src.scoring.extract import (
    FALLBACK_BETA,
    MAX_REQUEST_MEGABYTES,
    cost_usd,
    find_companies,
    make_client,
    original_page,
)
from src.scoring.pdf_pages import build_selected_pages_document, read_page_texts
from src.scoring.verify import check_quote


class ClaimsError(Exception):
    """Something went wrong with one company; we skip it and carry on."""


def saved_result_path(company: str) -> Path:
    return config.CLAIM_EXTRACTIONS_DIR / f"{company}.json"


def company_label(company: str) -> str:
    """The company's name as Module 1 found it (e.g. 'RWE AG'), else its folder name."""
    for path in sorted((config.EXTRACTIONS_DIR / company).glob("*.json")):
        name = json.loads(path.read_text())["fields"]["company_name"]["value"]
        if name:
            return name
    return company


# ---------------------------------------------------------------------------
# Building the request for one company
# ---------------------------------------------------------------------------

def prepare_request(company: str, pdfs: list[Path]) -> tuple[list[dict], list[dict]]:
    """
    Read the company's PDFs, pick the pages and build the message for Claude.

    Returns (one entry per report with its file name, page texts and chosen
    pages; the messages for the API).
    """
    reports, documents = [], []
    for number, pdf_path in enumerate(pdfs, start=1):
        page_texts = read_page_texts(pdf_path)
        chosen = select_claim_pages(company, pdf_path, page_texts)
        document = build_selected_pages_document(pdf_path, chosen["all"])
        document["title"] = f"PDF {number}: {pdf_path.name}"
        documents.append(document)
        reports.append({"file": pdf_path.name, "page_texts": page_texts, "pages": chosen["all"], "chosen": chosen})

    size_mb = sum(len(document["source"]["data"]) for document in documents) / 1_000_000
    if size_mb > MAX_REQUEST_MEGABYTES:
        raise ClaimsError(
            f"The selected pages are {size_mb:.0f} MB, above the API limit. "
            "Lower CLAIM_PAGES_PER_REPORT in src/config.py and try again."
        )

    instructions = build_instructions(company_label(company), reports)
    messages = [{"role": "user", "content": [*documents, {"type": "text", "text": instructions}]}]
    return reports, messages


def describe_pages(reports: list[dict]) -> str:
    return "; ".join(
        f"{report['file']}: {len(report['pages'])} pages "
        f"({len(report['chosen']['headline'])} headline, {len(report['chosen']['data'])} data)"
        for report in reports
    )


# ---------------------------------------------------------------------------
# Estimating cost (free: token counting doesn't cost anything)
# ---------------------------------------------------------------------------

def estimate_cost(client: anthropic.Anthropic, company: str, pdfs: list[Path]) -> float:
    reports, messages = prepare_request(company, pdfs)
    count = client.messages.count_tokens(
        model=config.MODEL,
        system=SYSTEM_PROMPT,
        messages=messages,
        output_format=ClaimsResult,
    )
    estimate = cost_usd(count.input_tokens, config.ESTIMATED_OUTPUT_TOKENS_PER_COMPANY)
    print(f"  {company}: {describe_pages(reports)}")
    print(f"    {count.input_tokens:,} input tokens -> about ${estimate:.2f}")
    return estimate


def estimate_all(client: anthropic.Anthropic, companies: dict[str, list[Path]]) -> float:
    print(f"\nEstimated cost ({config.MODEL}, effort '{config.CLAIMS_EFFORT}'):")
    total = sum(estimate_cost(client, company, pdfs) for company, pdfs in companies.items())
    print(
        f"  TOTAL: about ${total:.2f} for {len(companies)} compan{'y' if len(companies) == 1 else 'ies'} "
        f"(assumes ~{config.ESTIMATED_OUTPUT_TOKENS_PER_COMPANY:,} output tokens each, "
        "including thinking; the real figure is usually lower)"
    )
    return total


# ---------------------------------------------------------------------------
# Checking Claude's answer
# ---------------------------------------------------------------------------

def locate(report_number: int | None, position: int | None, reports: list[dict]) -> tuple[dict | None, int | None]:
    """
    Claude cites (PDF number, page position in that PDF). Translate it into
    (the report, the page number in the full report).
    """
    if report_number is None or not 1 <= report_number <= len(reports):
        return None, None
    report = reports[report_number - 1]
    return report, original_page(position, report["pages"])


def checked_quote(quote: str | None, report: dict | None, page: int | None, reports: list[dict]) -> dict:
    """
    Check one quote against the PDF. If it isn't in the report Claude named,
    try the company's other reports too (Claude may have mixed them up).
    Returns the file, page and check result to save.
    """
    if not quote:
        return {"file": None, "page": None, "check": "no quote"}

    # The report Claude named first, then the company's other reports
    to_search = ([report] if report else []) + [other for other in reports if other is not report]
    for candidate in to_search:
        cited_page = page if candidate is report else None
        result = check_quote(quote, cited_page, candidate["page_texts"])
        if result in ("exact", "close"):
            return {"file": candidate["file"], "page": cited_page, "check": result}
        if result.startswith("on page"):
            # The words are there, word for word, but on another page: use that page
            found_page = int(result.split()[-1])
            return {"file": candidate["file"], "page": found_page, "check": "exact, page corrected"}
    return {"file": report["file"] if report else None, "page": page, "check": "not found"}


def checked_claims(parsed: ClaimsResult, company: str, reports: list[dict]) -> list[dict]:
    """Turn Claude's answer into saved claims with real page numbers and quote checks."""
    claims = parsed.claims
    if len(claims) > config.MAX_CLAIMS_PER_COMPANY:
        print(f"    Note: Claude gave {len(claims)} claims; keeping the first {config.MAX_CLAIMS_PER_COMPANY}.")
        claims = claims[: config.MAX_CLAIMS_PER_COMPANY]

    saved = []
    for number, claim in enumerate(claims, start=1):
        report, page = locate(claim.report, claim.page, reports)
        evidence_report, evidence_page = locate(claim.evidence_report, claim.evidence_page, reports)
        where = checked_quote(claim.quote, report, page, reports)
        evidence = checked_quote(claim.evidence_quote, evidence_report, evidence_page, reports)
        saved.append({
            "id": f"{company}-{number:02d}",
            "quote": claim.quote,
            "source_file": where["file"],
            "page": where["page"],
            "quote_check": where["check"],
            "topic": claim.topic,
            "claim_type": claim.claim_type,
            # A specific claim must have a verdict; if Claude left it out, it can't be checked
            "verdict": None if claim.claim_type == "vague" else (claim.verdict or "cannot_check"),
            "evidence_quote": claim.evidence_quote,
            "evidence_file": evidence["file"],
            "evidence_page": evidence["page"],
            "evidence_check": evidence["check"],
            "explanation": claim.explanation,
        })
    return saved


# ---------------------------------------------------------------------------
# Finding the claims of one company
# ---------------------------------------------------------------------------

def find_claims(client: anthropic.Anthropic, company: str, pdfs: list[Path]) -> dict:
    """Send one company's pages to Claude and save the checked claims."""
    reports, messages = prepare_request(company, pdfs)
    print(f"  sending {describe_pages(reports)}")
    print("  waiting for Claude (this can take a few minutes) ...")

    # Streaming keeps the connection busy during a long answer, so it can't
    # time out; get_final_message() waits for the whole answer.
    with client.beta.messages.stream(
        model=config.MODEL,
        max_tokens=config.CLAIMS_MAX_OUTPUT_TOKENS,
        system=SYSTEM_PROMPT,
        messages=messages,
        output_format=ClaimsResult,  # guarantees JSON in our exact shape
        output_config={"effort": config.CLAIMS_EFFORT},
        betas=[FALLBACK_BETA],
        fallbacks="default",
    ) as stream:
        response = stream.get_final_message()
        request_id = stream.request_id  # quote this if you ever contact Anthropic about a request

    if response.stop_reason == "refusal":
        raise ClaimsError("Claude declined this request (stop_reason = refusal).")
    if response.stop_reason == "max_tokens":
        raise ClaimsError("Answer was cut off. Raise CLAIMS_MAX_OUTPUT_TOKENS in src/config.py.")
    if response.parsed_output is None:
        raise ClaimsError(f"No usable answer (stop_reason = {response.stop_reason}).")

    claims = checked_claims(response.parsed_output, company, reports)
    usage = response.usage
    result = {
        "company": company,
        "files": [report["file"] for report in reports],
        "pages_sent": {report["file"]: report["pages"] for report in reports},
        "extracted_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "model": response.model,
        "effort": config.CLAIMS_EFFORT,
        "input_tokens": usage.input_tokens,
        "output_tokens": usage.output_tokens,
        "cost_usd": round(cost_usd(usage.input_tokens, usage.output_tokens), 4),
        "request_id": request_id,
        "claims": claims,
    }

    save_path = saved_result_path(company)
    save_path.parent.mkdir(parents=True, exist_ok=True)
    save_path.write_text(json.dumps(result, indent=2, ensure_ascii=False))

    failed = sum(claim["quote_check"] == "not found" for claim in claims)
    print(f"    done: ${result['cost_usd']:.2f}, {len(claims)} claims"
          + (f", {failed} quote(s) not found on the page" if failed else ""))
    return result


# ---------------------------------------------------------------------------
# Command line
# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(description="Find and check companies' climate claims with Claude.")
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--estimate", action="store_true", help="show estimated cost only (free)")
    action.add_argument("--company", metavar="NAME", help="companies whose folder name contains NAME")
    action.add_argument("--all", action="store_true", help="every company in reports/")
    parser.add_argument("--force", action="store_true", help="redo companies that already have results")
    parser.add_argument("--yes", action="store_true", help="skip the 'are you sure?' question")
    args = parser.parse_args()

    companies = find_companies(args.company)
    if not companies:
        where = f" matching '{args.company}'" if args.company else ""
        sys.exit(f"No company reports{where} found in {config.REPORTS_DIR}.")

    client = make_client()
    try:
        run(client, companies, args)
    except anthropic.AuthenticationError:
        sys.exit("Your API key was rejected. Check the key in your .env file.")


def run(client: anthropic.Anthropic, companies: dict[str, list[Path]], args: argparse.Namespace) -> None:
    """Estimate, ask for confirmation, then find each company's claims."""
    if args.estimate:
        estimate_all(client, companies)
        return

    # Skip companies we've already paid for, unless --force
    to_do = {c: pdfs for c, pdfs in companies.items() if args.force or not saved_result_path(c).exists()}
    for company in companies:
        if company not in to_do:
            print(f"Skipping {company}: claims already found (use --force to redo it)")

    if to_do:
        total_estimate = estimate_all(client, to_do)
        if not args.yes:
            answer = input(f"\nCheck the claims of {len(to_do)} compan{'y' if len(to_do) == 1 else 'ies'} "
                           f"for about ${total_estimate:.2f}? Type 'yes' to go ahead: ")
            if answer.strip().lower() != "yes":
                print("Cancelled. Nothing was sent to Claude.")
                return

        total_cost = 0.0
        for company, pdfs in to_do.items():
            print(f"\nFinding claims: {company} ...")
            try:
                result = find_claims(client, company, pdfs)
            except anthropic.AuthenticationError:
                raise  # a wrong key affects every company, so stop completely
            except (ClaimsError, anthropic.APIError) as error:
                print(f"    FAILED: {error}  (skipping this company)")
                continue
            total_cost += result["cost_usd"]
        print(f"\nActual cost of this run: ${total_cost:.2f}")

    rebuild_outputs()


if __name__ == "__main__":
    main()
