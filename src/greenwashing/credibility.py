"""
Module 2: the claim credibility score, and the CSV files for checking.

The score is kept separate from the ESG score (Module 1b). It is out of 100
and has two halves (config.CREDIBILITY_WEIGHT_EVIDENCE_PCT):

  Evidence  of the claims that could be tested against the company's own
            figures, the share that the figures back up:
            supported / (supported + contradicted)
  Clarity   the share of claims that are specific rather than vague:
            (supported + contradicted + cannot_check) / all claims

Claims that can't be checked don't count in Evidence either way. Only
published claims count (see review.py). A company gets no score while any of
its "contradicted" verdicts is awaiting your review, or if none of its claims
could be tested.

Run it with (free, no AI):

    python -m src.greenwashing.credibility

It prints each company's counts and score, lists the claims waiting for your
review, and writes:

  data/processed/claims.csv       one row per claim, with every check
  data/processed/credibility.csv  one row per company
"""

import math

import pandas as pd

from src import config
from src.greenwashing.claims import RESULTS
from src.greenwashing.review import final_claims, load_claim_results, load_reviews


def credibility(claims: list[dict]) -> dict:
    """Counts, the two halves and the score for one company's final claims."""
    published = [claim for claim in claims if claim["published"]]
    counts = {result: sum(claim["result"] == result for claim in published) for result in RESULTS}
    found = len(published)
    specific = counts["supported"] + counts["contradicted"] + counts["cannot_check"]
    tested = counts["supported"] + counts["contradicted"]
    pending = sum(claim["status"] == "awaiting review" for claim in claims)

    evidence = round(100 * counts["supported"] / tested, 1) if tested else None
    clarity = round(100 * specific / found, 1) if found else None

    weight = config.CREDIBILITY_WEIGHT_EVIDENCE_PCT / 100
    if pending:
        # Both halves would change once the review is done, so show neither yet
        evidence = clarity = None
        score, why_no_score = None, f"{pending} contradicted claim(s) awaiting review"
    elif evidence is None or clarity is None:
        score, why_no_score = None, "no claims could be tested against the company's figures"
    else:
        score, why_no_score = round(weight * evidence + (1 - weight) * clarity, 1), None

    return {
        "claims": found,
        **counts,
        "specific": specific,
        "tested": tested,
        "awaiting_review": pending,
        "excluded": sum(claim["result"] == "excluded" for claim in claims),
        "removed": sum(claim["result"] == "removed" for claim in claims),
        "evidence": evidence,
        "clarity": clarity,
        "score": score,
        "why_no_score": why_no_score,
    }


def score_all() -> dict[str, dict]:
    """Every company's final claims and score: {company: {"claims": [...], "credibility": {...}}}."""
    reviews = load_reviews()
    companies = {}
    for company, result in load_claim_results().items():
        claims = final_claims(result, reviews)
        companies[company] = {"result": result, "claims": claims, "credibility": credibility(claims)}

    unknown = set(reviews) - {claim["id"] for company in companies.values() for claim in company["claims"]}
    for claim_id in sorted(unknown):
        print(f"  WARNING: claim_reviews.csv mentions {claim_id}, which isn't a saved claim.")
    return companies


# ---------------------------------------------------------------------------
# Output: terminal table and CSV files
# ---------------------------------------------------------------------------

CLAIM_COLUMNS = [
    "id", "result", "status", "published", "ai_result", "claim_type", "topic",
    "quote", "source_file", "page", "quote_check",
    "evidence_quote", "evidence_file", "evidence_page", "evidence_check",
    "explanation", "check_note", "review_reason", "checked_on",
]


def show(value: float | None) -> str:
    """Round to a whole number, halves up (62.5 -> 63), the same way the website does."""
    return "-" if value is None else str(math.floor(value + 0.5))


def print_table(companies: dict[str, dict]) -> None:
    print(f"\nClaim credibility (Evidence {config.CREDIBILITY_WEIGHT_EVIDENCE_PCT}%, "
          f"Clarity {100 - config.CREDIBILITY_WEIGHT_EVIDENCE_PCT}%):")
    print(f"  {'company':10} {'claims':>6} {'backed':>6} {'contra':>6} {'can`t':>6} {'vague':>6}"
          f" {'review':>6}   {'Evidence':>8} {'Clarity':>7} {'SCORE':>5}")
    for company, data in companies.items():
        c = data["credibility"]
        print(f"  {company:10} {c['claims']:6} {c['supported']:6} {c['contradicted']:6} {c['cannot_check']:6}"
              f" {c['vague']:6} {c['awaiting_review']:6}   {show(c['evidence']):>8} {show(c['clarity']):>7}"
              f" {show(c['score']):>5}" + (f"   ({c['why_no_score']})" if c["why_no_score"] else ""))


def print_awaiting_review(companies: dict[str, dict]) -> None:
    waiting = [claim for data in companies.values() for claim in data["claims"] if claim["status"] == "awaiting review"]
    if not waiting:
        return
    print(f"\n{len(waiting)} contradicted claim(s) need your review before they are published:")
    for claim in waiting:
        print(f"\n  {claim['id']}  ({claim['source_file']} p.{claim['page']})")
        print(f"    Claim:    \"{claim['quote']}\"")
        print(f"    Evidence: \"{claim['evidence_quote']}\" ({claim['evidence_file']} p.{claim['evidence_page']})")
        print(f"    Why:      {claim['explanation']}")
    print(f"\nAdd a row for each one to {config.CLAIM_REVIEWS_CSV.relative_to(config.PROJECT_ROOT)} "
          "(see src/greenwashing/review.py for the columns).")


def write_csvs(companies: dict[str, dict]) -> None:
    claims = pd.DataFrame(
        [{"company": company, **{column: claim.get(column) for column in CLAIM_COLUMNS}}
         for company, data in companies.items() for claim in data["claims"]]
    )
    for column in ("page", "evidence_page"):
        claims[column] = claims[column].astype("Int64")  # whole numbers that may be empty

    scores = pd.DataFrame([
        {"company": company, **data["credibility"], "files": "; ".join(data["result"]["files"]),
         "model": data["result"]["model"], "cost_usd": data["result"]["cost_usd"],
         "extracted_at": data["result"]["extracted_at"]}
        for company, data in companies.items()
    ])

    config.PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    claims.to_csv(config.CLAIMS_CSV, index=False)
    scores.to_csv(config.CREDIBILITY_CSV, index=False)
    print(f"\nSaved {len(claims)} claims to {config.CLAIMS_CSV.relative_to(config.PROJECT_ROOT)}")
    print(f"Saved {len(scores)} companies to {config.CREDIBILITY_CSV.relative_to(config.PROJECT_ROOT)}")


def rebuild_outputs() -> dict[str, dict]:
    """Apply the checks and your reviews, print the scores and write the CSVs (free)."""
    companies = score_all()
    if not companies:
        print("No claims found yet, so nothing to score.")
        return {}
    print_table(companies)
    print_awaiting_review(companies)
    write_csvs(companies)
    return companies


if __name__ == "__main__":
    rebuild_outputs()
