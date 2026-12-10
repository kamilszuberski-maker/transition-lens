"""
Prepare the website's data from the extraction results.

Run it after an extraction:

    python -m src.website.build_data

It reads every saved result in data/raw/claude_extractions/, combines each
company's reports with exactly the same rules as the CSV files (combine.py),
adds a link to the right page of every official source PDF, scores each
company (score.py), works out a few headline findings, adds the checked
climate claims and credibility scores if Module 2 has been run
(src/greenwashing/), and writes everything to docs/data.js. The website
(docs/index.html) reads that file, so the site always shows the latest results.

Nothing here calls the Claude API: it costs nothing and gives the same output
every time.
"""

import csv
import json
import sys
from datetime import datetime, timezone

from pypdf import PdfReader

from src import config
from src.greenwashing.claims import RESULTS
from src.greenwashing.credibility import score_all as score_claims
from src.scoring.combine import has_value, load_results, combine_company
from src.scoring.score import score_company

# ---------------------------------------------------------------------------
# Words shown on the website
# ---------------------------------------------------------------------------

# Display name and home country of each company, keyed by its folder name in
# reports/. The order here is the order used on the website.
COMPANIES = {
    "rwe": {"name": "RWE", "country": "Germany"},
    "eon": {"name": "E.ON", "country": "Germany"},
    "iberdrola": {"name": "Iberdrola", "country": "Spain"},
    "enel": {"name": "Enel", "country": "Italy"},
    "engie": {"name": "ENGIE", "country": "France"},
    "orsted": {"name": "Ørsted", "country": "Denmark"},
    "edp": {"name": "EDP", "country": "Portugal"},
    "pge": {"name": "PGE", "country": "Poland"},
}

# One entry per data point: a short label for table headers, a longer label,
# and a plain-English explanation for readers who are new to ESG data. The
# strict definitions Claude follows are in src/scoring/fields.py.
FIELDS = [
    {"key": "scope1_tco2e", "short": "Scope 1", "label": "Scope 1 emissions",
     "explain": "Greenhouse gases from sources the company owns, above all its own power stations. "
                "Tonnes of CO2-equivalent (CO2e) in the reporting year."},
    {"key": "scope2_market_tco2e", "short": "Scope 2", "label": "Scope 2 emissions (market-based)",
     "explain": "Emissions from the electricity and heat the company buys, counted using the "
                "contracts it actually signed (the market-based method)."},
    {"key": "scope3_tco2e", "short": "Scope 3", "label": "Scope 3 emissions",
     "explain": "Emissions elsewhere in the value chain, such as gas sold to customers who burn it, "
                "or power bought from others and resold."},
    {"key": "scope1_intensity_gco2e_per_kwh", "short": "Per kWh", "label": "Emissions per kWh",
     "explain": "Scope 1 emissions for each kWh of power the company generated (for some companies, "
                "power and heat), in grams of CO2e. It shows how clean a company's own generation is, "
                "whatever its size. These figures were taken from the reports by hand, with the page "
                "and quote, because the first AI run didn't ask for them."},
    {"key": "renewable_generation_share_pct", "short": "Renewables", "label": "Renewable share of generation",
     "explain": "Share of the energy the company generated that came from renewable sources. It counts "
                "output (TWh), not installed capacity. Where a report gives the figures but not the "
                "percentage, it was worked out by hand, with the sum shown."},
    {"key": "coal_phase_out_year", "short": "Coal exit", "label": "Coal exit year",
     "explain": "Year by which the company has committed to stop generating electricity from coal "
                "and lignite, or the year it already did."},
    {"key": "taxonomy_aligned_capex_pct", "short": "Green capex", "label": "Green capex (EU Taxonomy)",
     "explain": "Share of capital expenditure that meets the EU Taxonomy's official definition of an "
                "environmentally sustainable activity. A company's own definition of 'green' does not count."},
    {"key": "net_zero_target_year", "short": "Net zero", "label": "Net-zero target year",
     "explain": "Year by which the company aims to reach net-zero greenhouse gas emissions across "
                "Scopes 1, 2 and 3. If the scopes have different years, the latest one counts."},
    {"key": "interim_target", "short": "Interim target", "label": "Interim emissions target",
     "explain": "The company's nearest emissions-reduction target before net zero that covers "
                "Scope 1 and 2. 'Intensity' targets cut emissions per unit of power produced; "
                "'absolute' targets cut total tonnes."},
    {"key": "sbti_validated", "short": "SBTi", "label": "Targets validated by the SBTi",
     "explain": "Whether the Science Based Targets initiative, an independent body, has checked the "
                "company's targets against what climate science requires."},
]

# What each automatic quote-check result means, in plain English (the checks
# themselves are in src/scoring/verify.py)
QUOTE_CHECKS = {
    "exact": "The quote appears word for word on the cited page.",
    "close": "At least 80% of the quote's words appear on the cited page. This is common for "
             "tables, whose text comes out of the PDF jumbled.",
    "on page": "The quote appears word for word, but on a different page from the one Claude "
               "cited. The link goes to the page where it was found.",
    "not found": "The quote could not be matched to the report's text automatically, so this "
                 "value needs checking by hand.",
    "no quote": "There is no quote to check.",
    "not checked": "The report wasn't available when the site was built, so the quote wasn't checked.",
}


# The four results of the claim check (Module 2), as the website words them.
# The strict definitions Claude follows are in src/greenwashing/claims.py.
CLAIM_RESULTS = {
    "supported": {"short": "Backed", "label": "Backed by own figures", "tone": "success",
                  "explain": "A specific claim that a figure in the company's own reports backs up. A claim "
                             "that understates the company's progress also counts as backed, because the "
                             "check looks for overclaiming."},
    "contradicted": {"short": "Contradicted", "label": "Contradicted by own figures", "tone": "danger",
                     "explain": "A specific claim that makes the company look better than its own reported "
                                "figures show. Each one was checked by hand before going on this page."},
    "cannot_check": {"short": "Can't check", "label": "Can't be checked yet", "tone": "neutral",
                     "explain": "A specific claim the reports give no figures to test, often a promise "
                                "about the future."},
    "vague": {"short": "Vague", "label": "Vague: no detail given", "tone": "warning",
              "explain": "Green language with no figure, date or detail to check, such as 'sustainable' "
                         "or 'a leader in the energy transition'."},
}

CLAIM_TOPICS = {
    "emissions": "Emissions", "renewables": "Renewables", "coal": "Coal and fossil fuels",
    "targets": "Targets", "investment": "Green investment", "general": "General",
}

# ---------------------------------------------------------------------------
# Formatting values for display
# ---------------------------------------------------------------------------

def tonnes_short(tonnes: float) -> str:
    """150,200,000 -> '150 Mt'; 51,891,063 -> '51.9 Mt'; 220,000 -> '0.22 Mt'; 1,441 -> '1,441 t'."""
    megatonnes = tonnes / 1_000_000
    if megatonnes >= 100:
        return f"{megatonnes:,.0f} Mt"
    if megatonnes >= 10:
        return f"{megatonnes:,.1f} Mt"
    if megatonnes >= 0.01:
        return f"{megatonnes:,.2f} Mt"
    return f"{tonnes:,.0f} t"


def formatted(key: str, field: dict) -> tuple[str, str, float | None]:
    """Return (short text, full text, number for charts) for one value."""
    if key == "interim_target":
        # Some targets have no percentage, e.g. "carbon neutral by 2030"; the quote says which
        cut = f"−{field['reduction_pct']:g}%" if field["reduction_pct"] is not None else "Target"
        by = f" by {field['target_year']}" if field["target_year"] else ""
        details = [] if field["reduction_pct"] is not None else ["no reduction percentage stated"]
        if field["base_year"]:
            details.append(f"vs {field['base_year']}")
        if field["scopes_covered"]:
            word = "Scopes" if "+" in field["scopes_covered"] else "Scope"
            details.append(f"{word} {field['scopes_covered']}")
        if field["target_type"]:
            details.append(f"{field['target_type']} target")
        return f"{cut}{by}", " · ".join([f"{cut}{by}", *details]), field["reduction_pct"]

    value = field["value"]
    if key.endswith("_tco2e"):
        return tonnes_short(value), f"{value:,.0f} t CO2e", value
    if key.endswith("_per_kwh"):
        return f"{value:g} g/kWh", f"{value:g} g CO2e per kWh", value
    if key.endswith("_pct"):
        return f"{value:g}%", f"{value:g}%", value
    if isinstance(value, bool):
        return ("Yes", "Yes", None) if value else ("No", "No", None)
    return str(value), str(value), value  # years


# ---------------------------------------------------------------------------
# Sources: official URLs and page counts of the report PDFs
# ---------------------------------------------------------------------------

def load_sources() -> dict[str, dict]:
    """
    Read reports/sources.csv, keyed by PDF file name. Returns {} if the
    private reports folder isn't there (the site then shows no PDF links).
    """
    if not config.SOURCES_CSV.exists():
        print(f"Note: {config.SOURCES_CSV} not found, so the site will have no links to the PDFs.")
        return {}
    sources = {}
    with open(config.SOURCES_CSV, newline="", encoding="utf-8") as file:
        for row in csv.DictReader(file):
            file_name = row["file"].split("/")[-1]
            sources[file_name] = {"report_name": row["report_name"], "url": row["source_url"]}
    return sources


def page_count(company: str, file_name: str) -> int | None:
    """Total pages of a report PDF, if the PDF is on this computer."""
    path = config.REPORTS_DIR / company / file_name
    try:
        return len(PdfReader(path).pages) if path.exists() else None
    except Exception:
        return None


def is_pdf_link(url: str | None) -> bool:
    """True if the URL is the PDF itself, not a web page that links to it."""
    return bool(url) and ".pdf" in url.lower()


def page_link(url: str | None, page: int | None) -> str | None:
    """Link straight to a page: PDF viewers understand '#page=N' after the URL."""
    if page and is_pdf_link(url):
        return f"{url}#page={page}"
    return url or None


# ---------------------------------------------------------------------------
# Building the data
# ---------------------------------------------------------------------------

def evidence(key: str, field: dict, sources: dict) -> dict:
    """The value plus everything a reader needs to check it."""
    short, full, number = formatted(key, field)
    source = sources.get(field["source_file"], {})

    # If the checker found the quote on a different page from the one Claude
    # cited ("on page 57"), link to the page where it really is.
    check = field["quote_check"]
    link_page = field["page"]
    if check.startswith("on page "):
        link_page = int(check.removeprefix("on page "))

    return {
        "short": short,
        "full": full,
        "number": number,
        "file": field["source_file"],
        "report": source.get("report_name") or field["source_file"],
        "page": field["page"],
        "link_page": link_page,
        "url": page_link(source.get("url"), link_page),
        # False when the source is a download page (e.g. Iberdrola's), so the
        # link can't jump straight to the page
        "opens_page": is_pdf_link(source.get("url")),
        "quote": field["quote"],
        "check": check,
        # A value decided by hand (data/hand_checks.csv) shows its reason and
        # what the AI said instead of the AI's note
        "hand_checked": bool(field.get("hand_checked")),
        "reason": field.get("reason"),
        "ai_answer": field.get("ai_answer"),
        "note": None if field.get("hand_checked") else field["note"],
    }


def build_field(key: str, field: dict, sources: dict) -> dict:
    if field["conflict"]:
        return {
            "status": "conflict",
            "note": field["note"],
            "candidates": [evidence(key, candidate, sources) for candidate in field["candidates"]],
        }
    if not has_value(key, field):
        return {"status": "missing", "note": field["note"]}
    return {"status": "found", **evidence(key, field, sources)}


def build_company(company: str, results: list[dict], sources: dict) -> dict:
    combined = combine_company(company, results)
    info = COMPANIES.get(company, {"name": company, "country": None})
    reports = []
    for result in results:
        source = sources.get(result["source_file"], {})
        reports.append({
            "file": result["source_file"],
            "report": source.get("report_name") or result["source_file"],
            "url": source.get("url"),
            "pages_read": len(result["pages_sent"]),
            "pages_total": page_count(company, result["source_file"]),
        })
    return {
        "id": company,
        "name": info["name"],
        "legal_name": combined["fields"]["company_name"]["value"],
        "country": info["country"],
        "year": combined["fields"]["reporting_year"]["value"],
        "reports": reports,
        "cost_usd": combined["cost_usd"],
        "fields": {f["key"]: build_field(f["key"], combined["fields"][f["key"]], sources) for f in FIELDS},
        # The website recalculates the total when the slider moves, from these
        "score": score_company(combined["fields"]),
    }


# ---------------------------------------------------------------------------
# Module 2: checked climate claims and the credibility score
# ---------------------------------------------------------------------------

def claim_source(file_name: str | None, page: int | None, sources: dict) -> dict:
    """The report name, page and a link straight to the page, for a claim or its evidence."""
    source = sources.get(file_name, {})
    return {
        "file": file_name,
        "report": source.get("report_name") or file_name,
        "page": page,
        "url": page_link(source.get("url"), page),
        "opens_page": is_pdf_link(source.get("url")),
    }


def build_claim(claim: dict, sources: dict) -> dict:
    evidence = None
    if claim["evidence_quote"] and claim["evidence_check"] not in ("not found", "no quote"):
        evidence = {"quote": claim["evidence_quote"], "check": claim["evidence_check"],
                    **claim_source(claim["evidence_file"], claim["evidence_page"], sources)}
    return {
        "id": claim["id"],
        "result": claim["result"],
        "topic": CLAIM_TOPICS.get(claim["topic"], claim["topic"]),
        "quote": claim["quote"],
        "check": claim["quote_check"],
        **claim_source(claim["source_file"], claim["page"], sources),
        "explanation": claim["explanation"],
        "evidence": evidence,
        # Your decision, if you made one (data/claim_reviews.csv)
        "reviewed": claim["status"] in ("approved by hand", "changed by hand"),
        "changed": claim["status"] == "changed by hand",
        "ai_result": claim["ai_result"],
        "review_reason": claim["review_reason"],
        "check_note": claim["check_note"],
    }


def build_claims(sources: dict) -> dict | None:
    """Everything the Claims section needs, or None if Module 2 hasn't been run."""
    companies = score_claims()
    if not companies:
        return None
    results = [data["result"] for data in companies.values()]
    return {
        "results": [{"key": key, **CLAIM_RESULTS[key]} for key in RESULTS],
        "weight_evidence": config.CREDIBILITY_WEIGHT_EVIDENCE_PCT,
        "max_claims": config.MAX_CLAIMS_PER_COMPANY,
        "pages_read": sum(len(pages) for r in results for pages in r["pages_sent"].values()),
        "cost_usd": round(sum(r["cost_usd"] for r in results), 2),
        "awaiting_review": sum(data["credibility"]["awaiting_review"] for data in companies.values()),
        "companies": {
            company: {
                "credibility": data["credibility"],
                # Only published claims: not excluded, removed or awaiting your review
                "claims": [build_claim(claim, sources) for claim in data["claims"] if claim["published"]],
            }
            for company, data in companies.items()
        },
    }


# ---------------------------------------------------------------------------
# Headline findings (simple facts worked out from the data, no opinions)
# ---------------------------------------------------------------------------

def names(companies: list[dict]) -> str:
    """['RWE', 'E.ON', 'Enel'] -> 'RWE, E.ON and Enel'"""
    listed = [c["name"] for c in companies]
    return listed[0] if len(listed) == 1 else ", ".join(listed[:-1]) + " and " + listed[-1]


def found(companies: list[dict], key: str) -> list[dict]:
    return [c for c in companies if c["fields"][key]["status"] == "found"]


def findings(companies: list[dict]) -> list[dict]:
    """
    A few facts that stand out, each worked out from the data (no opinions).
    A finding is only added when enough companies have the value.
    """
    total = len(companies)
    out = []

    # Science-based targets
    with_data = found(companies, "sbti_validated")
    validated = [c for c in with_data if c["fields"]["sbti_validated"]["short"] == "Yes"]
    not_stated = [c for c in companies if c["fields"]["sbti_validated"]["status"] == "missing"]
    if with_data:
        out.append({
            "topic": "Science-based targets",
            "number": f"{len(validated)} of {total}",
            "text": "have emissions targets validated by the Science Based Targets initiative"
                    + (f": {names(validated)}." if validated else ".")
                    + (f" {names(not_stated)}'s report doesn't mention it." if len(not_stated) == 1 else "")
                    + (f" {names(not_stated)} don't mention it." if len(not_stated) > 1 else ""),
        })

    # Coal exit
    with_data = found(companies, "coal_phase_out_year")
    early = [c for c in with_data if c["fields"]["coal_phase_out_year"]["number"] <= 2030]
    no_year = [c for c in companies if c["fields"]["coal_phase_out_year"]["status"] == "missing"]
    if len(with_data) >= 2:
        out.append({
            "topic": "Coal",
            "number": f"{len(early)} of {total}",
            "text": "report a coal exit year of 2030 or earlier"
                    + (f": {names(early)}." if early else ".")
                    + (f" {names(no_year)} don't state a year." if len(no_year) > 1 else "")
                    + (f" {names(no_year)} doesn't state a year." if len(no_year) == 1 else ""),
        })

    # Net-zero years
    with_data = found(companies, "net_zero_target_year")
    if len(with_data) >= 2:
        years = {c["id"]: c["fields"]["net_zero_target_year"]["number"] for c in with_data}
        first, last = min(years.values()), max(years.values())
        earliest = [c for c in with_data if years[c["id"]] == first]
        latest = [c for c in with_data if years[c["id"]] == last]
        out.append({
            "topic": "Net zero",
            "number": f"{first}–{last}" if first != last else str(first),
            "text": f"Net-zero target years range from {first} ({names(earliest)}) to {last} ({names(latest)})."
                    if first != last else f"All {len(with_data)} companies with a target aim for {first}.",
        })

    # Scope 1 emissions: how far apart the highest and lowest are
    with_data = found(companies, "scope1_tco2e")
    if len(with_data) >= 2:
        ranked = sorted(with_data, key=lambda c: c["fields"]["scope1_tco2e"]["number"])
        low, high = ranked[0], ranked[-1]
        low_t, high_t = low["fields"]["scope1_tco2e"]["number"], high["fields"]["scope1_tco2e"]["number"]
        if low_t > 0:
            out.append({
                "topic": "Scope 1 emissions",
                "number": f"{high_t / low_t:,.0f}×",
                "text": f"{high['name']}'s direct emissions ({high['fields']['scope1_tco2e']['short']}) "
                        f"are {high_t / low_t:,.0f} times {low['name']}'s "
                        f"({low['fields']['scope1_tco2e']['short']}), the highest and lowest of the "
                        f"{len(with_data)} companies.",
            })

    # Green capex
    with_data = found(companies, "taxonomy_aligned_capex_pct")
    if len(with_data) >= 2:
        ranked = sorted(with_data, key=lambda c: c["fields"]["taxonomy_aligned_capex_pct"]["number"])
        low, high = ranked[0], ranked[-1]
        out.append({
            "topic": "Green capex",
            "number": f"{low['fields']['taxonomy_aligned_capex_pct']['short']}–"
                      f"{high['fields']['taxonomy_aligned_capex_pct']['short']}",
            "text": f"is the range of capital spending aligned with the EU Taxonomy, from "
                    f"{low['name']} (lowest) to {high['name']} (highest).",
        })

    return out


def claim_finding(claims: dict | None, companies: list[dict]) -> dict | None:
    """One finding from the claim check (Module 2), or None if it hasn't been run."""
    if not claims:
        return None
    name = {c["id"]: c["name"] for c in companies}
    published = [(company, claim) for company, data in claims["companies"].items() for claim in data["claims"]]
    count = {key: sum(claim["result"] == key for _, claim in published) for key in RESULTS}
    contradicted = [name.get(company, company) for company, claim in published if claim["result"] == "contradicted"]
    who = sorted(set(contradicted), key=contradicted.index)
    return {
        "topic": "Climate claims",
        "number": f"{count['contradicted']} of {len(published)}",
        "text": "headline climate claims are contradicted by the company's own figures"
                + (f" ({names([{'name': n} for n in who])})" if who else "")
                + f". {count['supported']} are backed, {count['cannot_check']} can't be checked yet "
                  f"and {count['vague']} are vague.",
    }


def coverage(companies: list[dict]) -> dict:
    """How many of the data points were found, conflicting or missing."""
    statuses = [field["status"] for c in companies for field in c["fields"].values()]
    checks = [field["check"] for c in companies for field in c["fields"].values() if field["status"] == "found"]
    return {
        "total": len(statuses),
        "found": statuses.count("found"),
        "conflict": statuses.count("conflict"),
        "missing": statuses.count("missing"),
        "quotes_verified": sum(check in ("exact", "close") for check in checks),
        "hand_checked": sum(bool(field.get("hand_checked")) for c in companies for field in c["fields"].values()),
    }


def build() -> dict:
    results = load_results()
    if not results:
        sys.exit("No extraction results found. Run python -m src.scoring.extract first.")
    sources = load_sources()

    order = list(COMPANIES)
    company_ids = sorted(results, key=lambda c: order.index(c) if c in order else len(order))
    companies = [build_company(company, results[company], sources) for company in company_ids]
    all_results = [r for company in company_ids for r in results[company]]
    now = datetime.now(timezone.utc)
    claims = build_claims(sources)

    return {
        "generated": f"{now.day} {now:%B %Y}",  # e.g. "4 December 2026"
        "reports": len(all_results),
        "pages_read": sum(len(r["pages_sent"]) for r in all_results),
        "pages_total": sum(rep["pages_total"] or 0 for c in companies for rep in c["reports"]) or None,
        "cost_usd": round(sum(r["cost_usd"] for r in all_results), 2),
        "fields": FIELDS,
        "scoring": {
            "halves": [{"key": key, "label": label} for key, label in config.SCORE_HALVES.items()],
            "default_weight_now": config.DEFAULT_WEIGHT_NOW_PCT,
            "measures": [
                {k: m[k] for k in ("key", "half", "field", "label", "short", "rule", "sources")}
                for m in config.SCORE_MEASURES
            ],
        },
        "quote_checks": QUOTE_CHECKS,
        "coverage": coverage(companies),
        "findings": findings(companies) + [f for f in [claim_finding(claims, companies)] if f],
        "companies": companies,
        "claims": claims,
    }


def main() -> None:
    data = build()
    config.DOCS_DIR.mkdir(exist_ok=True)
    text = json.dumps(data, ensure_ascii=False, indent=1)
    config.WEBSITE_DATA.write_text(
        "// Generated by src/website/build_data.py from the extraction results. Do not edit by hand.\n"
        f"window.TL_DATA = {text};\n",
        encoding="utf-8",
    )
    cov = data["coverage"]
    print(
        f"Wrote {config.WEBSITE_DATA.parent.name}/{config.WEBSITE_DATA.name}: {len(data['companies'])} companies, "
        f"{cov['found']} of {cov['total']} values found, {cov['conflict']} conflict(s), "
        f"{len(data['findings'])} headline finding(s)."
    )
    claims = data["claims"]
    if claims:
        shown = sum(len(c["claims"]) for c in claims["companies"].values())
        print(f"Claims: {shown} published for {len(claims['companies'])} companies"
              + (f"; {claims['awaiting_review']} contradicted claim(s) left off until you review them."
                 if claims["awaiting_review"] else "."))


if __name__ == "__main__":
    main()
