# Data

| Folder | What goes in it |
|---|---|
| `raw/claude_extractions/<company>/` | Claude's full answer for each PDF (JSON), including pages sent, cost and model. Never edit these by hand. |
| `raw/claim_extractions/<company>.json` | Module 2: Claude's claims for each company (JSON), with the quote checks, pages sent, cost and model. Never edit these by hand. |
| `raw/` (later) | Other untouched source data, e.g. EU ETS emissions and share prices |
| `processed/extracted.csv` | One row per company, all its PDFs combined. For every field: value, source file, page, quote, quote check, conflict flag and note |
| `processed/extracted_for_review.csv` | The same data with one row per value, for checking by hand. A conflict gets one row per report, marked `CONFLICT` |
| `processed/claims.csv` | Module 2: one row per claim, with its result, how it was decided (`status`), both quote checks and Claude's explanation |
| `processed/credibility.csv` | Module 2: one row per company: claim counts, Evidence, Clarity and the credibility score |
| `claim_reviews.csv` | Your decisions on claims (`approve`, `change` or `remove`, with a reason). Every `contradicted` claim needs one before it is published. Edit this one by hand. |

### Reading the columns

- **`_quote_check`**: `exact` or `close` means the quote was found on the
  cited page. `on page N` means the page number was wrong. `not found` means
  you should check that value by hand.
- **`_conflict`**: `True` means two of the company's reports gave different
  values (beyond rounding). The value is left empty on purpose, and the note
  lists every figure with its file and page.
- **`_note`**: unit conversions, what was found instead when a value is empty,
  other files that confirm a value, and values from reports covering an older
  year.

The processed CSVs are rebuilt from `raw/claude_extractions/` every time the
extractor runs, so **don't edit them directly**. Save your checked copy under
a different name.
