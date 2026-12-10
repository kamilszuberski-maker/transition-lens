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

# The company PDFs, one folder per company, e.g. reports/eon/*.pdf
REPORTS_DIR = PROJECT_ROOT / "reports"
RAW_DIR = PROJECT_ROOT / "data" / "raw"  # untouched outputs/inputs
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"  # cleaned tables

# Claude's full answer for each PDF, saved as
# data/raw/claude_extractions/<company>/<pdf name>.json, so we never pay twice
# for the same extraction.
EXTRACTIONS_DIR = RAW_DIR / "claude_extractions"

# Final tables (all PDFs of a company combined)
EXTRACTED_CSV = PROCESSED_DIR / "extracted.csv"  # one row per company
REVIEW_CSV = PROCESSED_DIR / "extracted_for_review.csv"  # one row per value

# Each company's score out of 100 (see src/scoring/score.py)
SCORES_CSV = PROCESSED_DIR / "scores.csv"

# Values decided by a person, with the reason (see src/scoring/hand_checks.py)
HAND_CHECKS_CSV = PROJECT_ROOT / "data" / "hand_checks.csv"

# The list of official source URLs (in the private reports repository)
SOURCES_CSV = REPORTS_DIR / "sources.csv"

# The website, published with GitHub Pages from the docs/ folder.
# src/website/build_data.py writes the results into WEBSITE_DATA.
DOCS_DIR = PROJECT_ROOT / "docs"
WEBSITE_DATA = DOCS_DIR / "data.js"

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
# Combining several reports from the same company
# ---------------------------------------------------------------------------
# Each PDF is extracted separately. If two PDFs give different numbers for the
# same field, the value is left empty and flagged as a conflict, unless the
# gap is small enough to be rounding (e.g. "52 Mt" vs "51.89 Mt").
#
# Emissions: conflict if the figures differ by more than this share (0.01 = 1%)
CONFLICT_TOLERANCE_RELATIVE = 0.01
# Percentages: conflict if they differ by more than this many percentage points
CONFLICT_TOLERANCE_PERCENTAGE_POINTS = 0.5
# Years and yes/no answers must always match exactly.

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
        "/kwh", "/mwh", "specific emissions", "emissions intensity", "carbon intensity",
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

# ---------------------------------------------------------------------------
# Scoring (see src/scoring/score.py)
# ---------------------------------------------------------------------------
# Every company is scored out of 100. Half the score is "where they are now",
# half is "where they're heading" (the website has a slider to change this).
# The measures within each half count equally.
SCORE_HALVES = {
    "now": "Where they are now",
    "heading": "Where they're heading",
}
DEFAULT_WEIGHT_NOW_PCT = 50  # "where they're heading" gets the rest

# Each measure earns 0 to 100 points. Points go in a straight line from
# `zero` (0 points) to `full` (100 points), and stay at 0 or 100 beyond them.
# For example, net zero: full = 2040, zero = 2060, so 2050 earns 50 points.
# A value the reports don't state earns 0 points and is shown as "Not stated".
SCORE_MEASURES = [
    {
        "key": "intensity", "half": "now", "field": "scope1_intensity_gco2e_per_kwh",
        "label": "Emissions per kWh", "short": "Per kWh",
        "full": 0, "zero": 213,
        "rule": "0 g of CO2e per kWh earns 100 points, falling in a straight line to 0 points "
                "at 213 g or more, the average for electricity generated in the EU in 2024.",
        "sources": [
            {"name": "Ember, European Electricity Review 2025",
             "url": "https://ember-energy.org/latest-insights/european-electricity-review-2025/five-years-of-progress/"},
        ],
    },
    {
        "key": "renewables", "half": "now", "field": "renewable_generation_share_pct",
        "label": "Renewable share", "short": "Renewables",
        "full": 100, "zero": 0,
        "rule": "Points equal the percentage: 100% of generation from renewables earns 100 points.",
        "sources": [],
    },
    {
        "key": "green_capex", "half": "now", "field": "taxonomy_aligned_capex_pct",
        "label": "Green capex", "short": "Green capex",
        "full": 100, "zero": 0,
        "rule": "Points equal the share of capital spending aligned with the EU Taxonomy.",
        "sources": [
            {"name": "EU Taxonomy Regulation (EU) 2020/852",
             "url": "https://eur-lex.europa.eu/eli/reg/2020/852/oj"},
        ],
    },
    {
        "key": "net_zero", "half": "heading", "field": "net_zero_target_year",
        "label": "Net-zero year", "short": "Net zero",
        "full": 2040, "zero": 2060,
        "rule": "2040 or earlier earns 100 points, when the IEA's net-zero pathway has the world's "
                "power sector at net zero. 2050, which EU law already requires of the whole "
                "economy, earns 50. 2060 or later earns 0.",
        "sources": [
            {"name": "IEA, Achieving Net Zero Electricity Sectors in G7 Members",
             "url": "https://www.iea.org/reports/achieving-net-zero-electricity-sectors-in-g7-members/executive-summary"},
            {"name": "European Climate Law, Regulation (EU) 2021/1119",
             "url": "https://eur-lex.europa.eu/eli/reg/2021/1119/oj"},
        ],
    },
    {
        "key": "interim_pace", "half": "heading", "field": "interim_target",
        "label": "Interim target pace", "short": "Target pace",
        "full": 7.6, "zero": 0,
        "rule": "The pace is the promised cut divided by the years from base year to target year. "
                "7.6% a year or faster earns 100 points: SBTi guidance says an average utility must "
                "cut its emissions per kWh by 76% from 2020 to 2030 to stay on a 1.5°C path.",
        "sources": [
            {"name": "SBTi, Setting science-based targets: a guide for electric utilities (2020)",
             "url": "https://archive.wbcsd.org/contentwbc/download/9739/147091/1"},
        ],
    },
    {
        "key": "coal_exit", "half": "heading", "field": "coal_phase_out_year",
        "label": "Coal exit year", "short": "Coal exit",
        "full": 2030, "zero": 2040,
        "rule": "2030 or earlier (or already out) earns 100 points, falling to 0 at 2040. The IEA's "
                "net-zero pathway phases out unabated coal power in advanced economies by 2030 and "
                "everywhere by 2040.",
        "sources": [
            {"name": "IEA, Net Zero by 2050 (2021)", "url": "https://www.iea.org/reports/net-zero-by-2050"},
        ],
    },
    {
        "key": "sbti", "half": "heading", "field": "sbti_validated",
        "label": "SBTi-validated", "short": "SBTi",
        "full": 1, "zero": 0,
        "rule": "Targets validated by the Science Based Targets initiative earn 100 points; "
                "otherwise 0.",
        "sources": [],
    },
]

# ---------------------------------------------------------------------------
# Module 2: checking climate claims (see src/greenwashing/)
# ---------------------------------------------------------------------------
# Claude's full answer for each company, saved as
# data/raw/claim_extractions/<company>.json, so we never pay twice.
CLAIM_EXTRACTIONS_DIR = RAW_DIR / "claim_extractions"

CLAIMS_CSV = PROCESSED_DIR / "claims.csv"  # one row per claim, for checking
CREDIBILITY_CSV = PROCESSED_DIR / "credibility.csv"  # one row per company

# Your decisions on claims (every "contradicted" verdict needs one before it
# is published), see src/greenwashing/review.py
CLAIM_REVIEWS_CSV = PROJECT_ROOT / "data" / "claim_reviews.csv"

# How many claims Claude picks per company (the most prominent ones)
MAX_CLAIMS_PER_COMPANY = 20

# Pages sent for finding claims. Each report sends:
#   - up to CLAIM_PAGES_PER_REPORT pages where headline claims live: the
#     opening pages (letters, highlights, strategy) and the pages that use
#     claim words most often;
#   - the data pages Module 1 used (so claims can be checked against them);
#   - the pages of any values checked by hand (data/hand_checks.csv).
CLAIM_PAGES_PER_REPORT = 20

# Pages 2 to OPENING_PAGES count extra: that's where the CEO's letter,
# highlights and strategy summary usually are.
OPENING_PAGES = 15

# Checking claims against figures takes more care than reading off values,
# so Claude thinks harder here than in Module 1.
CLAIMS_EFFORT = "high"
CLAIMS_MAX_OUTPUT_TOKENS = 64000  # the answer is streamed, so this is safe
ESTIMATED_OUTPUT_TOKENS_PER_COMPANY = 25000  # cautious guess for the estimate

# Words that mark the opening "headline" pages (matched in lower case)
HEADLINE_KEYWORDS = [
    "dear shareholder", "dear stakeholder", "dear reader", "dear investor",
    "ladies and gentlemen", "letter from", "letter to", "message from",
    "at a glance", "highlights", "key figures", "in figures", "in brief",
    "year in review", "milestones",
]

# Words that often appear in climate claims. Plain "green" and "leading" are
# left out because they match company names and board biographies
# (e.g. "Enel Green Power").
CLAIM_KEYWORDS = [
    "sustainable", "green energy", "green electricity", "green transition",
    "green growth", "greener", "clean energy", "clean power", "clean electricity",
    "climate-friendly", "climate friendly", "climate neutral", "climate-neutral",
    "climate neutrality", "carbon neutral", "carbon-neutral", "carbon-free",
    "carbon free", "co2-free", "emission-free", "emissions-free", "zero-emission",
    "zero emission", "net zero", "net-zero", "decarbonis", "decarboniz",
    "on track", "ahead of", "leader in", "global leader", "pioneer",
    "environmentally friendly", "eco-friendly", "1.5°c", "1.5 °c", "1.5-degree",
    "paris agreement", "coal exit", "coal-free", "exit from coal", "phase out",
    "phase-out", "achieved", "100% renewable", "100 % renewable",
    "fully renewable", "committed to", "ambitio", "energy transition",
]

# The claim credibility score (out of 100) has two halves:
#   Evidence = supported / (supported + contradicted)
#   Clarity  = specific claims / all claims (i.e. the share that aren't vague)
# Claims that can't be checked count in Clarity but not in Evidence.
CREDIBILITY_WEIGHT_EVIDENCE_PCT = 50  # Clarity gets the rest
