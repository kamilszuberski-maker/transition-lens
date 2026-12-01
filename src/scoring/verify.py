"""
Automatic check: does each quote really appear on the page Claude cited?

This doesn't prove the value is right, but it catches the most common AI
mistakes: a wrong page number, or a quote that was paraphrased or made up.
Possible results for each value:

  "exact"            the quote appears word for word on the cited page
  "close"            at least 80% of the quote's words appear on that page
                     (common for tables, whose text comes out jumbled)
  "on page N"        the quote is on a different page than the one cited
  "not found"        the quote couldn't be matched anywhere: CHECK BY HAND
  "no quote"         nothing to check (usually because the value is null)
"""

import re
import unicodedata

CLOSE_MATCH_THRESHOLD = 0.8


def normalise(text: str) -> str:
    """
    Simplify text so small formatting differences don't cause false alarms.

    "CO₂-emissions: 12,345 t" and "co2 emissions 12 345 t" both become
    "co2 emissions 12 345 t".
    """
    text = unicodedata.normalize("NFKC", text)  # e.g. "₂" -> "2", "ﬁ" -> "fi"
    text = text.replace("­", "")  # invisible soft hyphens
    text = text.lower()
    text = re.sub(r"[^a-z0-9]+", " ", text)  # punctuation/line breaks -> space
    return text.strip()


def quote_parts(quote: str) -> list[str]:
    """Split a quote at "..." because Claude joins non-adjacent parts with it."""
    parts = re.split(r"\.\.\.|…", quote)
    return [normalise(part) for part in parts if normalise(part)]


def match_quality(quote: str, page_text: str) -> str:
    """Compare one quote with one page's text: 'exact', 'close' or 'none'."""
    parts = quote_parts(quote)
    if not parts:
        return "none"
    page = normalise(page_text)

    # Exact: every part of the quote appears word for word on the page
    if all(f" {part} " in f" {page} " for part in parts):
        return "exact"

    # Close: most of the quote's words appear somewhere on the page
    quote_words = " ".join(parts).split()
    page_words = set(page.split())
    share_found = sum(word in page_words for word in quote_words) / len(quote_words)
    if share_found >= CLOSE_MATCH_THRESHOLD:
        return "close"
    return "none"


def check_quote(quote: str | None, cited_page: int | None, page_texts: list[str]) -> str:
    """Return the check result for one extracted value (see top of file)."""
    if not quote:
        return "no quote"

    # 1. Look on the page Claude cited
    if cited_page and 1 <= cited_page <= len(page_texts):
        result = match_quality(quote, page_texts[cited_page - 1])
        if result != "none":
            return result

    # 2. Look on every other page of the report (maybe the page number is wrong)
    for index, text in enumerate(page_texts):
        page_number = index + 1
        if page_number != cited_page and match_quality(quote, text) == "exact":
            return f"on page {page_number}"

    return "not found"
