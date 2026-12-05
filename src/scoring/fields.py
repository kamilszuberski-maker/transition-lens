"""
What we extract from each report, and the instructions Claude receives.

The classes below describe the exact JSON shape we want back. The Anthropic
library turns them into a "schema" and the API guarantees Claude's answer
matches it, so we never have to repair badly formatted JSON.

The `description` of each field is its definition. Those descriptions are
also pasted into Claude's instructions (see build_instructions below), so this
file is the single place where the methodology is defined.
"""

from typing import Literal, Optional

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Building blocks: every extracted value comes with its evidence
# ---------------------------------------------------------------------------
# "Optional[...]" means the value may be null (None in Python). That is how
# Claude says "not found" instead of guessing.

class EvidenceFields(BaseModel):
    """The evidence every value carries, so a human can check it."""

    page: Optional[int] = Field(
        description=(
            "Position in the attached PDF of the page where the value is stated "
            "(1 = its first page). Not the page number printed on the page."
        )
    )
    quote: Optional[str] = Field(
        description="Short verbatim quote from that page containing the value as printed."
    )
    note: Optional[str] = Field(
        description="Anything a checker should know, or what was found instead if value is null."
    )


class NumberValue(EvidenceFields):
    value: Optional[float]


class YearValue(EvidenceFields):
    value: Optional[int]


class BoolValue(EvidenceFields):
    value: Optional[bool]


class TextValue(EvidenceFields):
    value: Optional[str]


class InterimTarget(EvidenceFields):
    """The interim target is split into parts so Module 3 can draw the pathway."""

    target_year: Optional[int] = Field(description="Year the target must be met, e.g. 2030.")
    reduction_pct: Optional[float] = Field(
        description="Promised reduction as a positive percentage, e.g. 80 for '-80%'."
    )
    base_year: Optional[int] = Field(description="Year the reduction is measured from.")
    scopes_covered: Optional[str] = Field(
        description="Scopes the target covers, written like '1+2' or '1+2+3'."
    )
    target_type: Optional[Literal["absolute", "intensity"]] = Field(
        description="'absolute' (total tonnes) or 'intensity' (e.g. gCO2e per kWh)."
    )


# ---------------------------------------------------------------------------
# The full list of fields we extract from each report
# ---------------------------------------------------------------------------

class ReportExtraction(BaseModel):
    company_name: TextValue = Field(
        description="Company name as stated in the report, e.g. 'RWE AG'."
    )
    reporting_year: YearValue = Field(
        description=(
            "The financial year the report's data covers (e.g. 2025), "
            "not the year it was published."
        )
    )
    scope1_tco2e: NumberValue = Field(
        description=(
            "Gross Scope 1 greenhouse gas emissions for the whole group, in tonnes "
            "CO2e. Convert to tonnes (e.g. '12.3 million t CO2e' -> 12300000) and "
            "mention the conversion in note."
        )
    )
    scope2_market_tco2e: NumberValue = Field(
        description=(
            "Scope 2 emissions calculated with the MARKET-BASED method, in tonnes "
            "CO2e. Location-based figures do not count."
        )
    )
    scope3_tco2e: NumberValue = Field(
        description=(
            "Total Scope 3 emissions (all categories the company reports), in tonnes "
            "CO2e. If only some categories are covered, say which in note."
        )
    )
    scope1_intensity_gco2e_per_kwh: NumberValue = Field(
        description=(
            "Scope 1 emissions per kWh of electricity (or of electricity and heat) the "
            "group generated, in grams CO2e per kWh, as stated by the company. Convert "
            "units (e.g. 0.415 t/MWh -> 415, 98 t/GWh -> 98) and say so in note. A figure "
            "that includes Scope 3, or is per euro of revenue, does not count. If only a "
            "Scope 1+2 figure is given, use it and say so in note."
        )
    )
    renewable_generation_share_pct: NumberValue = Field(
        description=(
            "Share of the company's electricity GENERATION (output, e.g. in TWh) that "
            "comes from renewable sources, as a percentage from 0 to 100. A share of "
            "installed CAPACITY (MW/GW) does not count."
        )
    )
    coal_phase_out_year: YearValue = Field(
        description=(
            "Year by which the company has committed to stop generating electricity "
            "from coal (including lignite). If it has already exited coal, the year "
            "it did so. If coal is not mentioned, null with an explanation in note."
        )
    )
    taxonomy_aligned_capex_pct: NumberValue = Field(
        description=(
            "EU Taxonomy-aligned share of capital expenditure (the Taxonomy CapEx KPI) "
            "for the reporting year, as a percentage from 0 to 100. The company's own "
            "'green capex' definition does not count."
        )
    )
    net_zero_target_year: YearValue = Field(
        description=(
            "Year by which the company targets net-zero (or 'climate neutral') "
            "greenhouse gas emissions across Scopes 1, 2 and 3. If the scopes have "
            "different years, give the year by which ALL of them are covered and put "
            "the earlier years in note. State in note which scopes it covers."
        )
    )
    interim_target: InterimTarget = Field(
        description=(
            "The company's main interim (pre-net-zero) emissions reduction target "
            "covering Scope 1 and 2. If there are several, choose the one with the "
            "nearest target year that covers Scope 1 and 2, and list the others in "
            "note. Quote the sentence or table row that states the target."
        )
    )
    sbti_validated: BoolValue = Field(
        description=(
            "true if the report states the company's emissions targets have been "
            "validated/approved by the Science Based Targets initiative (SBTi); false "
            "if it states they are not (e.g. only 'committed', or validation expired); "
            "null if SBTi is not mentioned. Say in note which targets are validated."
        )
    )


# ---------------------------------------------------------------------------
# Instructions sent to Claude
# ---------------------------------------------------------------------------

SYSTEM_PROMPT = (
    "You are a careful ESG data analyst extracting data from European utilities' "
    "sustainability reports for an equity research project. Accuracy matters more "
    "than completeness: a wrong number is much worse than a missing one, because "
    "every value will be used to score and compare companies."
)

GENERAL_RULES = """\
The attached PDF contains {page_count} pages selected from the report \
"{file_name}". The rest of the report was left out to save cost, so a value \
missing from these pages may still exist elsewhere: just return null.

PAGE NUMBERS: whenever you give a page, give its position in the attached PDF: \
1 for its first page, 2 for the second, up to {page_count}. Do NOT use the page \
numbers printed on the pages, which come from the full report. When a note \
mentions a page, write it as "attachment page N".

Fill in every field defined below. For each one:
- value: the value exactly as defined, or null if these pages do not state it. \
Never estimate, calculate or infer a value that is not stated (unit conversions \
such as million tonnes to tonnes are fine).
- page: the position in the attached PDF of the page where the value is stated.
- quote: a short quote (at most about 30 words) copied character for character \
from that page, containing the figure as printed. For a table, quote the row \
label and the figure, joining non-adjacent parts with "...". null if value is null.
- note: anything a checker should know (unit conversions, which of several \
figures you chose and why, boundary or restatement issues). If value is null, \
say what related information you found instead, with its page (e.g. "Only \
location-based Scope 2 is reported: 1.2 Mt CO2e on attachment page 8"). \
Otherwise null.

Rules:
- STRICT DEFINITIONS: if the report only gives a close relative of a metric \
(e.g. share of installed capacity instead of share of generation, location-based \
instead of market-based Scope 2, an own-definition "green capex" instead of EU \
Taxonomy-aligned capex), set value to null and describe what you found in note.
- Use figures for the reporting year (the most recent year the report covers), \
not earlier years or base years.
- If the report has an ESRS E1-6 greenhouse gas emissions table, prefer its figures.
- Use whole-group figures, not figures for a single segment or country.

Field definitions:
{field_definitions}
"""


def build_instructions(file_name: str, page_count: int) -> str:
    """Fill the general rules with the file details and the field definitions."""
    definition_lines = []
    for field_name, field_info in ReportExtraction.model_fields.items():
        definition_lines.append(f"- {field_name}: {field_info.description}")
    return GENERAL_RULES.format(
        file_name=file_name,
        page_count=page_count,
        field_definitions="\n".join(definition_lines),
    )
