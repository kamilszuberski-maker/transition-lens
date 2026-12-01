"""
Central settings for Transition Lens.

Everything you might want to tweak lives here (file locations, which Claude
model to use, prices, and the keywords used to find relevant pages), so you
don't have to hunt through the rest of the code.
"""

from pathlib import Path

# ---------------------------------------------------------------------------
# File locations
# ---------------------------------------------------------------------------
# PROJECT_ROOT is the top-level "transition-lens" folder. All other paths are
# built from it, so the code works wherever you put the project.
PROJECT_ROOT = Path(__file__).resolve().parent.parent

REPORTS_DIR = PROJECT_ROOT / "reports"  # the company PDFs go here
RAW_DIR = PROJECT_ROOT / "data" / "raw"  # untouched outputs/inputs
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"  # cleaned tables

# One JSON file per report with Claude's full answer, so we never pay twice
# for the same extraction.
EXTRACTIONS_DIR = RAW_DIR / "claude_extractions"

# Final tables
EXTRACTED_CSV = PROCESSED_DIR / "extracted.csv"  # one row per company
REVIEW_CSV = PROCESSED_DIR / "extracted_for_review.csv"  # one row per value

# ---------------------------------------------------------------------------
# Claude settings
# ---------------------------------------------------------------------------
MODEL = "claude-opus-5-5"

# How hard Claude thinks before answering: "low", "medium", "high", "xhigh"
# or "max". Higher = more careful but more expensive (thinking is billed as
# output tokens). "medium" is the default for this model.
EFFORT = "medium"

# Upper limit on the length of Claude's answer (thinking + JSON), in tokens.
MAX_OUTPUT_TOKENS = 16000

# Prices in US dollars per million tokens for the model above.
# Check https://www.anthropic.com/pricing if you change MODEL.
PRICE_PER_MILLION_INPUT_TOKENS = 4.00
PRICE_PER_MILLION_OUTPUT_TOKENS = 20.00

# Before a run we can count input tokens exactly (for free), but we can only
# guess the output. This is a deliberately cautious guess per report.
ESTIMATED_OUTPUT_TOKENS_PER_REPORT = 8000

# ---------------------------------------------------------------------------
# Page selection (keeps costs down by sending only relevant pages)
# ---------------------------------------------------------------------------
# For each topic we pick the PAGES_PER_TOPIC pages that mention its keywords
# most often. The first page (cover) is always included as well, because it
# usually shows the company name and reporting year.
PAGES_PER_TOPIC = 5
MAX_PAGES_PER_REPORT = 30

# Keywords are matched in lower case. A page scores one point for every time
# a keyword appears on it.
TOPIC_KEYWORDS = {
    "emissions": [
        "scope 1", "scope 2", "scope 3", "market-based", "market based",
        "tco2e", "tco2", "ghg emissions", "greenhouse gas emissions", "e1-6",
    ],
    "renewables": [
        "renewable", "generation mix", "power generation",
        "electricity generation", "net generation", "twh", "gwh",
    ],
    "coal": [
        "coal", "lignite", "phase-out", "phase out", "coal exit",
    ],
    "capex": [
        "taxonomy-aligned", "taxonomy aligned", "eu taxonomy", "capex",
        "capital expenditure",
    ],
    "targets": [
        "net zero", "net-zero", "climate neutral", "sbti",
        "science based targets", "science-based targets", "1.5°c",
        "reduction target", "base year", "transition plan", "e1-4",
    ],
}
