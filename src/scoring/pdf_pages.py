"""
Reading PDFs and choosing which pages to send to Claude.

Sustainability reports are often 150-400 pages long, but the numbers we need
sit on a few dozen of them. Sending only those pages cuts the cost by roughly
90%. Everything in this file runs on your own computer and costs nothing.
"""

import base64
import io
import logging
from pathlib import Path

from pypdf import PdfReader, PdfWriter

from src import config

# pypdf prints lots of harmless warnings about slightly malformed PDFs.
# Hide them so the important messages stay readable.
logging.getLogger("pypdf").setLevel(logging.ERROR)


def read_page_texts(pdf_path: Path) -> list[str]:
    """Return the text of every page in the PDF (item 0 = page 1)."""
    reader = PdfReader(pdf_path)
    texts = []
    for page in reader.pages:
        try:
            texts.append(page.extract_text() or "")
        except Exception:
            # A few pages (e.g. complex graphics) can't be read as text.
            texts.append("")
    return texts


def count_keyword_hits(text: str, keywords: list[str]) -> int:
    """How many times do any of the keywords appear in this text?"""
    lower_text = text.lower()
    return sum(lower_text.count(keyword) for keyword in keywords)


def select_relevant_pages(page_texts: list[str]) -> list[int]:
    """
    Choose which pages to send to Claude.

    For each topic in config.TOPIC_KEYWORDS, take the pages that mention the
    topic's keywords most often. Page 1 (the cover) is always included.
    Returns 1-based page numbers (the numbers your PDF viewer shows), sorted.
    """
    # How strongly each page relates to each topic, e.g.
    # scores["emissions"][46] = 12 means page 47 has 12 emissions keywords.
    scores = {
        topic: [count_keyword_hits(text, keywords) for text in page_texts]
        for topic, keywords in config.TOPIC_KEYWORDS.items()
    }

    chosen = {1}  # always include the cover page
    for topic, page_scores in scores.items():
        # Page indexes sorted from most to least keyword hits for this topic
        ranked = sorted(range(len(page_texts)), key=lambda i: page_scores[i], reverse=True)
        top_pages = [i + 1 for i in ranked[: config.PAGES_PER_TOPIC] if page_scores[i] > 0]
        chosen.update(top_pages)

    # Safety cap: if we somehow picked too many, keep those with most hits overall
    if len(chosen) > config.MAX_PAGES_PER_REPORT:
        def total_hits(page_number: int) -> int:
            return sum(page_scores[page_number - 1] for page_scores in scores.values())

        kept = sorted(chosen - {1}, key=total_hits, reverse=True)
        chosen = {1, *kept[: config.MAX_PAGES_PER_REPORT - 1]}

    return sorted(chosen)


def build_selected_pages_document(pdf_path: Path, page_numbers: list[int]) -> dict:
    """
    Copy the chosen pages into ONE smaller PDF and wrap it for the Claude API.

    Claude still sees the pages exactly as they look in the report (tables,
    charts, layout). They go in a single PDF rather than one file per page
    because pages share fonts: cutting pages out one by one copies those fonts
    into every file (Enel's 26 pages became 58 MB that way, versus 6 MB here).

    Clickable links are left out: a link pointing to another page makes pypdf
    copy that page too, and that page's links pull in more pages (EDP's 21
    selected pages became 62 MB that way). Claude only needs what's printed.

    Inside this PDF the pages are numbered 1, 2, 3...; extract.py translates
    those positions back to the original page numbers.
    """
    reader = PdfReader(pdf_path)
    writer = PdfWriter()
    for page_number in page_numbers:
        writer.add_page(reader.pages[page_number - 1], excluded_keys=["/Annots"])
    writer.compress_identical_objects()  # store shared fonts/images only once
    buffer = io.BytesIO()
    writer.write(buffer)

    return {
        "type": "document",
        "source": {
            "type": "base64",
            "media_type": "application/pdf",
            "data": base64.standard_b64encode(buffer.getvalue()).decode("utf-8"),
        },
        "title": pdf_path.name,
    }
