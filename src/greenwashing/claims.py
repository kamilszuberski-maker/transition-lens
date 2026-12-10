"""
What a "climate claim" is, how it is sorted, and the instructions Claude gets.

This file is the methodology of Module 2, in one place. The classes describe
the exact JSON shape we want back (the API guarantees Claude's answer matches
it), and the rules below are pasted into Claude's instructions.

Every claim is sorted into one of four results:

  supported      a specific claim that the company's own figures back up
  contradicted   a specific claim that the company's own figures show is not
                 true as stated (a person checks each one before it is
                 published, see review.py)
  cannot_check   a specific claim the reports give no figures to test, e.g. a
                 promise about the future
  vague          green language with no figure, date or detail to check, in
                 the spirit of the EU's "generic environmental claims"
                 (Directive (EU) 2024/825)
"""

from typing import Literal, Optional

from pydantic import BaseModel, Field

from src import config

# The four results, in the order the website shows them
RESULTS = ["supported", "contradicted", "cannot_check", "vague"]

TOPICS = ["emissions", "renewables", "coal", "targets", "investment", "general"]


class Claim(BaseModel):
    quote: str = Field(
        description=(
            "The claim, copied character for character from the page (at most "
            "about 40 words). Join non-adjacent parts with '...'."
        )
    )
    report: int = Field(description="Which attached PDF the claim is in: 1 for the first, 2 for the second.")
    page: int = Field(description="Position of the page in that attached PDF (1 = its first page).")
    topic: Literal["emissions", "renewables", "coal", "targets", "investment", "general"]
    claim_type: Literal["specific", "vague"]
    verdict: Optional[Literal["supported", "contradicted", "cannot_check"]] = Field(
        description="For specific claims only. null for vague claims."
    )
    evidence_quote: Optional[str] = Field(
        description=(
            "The reported figure that supports or contradicts the claim, copied "
            "character for character. For a table, the row label and the figure "
            "joined with '...'. null for vague claims and for cannot_check."
        )
    )
    evidence_report: Optional[int] = Field(description="Which attached PDF the evidence is in.")
    evidence_page: Optional[int] = Field(description="Position of the evidence page in that attached PDF.")
    explanation: str = Field(
        description=(
            "One to three plain-English sentences: why the claim is specific or "
            "vague, and how the evidence supports or contradicts it, showing any "
            "arithmetic."
        )
    )


class ClaimsResult(BaseModel):
    claims: list[Claim]


# ---------------------------------------------------------------------------
# Instructions sent to Claude
# ---------------------------------------------------------------------------

SYSTEM_PROMPT = (
    "You are a careful ESG analyst checking European utilities' climate claims "
    "against their own reported figures, for an equity research project. Be fair "
    "and precise: a claim wrongly marked as contradicted is much worse than one "
    "marked as impossible to check, because the results are published."
)

INSTRUCTIONS = """\
Attached are pages selected from {company_label}'s latest reports:
{report_list}
The pages were chosen because they open a report (letters, highlights, \
strategy), use climate claim words, or hold the climate data tables. The \
rest of each report was left out to save cost.

TASK: find the company's most prominent climate and environmental claims, \
sort each one as specific or vague, and check every specific claim against \
the company's own figures in these pages.

WHAT COUNTS AS A CLAIM: a statement by the company about its own \
environmental or climate performance, progress, plans, products or \
character. Examples: "We cut our Scope 1 emissions by 18% in 2025", "We \
will exit coal by 2030", "We are on track to meet our 2030 targets", "We \
are a leader in the green energy transition". Not claims: descriptions of \
laws, markets or other companies; purely financial or social statements; \
a figure or target that appears only inside a data table (that is evidence, \
not a claim).

WHICH CLAIMS: at most {max_claims}, most prominent first: headlines, the \
CEO's or chair's letter, highlights and strategy pages, then the rest. Do \
not favour specific or vague claims: take them in order of prominence, \
whatever their type. Include each claim once, at its most prominent \
appearance. If one sentence makes two claims that need different checks, \
split it.

SPECIFIC OR VAGUE
- specific: states a figure, a date, or a clear direction of change that \
could be checked against reported data, e.g. "emissions fell", "coal-free \
by 2030", "70% of our capex is green", "on track for our 2030 target".
- vague: environmental language with no figure, date or checkable detail \
given with it, e.g. "green", "sustainable", "clean", "climate-friendly", \
"eco-friendly", "environmentally friendly", "a leader in the energy \
transition", "committed to a sustainable future". This follows the EU's \
idea of a "generic environmental claim" (Directive (EU) 2024/825): a claim \
whose details are not given clearly in the same place. If the detail that \
makes it checkable is in the same sentence or passage, the claim is specific.

VERDICT (specific claims only; null for vague claims)
- supported: a figure reported in these pages backs the claim as stated.
- contradicted: the company's own figures in these pages show the claim is \
not true as stated. For example: a claimed fall where the reported figures \
rose; a percentage that differs from the reported data by more than \
rounding; "on track" for a target while the cut achieved so far is smaller \
than a straight line from the base year to the target year would require \
by now. Show the numbers in the explanation (e.g. "a straight line from \
-0% in 2019 to -50% in 2030 needs -27% by 2025; the reported cut is -12%").
- cannot_check: these pages don't contain the figures needed, or the claim \
is a promise about the future that nothing reported yet can test.
Evidence must be a reported figure (a data table, a chart value or a data \
statement), not the same claim repeated elsewhere in other words. Use \
figures for the reporting year and for the whole group. If you are unsure \
between contradicted and cannot_check, choose cannot_check. A person checks \
every contradicted verdict before it is published.

PAGE NUMBERS: give pages as their position in the attached PDF (1 for its \
first page), not the page numbers printed on the pages, and say which PDF \
with report (1 for the first attached PDF, 2 for the second).

QUOTES: copy quotes character for character from the page, at most about \
40 words, so they can be checked automatically against the PDF.

For each claim fill in: quote, report, page, topic, claim_type, verdict, \
evidence_quote, evidence_report, evidence_page and explanation, as defined \
in the output format.
"""


def build_instructions(company_label: str, reports: list[dict]) -> str:
    """Fill in the company and the list of attached reports."""
    report_list = "\n".join(
        f"  PDF {number}: \"{report['file']}\" ({len(report['pages'])} pages)"
        for number, report in enumerate(reports, start=1)
    )
    return INSTRUCTIONS.format(
        company_label=company_label,
        report_list=report_list,
        max_claims=config.MAX_CLAIMS_PER_COMPANY,
    )
