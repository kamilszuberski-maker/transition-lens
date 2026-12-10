# Transition Lens

**AI-assisted analysis of how credibly Europe's largest utilities are moving to net zero.**

Transition Lens reads the sustainability reports of eight major European
utilities, extracts the climate data that matters, and scores each company on
a transparent framework where every number can be traced back to the exact
page and sentence it came from. It then tests whether companies' climate
claims hold up against independent evidence, tracks their emissions against
their own targets, and asks whether investing in the leaders would have paid off.

**[See the results website →](https://kamilszuberski-maker.github.io/transition-lens/)**
Every value links to the page of the report it came from.

---

## Why this project?

- **Utilities are where the energy transition happens.** The same companies
  are closing coal plants and building wind and solar farms, so their
  reports show how fast decarbonisation is really moving.
- **ESG ratings disagree with each other.** Berg, Kölbel and Rigobon (2022,
  *Review of Finance*, "Aggregate Confusion") found correlations of only
  0.38–0.71 between major ESG rating providers. Investors are often handed a
  score without being able to see how it was built.
- **The data is buried.** Under the EU's new reporting rules (CSRD), key
  climate figures now sit inside annual reports of 300+ pages.

Transition Lens takes the opposite approach to a black-box rating: a small
number of clearly defined metrics, extracted with AI, each **backed by a page
number and a verbatim quote**, and combined with weights you can see and change.

## What it does

| Module | What it does | Status |
|---|---|---|
| 1. ESG scoring tool | Uses the Claude API to extract defined data points from report PDFs, then scores each company out of 100 against published benchmarks | ✅ Done |
| 2. Greenwashing detector | Finds each company's most prominent climate claims and checks them against its own reported figures (stage 1), then against independent data such as EU ETS verified emissions (stage 2) | 🟡 Stage 1 done, stage 2 planned |
| 3. Net-zero tracker | Compares reported emissions over time with each company's stated target pathway | ⚪ Planned |
| 4. Portfolio screener & backtest | Compares a "green" portfolio of top-scoring utilities with an equal-weight portfolio and a benchmark (return, volatility, Sharpe ratio, max drawdown) | ⚪ Planned |

## Key findings

From each company's 2025 annual or sustainability report. Every figure links
to its page and quote on the
[results website](https://kamilszuberski-maker.github.io/transition-lens/#findings).

- **7 of 8** have emissions targets validated by the Science Based Targets
  initiative (SBTi): RWE, E.ON, Iberdrola, Enel, ENGIE, Ørsted and EDP.
  PGE's report doesn't mention the SBTi.
- **6 of 8** report a coal exit year of 2030 or earlier (or have already
  left coal): RWE, E.ON, Iberdrola, ENGIE, Ørsted and EDP. Enel and PGE don't
  state a year.
- **2040–2050:** net-zero target years range from 2040 (RWE, Iberdrola, Enel,
  Ørsted and EDP) to 2050 (E.ON and PGE).
- **283×:** PGE's direct (Scope 1) emissions of 52.2 Mt are 283 times
  Ørsted's 0.18 Mt, the highest and lowest of the eight.
- **42.9%–99%** of capital spending is aligned with the EU Taxonomy, from PGE
  (lowest) to Ørsted (highest).
- **2 of 158** headline climate claims are contradicted by the company's own
  figures, both confirmed by hand: Iberdrola calls its total production of
  129,043 GWh "renewable production" (its renewable output was 88,190 GWh),
  and Ørsted's DKK 58,698m of green capex is more than its total capex of
  DKK 58,506m. 65 claims are backed, 62 can't be checked yet (mostly promises
  about the future) and 29 are vague.

76 of the 80 values were found, and the quote behind every one of them was
matched on the cited page: 72 word for word and 4 as close matches (tables
whose text comes out of the PDF jumbled). 18 of them were decided by hand,
with the page, quote and reason in [`data/hand_checks.csv`](data/hand_checks.csv),
mostly emissions per kWh and renewable shares that the reports give as raw
figures rather than as a ready-made number.

## Scores

Each company is scored out of 100: half for **where it is now** (emissions
per kWh, renewable share, green capex) and half for **where it's heading**
(net-zero year, interim target pace, coal exit, SBTi validation). Every
measure earns 0–100 points against a published benchmark, and anything a
report doesn't state earns 0 points.

| Rank | Company | Score | Now | Heading |
|---|---|---|---|---|
| 1 | Ørsted | **99** | 99 | 100 |
| 2 | EDP | **93** | 87 | 100 |
| 3 | Iberdrola | **90** | 81 | 100 |
| 4 | RWE | **73** | 45 | 100 |
| 5 | Enel | **70** | 70 | 70 |
| 6 | E.ON | **70** | 62 | 77 |
| 7 | ENGIE | **69** | 52 | 85 |
| 8 | PGE | **14** | 16 | 13 |

RWE shows why the two halves are kept apart: its power stations still emit
415 g of CO2 per kWh (0 points now), but its targets are among the strongest
(100 points heading). On the website a slider changes the balance between
the halves, and every point opens the value and the page it came from.

| Measure | 100 points | 0 points | Benchmark source |
|---|---|---|---|
| Emissions per kWh (Scope 1) | 0 g CO2e | 213 g or more | Average EU power in 2024: [Ember](https://ember-energy.org/latest-insights/european-electricity-review-2025/five-years-of-progress/) |
| Renewable share of generation | 100% | 0% | Points = the % |
| Green capex (EU Taxonomy) | 100% | 0% | Points = the %: [EU Taxonomy](https://eur-lex.europa.eu/eli/reg/2020/852/oj) |
| Net-zero year | 2040 or earlier | 2060 or later (2050 = 50) | Power sector at net zero by 2040: [IEA](https://www.iea.org/reports/achieving-net-zero-electricity-sectors-in-g7-members/executive-summary); 2050 is the EU's legal minimum: [European Climate Law](https://eur-lex.europa.eu/eli/reg/2021/1119/oj) |
| Interim target pace | 7.6% a year or faster | 0% a year | A 76% cut in emissions per kWh from 2020 to 2030: [SBTi guidance for utilities (2020)](https://archive.wbcsd.org/contentwbc/download/9739/147091/1) |
| Coal exit year | 2030 or earlier | 2040 or later | Coal power out of advanced economies by 2030, everywhere by 2040: [IEA Net Zero by 2050](https://www.iea.org/reports/net-zero-by-2050) |
| SBTi-validated targets | Yes | No | |

Points fall in a straight line between the two benchmark values, and the
measures within each half count equally. Scope 2 and 3 emissions are shown
but not scored, because companies count them too differently. The numbers
are in [`src/config.py`](src/config.py) and the scores in
[`data/processed/scores.csv`](data/processed/scores.csv).

## Screenshots

**Scored out of 100.** A slider sets the balance between "now" and
"heading", and the table shows the points behind every score.

![The scores section: a slider set to 50/50, bars ranking the eight utilities from Ørsted (99) to PGE (14), and a table of points for each of the seven measures](docs/screenshots/website-scores.png)

**Compare the companies.** Pick a measure to rank all eight.

![Bar chart ranking the eight utilities by Scope 1 emissions, from PGE at 52.2 Mt to Ørsted at 0.18 Mt](docs/screenshots/website-compare.png)

**Every value links to its source.** Selecting a value shows the page, the
exact quote, the result of the automatic quote check and a link to that page
of the official PDF.

<img src="docs/screenshots/website-evidence.png" width="560" alt="Pop-up for RWE's Scope 1 emissions: 51,891,063 t CO2e, page 116 of the Annual Report 2025, with the exact quote, an 'Exact quote' check and a link to the page">

---

## How the extraction works (Module 1, part 1)

```
reports/<company>/*.pdf  (one or more reports per company, 100–400 pages each)
    │
    │ 1. Free local keyword search picks the ~20–30 most relevant pages of each PDF
    ▼
Claude Opus 5.5 reads those pages as PDF pages (tables and charts intact)
    │
    │ 2. Returns structured JSON per PDF: value + page + verbatim quote + note
    ▼
Automatic quote check against the text of each cited page
    │
    │ 3. Flags any quote that can't be found on the page it cites
    ▼
Combine each company's PDFs (plain Python, no AI)
    │
    │ 4. Agreeing values are kept with their source file;
    │    disagreeing values are left empty and flagged as conflicts
    ▼
data/processed/extracted.csv
```

Design choices that keep the data trustworthy and the costs low:

- **Null, not guesses.** If a report doesn't state a value, it is recorded as
  empty, never estimated.
- **Strict definitions.** If a report only gives a close relative of a metric
  (e.g. renewable share of installed *capacity* instead of *generation*), the
  value stays empty and a note records what was found instead, so companies
  are compared like for like.
- **Evidence for every value.** Each value comes with its source file, PDF
  page number and a short verbatim quote, and the quote is automatically
  checked against that page's text.
- **Conflicts are flagged, not resolved.** When a company publishes several
  reports (e.g. an annual report and a factbook), each is extracted
  separately. If they disagree by more than rounding (1% for emissions,
  0.5 percentage points for percentages; years and yes/no must match
  exactly), the value is left empty and every figure is listed with its
  source for a human to decide. Reports covering an older year are noted
  but not compared.
- **Cost control.** Only relevant pages are sent; the cost is estimated (for
  free) and confirmed before every run; results are saved, so no report is
  ever paid for twice.

### Data points extracted

| Field | Definition |
|---|---|
| Company name, reporting year | Year = the financial year the data covers, not the publication year |
| Scope 1 emissions (tCO2e) | Gross Scope 1 GHG emissions, whole group |
| Scope 2 emissions (tCO2e) | Market-based method only |
| Scope 3 emissions (tCO2e) | Total of all reported categories |
| Emissions per kWh (g CO2e/kWh) | Scope 1 emissions per kWh generated (added by hand for 2025; extracted by AI in future runs) |
| Renewable share of generation (%) | Share of electricity *output*; capacity shares don't count |
| Coal phase-out year | Committed exit year (or the year already exited) |
| Taxonomy-aligned capex (%) | EU Taxonomy CapEx KPI; own "green capex" definitions don't count |
| Net-zero target year | With the scopes covered noted |
| Interim target | Split into target year, % reduction, base year, scopes, absolute vs intensity |
| SBTi-validated | Whether targets are validated by the Science Based Targets initiative |

Full definitions: [`src/scoring/fields.py`](src/scoring/fields.py).

## Companies covered

| Company | Country |
|---|---|
| RWE | Germany |
| E.ON | Germany |
| Iberdrola | Spain |
| Enel | Italy |
| Engie | France |
| Ørsted | Denmark |
| EDP | Portugal |
| PGE | Poland |

The sample runs from one of Europe's most coal-dependent utilities to some of
its most renewables-focused, which is a useful test of whether the scoring
framework can tell them apart.

## Limitations

- **AI extraction can make mistakes.** That's why every value carries its page
  and quote, and 18 values were decided by hand, each with its reason.
- **The score is one way of weighing the data, not a verdict.** Each
  benchmark is a judgement, which is why the rules and sources are published
  and the weights can be changed. Interim targets are compared by their
  yearly pace, whether they cut total tonnes or emissions per kWh, and the
  SBTi pace used comes from guidance published in 2020.
- **Companies draw their boundaries differently**, for example whether
  emissions per kWh include heat (ENGIE, PGE) or which Scope 3 categories
  they count.
- **Reports are self-reported.** Module 2's first stage checks claims against
  the companies' own figures; its second stage will add independent data
  (EU ETS verified emissions) for this reason.
- **Page selection uses keywords**, so a figure described in unusual wording
  could be missed. Empty values are worth checking by hand.
- **One reporting year so far.** Module 3 will add the time series.

---

## Getting started

You need Python 3.10 or newer and an
[Anthropic API key](https://console.anthropic.com).

```bash
git clone https://github.com/kamilszuberski-maker/transition-lens.git
cd transition-lens
python -m venv .venv
source .venv/bin/activate        # on Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env             # then open .env and paste your API key
```

Put the report PDFs in `reports/`, one folder per company:

```
reports/
├── eon/
│   ├── Integrated_Annual_Report_2025.pdf
│   ├── Sustainability_Factbook_2025.pdf
│   └── Green_Financing_Report_2025.pdf
├── rwe/
│   └── Annual_Report_2025.pdf
└── ...
```

The whole `reports/` folder is ignored by git, so the PDFs are never
committed. (The originals live in a separate private repository; cloning it
into this folder recreates the layout above.) Then:

```bash
python -m src.scoring.extract --estimate      # estimated cost, sends nothing (free)
python -m src.scoring.extract --company eon   # extract one company (all its PDFs)
python -m src.scoring.extract --all           # extract every company
```

Each run shows the estimated cost and asks you to type `yes` before anything
is sent to Claude. Settings such as the model, prices and search keywords are
in [`src/config.py`](src/config.py).

## Values checked by hand

Some values need a judgement the AI can't make reliably, for example when a
company has one net-zero year for Scopes 1 and 2 and a later one for Scope 3,
or when a report gives the generation figures but not the renewable share.
Emissions per kWh were also added this way, because the first AI run didn't
ask for them (future runs will).
These decisions are recorded in [`data/hand_checks.csv`](data/hand_checks.csv),
one row per value, with the page, the exact quote and the reason. The code
checks each quote against the PDF and applies the decisions when it builds the
CSV files and the website, where they are marked "Checked by hand" next to the
AI's original answer. After editing the file, rebuild (free):

```bash
python -m src.scoring.extract --rebuild-csv
python -m src.scoring.score
python -m src.website.build_data
```

## The claim check (Module 2)

Stage 1 looks at what the companies **say** about their climate performance
and checks it against what their own reports **show**.

1. **Pick the pages.** For each report: up to 20 pages where headline claims
   live (the opening pages with the CEO's letter, highlights and strategy,
   plus the pages that use claim words such as "on track", "net zero" or
   "green energy" most), together with the data pages Module 1 read. All of a
   company's reports go to Claude in one request, so a claim in one report
   can be checked against figures in another.
2. **Find and sort the claims.** Claude picks up to 20 of the most prominent
   climate claims per company, in order of prominence (not favouring either
   type), and sorts each one:

   | Result | Meaning |
   |---|---|
   | Backed by own figures | A specific claim that a figure in the company's own reports backs up. A claim that *understates* the company's progress also counts as backed, because the check looks for overclaiming |
   | Contradicted by own figures | A specific claim that makes the company look better than its own figures show, e.g. "on track" while the cut so far is behind a straight line to the target |
   | Can't be checked yet | A specific claim the reports give no figures to test, often a promise about the future |
   | Vague | Green language with no figure, date or detail to check, following the idea of a "generic environmental claim" in [Directive (EU) 2024/825](https://eur-lex.europa.eu/eli/dir/2024/825/oj) |

3. **Check every quote.** Code looks for each claim, and each piece of
   evidence, word for word on the cited page. A claim that can't be found is
   left out; a verdict whose evidence can't be found becomes "can't be
   checked".
4. **Review by hand.** Every "contradicted" verdict waits for a person's
   decision in [`data/claim_reviews.csv`](data/claim_reviews.csv) (approve,
   change or remove, with a reason) before it is published.

**First run (December 2026):** 159 claims for $6.75. Claude marked six as
contradicted, and every one was checked on its page by hand. Its figures were
right each time, but only two were real overclaims (Iberdrola and Ørsted).
Two understated the company's own progress (Enel, EDP) and now count as
backed, one was a typo for 2040 that duplicated another claim (Enel, removed),
and one could be read two ways (E.ON, now "can't be checked"). One ENGIE claim
that the word-for-word check missed, because Claude's copy dropped two
spaces, was put back by hand. The credibility scores range from 85
(Iberdrola) to 93 (EDP): close together, so small gaps mean little.

**Claim credibility score (out of 100)**, shown separately from the ESG score:

- **Evidence (50%)**: backed ÷ (backed + contradicted). Claims that can't be
  checked don't count either way.
- **Clarity (50%)**: specific claims ÷ all claims, i.e. the share that aren't
  vague.

A company gets no score while one of its "contradicted" claims is awaiting
review, or if none of its claims can be tested against a figure.

The EU directive covers advertising to consumers, not reports to investors,
so "vague" is used as a yardstick for how a claim is worded, not as a legal
test. Run it (it shows the exact cost and asks for `yes` first; about $8–10
for all eight companies):

```bash
python -m src.greenwashing.find_claims --estimate   # exact cost, sends nothing (free)
python -m src.greenwashing.find_claims --all        # find and check the claims
python -m src.greenwashing.credibility              # after reviewing: scores and CSVs (free)
python -m src.website.build_data                    # adds the Claims section to the website
```

## The results website

The website in [`docs/`](docs/) shows the scores and the extracted data:
headline facts, the scores with a weight slider, the claim check (credibility
scores and every claim with its source and evidence), a chart and table
comparing the companies, and a pop-up for every value with its page, the exact
quote, the result of the automatic quote check and the points it earns. It uses
the Orchard design system and is published free with GitHub Pages
(Settings → Pages → Deploy from a branch → `main`, folder `/docs`).

After an extraction, refresh the site's data (free, no API calls):

```bash
python -m src.website.build_data   # writes docs/data.js from the saved results
```

Then commit and push `docs/data.js`. To preview the site on your computer,
run `python -m http.server --directory docs` and open http://localhost:8000.

## Project structure

```
transition-lens/
├── src/
│   ├── config.py           settings: model, prices, page-selection keywords
│   ├── scoring/            Module 1: extraction and scoring
│   │   ├── extract.py      main script
│   │   ├── fields.py       what to extract, definitions, instructions for Claude
│   │   ├── pdf_pages.py    finds and cuts out the relevant pages
│   │   ├── verify.py       checks each quote against the cited page
│   │   ├── combine.py      merges each company's PDFs, flags conflicts
│   │   ├── hand_checks.py  applies the values decided by hand
│   │   └── score.py        scores each company out of 100
│   ├── website/
│   │   └── build_data.py   turns the results into the website's data file
│   ├── greenwashing/       Module 2: the claim check
│   │   ├── find_claims.py  main script
│   │   ├── claims.py       what counts as a claim, the four results, instructions for Claude
│   │   ├── pages.py        picks the headline and data pages
│   │   ├── review.py       quote checks and your decisions on claims
│   │   └── credibility.py  the claim credibility score
│   ├── netzero/            Module 3
│   └── portfolio/          Module 4
├── docs/                   the results website (GitHub Pages)
│   ├── index.html, app.js, site.css   the page
│   ├── data.js             the results (made by build_data.py)
│   ├── orchard/            Orchard design system styles and components
│   └── vendor/             React (MIT licence)
├── app/                    reserved (the scores are on the website)
├── data/
│   ├── hand_checks.csv     values decided by hand, with reasons
│   ├── claim_reviews.csv   decisions on claims, with reasons
│   ├── raw/                Claude's raw answers, later other source data
│   └── processed/          extracted.csv, the review file, scores.csv, claims.csv, credibility.csv
└── reports/<company>/      report PDFs (ignored by git, never uploaded)
```

## Roadmap

- [x] Project setup
- [x] Module 1a: AI extraction with page-level evidence
- [x] Module 1b: transparent, configurable scoring framework
- [x] Results website, v1 (extracted data with sources)
- [x] Add scores to the website
- [x] Module 2, stage 1 code: claims checked against the companies' own figures
- [x] Module 2, stage 1: first run, review and website section
- [ ] Module 2, stage 2: independent evidence (EU ETS verified emissions, Ember)
- [ ] Module 3: net-zero tracker
- [ ] Module 4: portfolio screener and backtest

---

## About

Built by Kamil Szuberski, first-year Accounting and Finance student, Durham University.
[LinkedIn](https://www.linkedin.com/in/kamil-szuberski2007)

_This is an independent student project for learning purposes, not investment advice._
