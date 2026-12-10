"""
Choosing which pages of each report to send when looking for claims.

Three kinds of page are sent, so Claude can both find the claims and check
them:

  1. Headline pages (up to config.CLAIM_PAGES_PER_REPORT): where the most
     prominent claims are made. Each page scores one point per claim word
     (config.CLAIM_KEYWORDS) and three per headline word, such as "dear
     shareholders" or "highlights" (config.HEADLINE_KEYWORDS). Pages near
     the front of the report (up to config.OPENING_PAGES) count three times
     as much and get a small bonus, because that's where the CEO's letter,
     highlights and strategy summary usually are. The best-scoring pages are
     sent.
  2. Data pages: the pages Module 1 used to read off the emissions, targets
     and other figures, so claims can be checked against those numbers.
  3. Hand-check pages: any page used by a value checked by hand
     (data/hand_checks.csv).

Everything here runs on your computer and costs nothing.
"""

import json
from pathlib import Path

from src import config
from src.scoring.hand_checks import load_hand_checks, to_number
from src.scoring.pdf_pages import count_keyword_hits, select_relevant_pages


def headline_score(page_number: int, text: str) -> int:
    """How likely this page is to hold headline claims (0 = not at all)."""
    score = count_keyword_hits(text, config.CLAIM_KEYWORDS) + 3 * count_keyword_hits(text, config.HEADLINE_KEYWORDS)
    if score > 0 and page_number <= config.OPENING_PAGES:
        score = 3 * score + 5  # the opening pages matter most
    return score


def headline_pages(page_texts: list[str]) -> list[int]:
    """The best-scoring headline pages (1-based page numbers, sorted)."""
    scored = [
        (headline_score(page_number, text), page_number)
        for page_number, text in enumerate(page_texts, start=1)
        if page_number > 1  # the cover has no claims worth checking
    ]
    # Highest score first; on a tie, the earlier page wins
    scored.sort(key=lambda item: (-item[0], item[1]))
    best = [page for score, page in scored[: config.CLAIM_PAGES_PER_REPORT] if score > 0]
    return sorted(best)


def data_pages(company: str, pdf_path: Path, page_texts: list[str]) -> list[int]:
    """
    The pages Module 1 sent for this report. They are saved with its result;
    if there's no saved result, pick them the same way Module 1 does.
    """
    saved = config.EXTRACTIONS_DIR / company / f"{pdf_path.stem}.json"
    if saved.exists():
        return json.loads(saved.read_text())["pages_sent"]
    return select_relevant_pages(page_texts)


def hand_check_pages(company: str, file_name: str) -> list[int]:
    """Pages of this report used by values checked by hand."""
    pages = set()
    for (checked_company, _field), row in load_hand_checks().items():
        if checked_company == company and row["source_file"].strip() == file_name and row["page"].strip():
            pages.add(int(to_number(row["page"])))
    return sorted(pages)


def select_claim_pages(company: str, pdf_path: Path, page_texts: list[str]) -> dict[str, list[int]]:
    """
    All three kinds of page for one report. Returns each list separately (so
    the script can say what it's sending) plus "all": the combined pages.
    """
    chosen = {
        "headline": headline_pages(page_texts),
        "data": data_pages(company, pdf_path, page_texts),
        "hand_checked": hand_check_pages(company, pdf_path.name),
    }
    chosen["all"] = sorted({page for pages in chosen.values() for page in pages if 1 <= page <= len(page_texts)})
    return chosen
