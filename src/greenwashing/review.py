"""
From Claude's answer to the claims that get published: automatic checks,
then your decisions.

1. Automatic checks (no AI, free):
   - a claim whose words can't be found on the page is left out ("excluded"),
     because it may be misquoted or made up;
   - a "supported" or "contradicted" verdict whose evidence can't be found
     on the page becomes "cannot_check": no checked evidence, no verdict.

2. Your decisions, in data/claim_reviews.csv (it opens in Excel). One row
   per claim you have looked at:

     claim_id      e.g. "rwe-03" (see data/processed/claims.csv)
     claim_quote   the claim's words, copied from claims.csv. If the claims
                   are ever found again (--force), a review whose words no
                   longer match is ignored rather than applied to the wrong
                   claim.
     decision      "approve" (Claude's result stands), "change" (use the
                   result column instead) or "remove" (not really a climate
                   claim, or a duplicate: left out completely)
     result        only for "change": supported, contradicted, cannot_check
                   or vague
     reason        why, in plain English
     checked_on    the date

   Every "contradicted" verdict needs a row before it is published: until
   then it is "awaiting review", it is not shown on the website, and the
   company's credibility score waits too.
"""

import csv
import json
import re
import sys
from pathlib import Path

from src import config
from src.greenwashing.claims import RESULTS
from src.scoring.verify import normalise

DECISIONS = ["approve", "change", "remove"]


def load_claim_results() -> dict[str, dict]:
    """Every saved company result, keyed by company folder name."""
    return {
        path.stem: json.loads(path.read_text())
        for path in sorted(config.CLAIM_EXTRACTIONS_DIR.glob("*.json"))
    }


def load_reviews() -> dict[str, dict]:
    """Your decisions, keyed by claim id. {} if there's no file yet."""
    if not config.CLAIM_REVIEWS_CSV.exists():
        return {}
    # "utf-8-sig" also reads the file correctly after Excel has saved it
    with open(config.CLAIM_REVIEWS_CSV, newline="", encoding="utf-8-sig") as file:
        rows = [row for row in csv.DictReader(file) if row["claim_id"].strip()]
    reviews = {}
    for row in rows:
        decision = row["decision"].strip().lower()
        result = row["result"].strip().lower()
        if decision not in DECISIONS:
            sys.exit(f"claim_reviews.csv, {row['claim_id']}: the decision must be one of {', '.join(DECISIONS)}.")
        if decision == "change" and result not in RESULTS:
            sys.exit(f"claim_reviews.csv, {row['claim_id']}: the result must be one of {', '.join(RESULTS)}.")
        reviews[row["claim_id"].strip()] = {**row, "decision": decision, "result": result}
    return reviews


def review_matches(claim: dict, review: dict) -> bool:
    """Is this review about this exact claim? (Compares the words, ignoring punctuation.)"""
    return normalise(review.get("claim_quote", "")) == normalise(claim["quote"])


def final_claim(claim: dict, review: dict | None) -> dict:
    """
    Add the final result to one claim:
      result     supported / contradicted / cannot_check / vague, or
                 "excluded" (quote not found) or "removed" (by you)
      status     how it was decided: "automatic", "awaiting review",
                 "approved by hand", "changed by hand" or "removed by hand"
      published  whether it appears on the website and counts in the score
      check_note why an automatic check changed Claude's answer (or None)
    """
    ai_result = "vague" if claim["claim_type"] == "vague" else claim["verdict"]
    result, check_note = ai_result, None

    if claim["quote_check"] == "not found":
        result = "excluded"
        check_note = "The claim's words weren't found on the cited page, so it is left out."
    elif ai_result in ("supported", "contradicted") and claim["evidence_check"] in ("not found", "no quote"):
        result = "cannot_check"
        check_note = (f"Claude said '{ai_result}', but the evidence's words weren't found on the "
                      "cited page, so the claim counts as one that can't be checked.")

    if review is None:
        status = "awaiting review" if result == "contradicted" else "automatic"
    elif review["decision"] == "approve":
        result, status = ai_result, "approved by hand"  # you checked it, so Claude's answer stands
    elif review["decision"] == "change":
        result, status = review["result"], "changed by hand"
    else:
        result, status = "removed", "removed by hand"

    # You found the words on the page yourself, so the "left out" note no longer applies
    if claim["quote_check"] == "not found" and status in ("approved by hand", "changed by hand"):
        check_note = "The automatic check couldn't find the claim's words on the page; they were found there by hand."

    return {
        **claim,
        "ai_result": ai_result,
        "result": result,
        "status": status,
        "published": result in RESULTS and status != "awaiting review",
        "check_note": check_note,
        "review_reason": (review["reason"].strip() or None) if review else None,
        "checked_on": (review.get("checked_on", "").strip() or None) if review else None,
    }


# "page 18", "pages 8, 12 and 39" or "report 1, page 6" in Claude's explanations
PAGE_MENTION = re.compile(r"\b(?:report (\d+), )?(pages?) ((?:\d+(?:, | and ))*\d+)", re.IGNORECASE)


def real_page_numbers(text: str, result: dict) -> str:
    """
    Claude only saw some pages of each report, so when its explanation says
    "page 18" it means the 18th page it was sent, not page 18 of the report.
    This swaps in the real page numbers, e.g. Ørsted's "page 18" becomes
    "page 69". With several reports, "report 1, page 6" becomes
    "Iberdrola Integrated Report 2025, page 7".
    """
    files = result["files"]

    def swap(match: re.Match) -> str:
        report_number, word, numbers = match.groups()
        if report_number is None and len(files) > 1:
            print(f"  NOTE: can't tell which report '{match.group(0)}' is in, so it is left as it is.")
            return match.group(0)
        index = int(report_number or 1) - 1
        if not 0 <= index < len(files):
            return match.group(0)
        sent = result["pages_sent"][files[index]]
        positions = [int(n) for n in re.findall(r"\d+", numbers)]
        if not all(1 <= n <= len(sent) for n in positions):
            return match.group(0)
        real = [str(sent[n - 1]) for n in positions]
        listed = real[0] if len(real) == 1 else ", ".join(real[:-1]) + " and " + real[-1]
        mention = f"{word} {listed}"
        if report_number is not None:
            mention = f"{Path(files[index]).stem.replace('_', ' ')}, {mention.lower()}"
        return mention

    return PAGE_MENTION.sub(swap, text)


def final_claims(result: dict, reviews: dict[str, dict]) -> list[dict]:
    """All of one company's claims with their final results."""
    claims = []
    for claim in result["claims"]:
        claim = {**claim, "explanation": real_page_numbers(claim["explanation"], result)}
        review = reviews.get(claim["id"])
        if review is not None and not review_matches(claim, review):
            print(f"  WARNING: the review of {claim['id']} is about different words than the saved "
                  "claim (were the claims found again?), so it is ignored.")
            review = None
        claims.append(final_claim(claim, review))
    return claims
