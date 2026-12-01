# Data

| Folder | What goes in it |
|---|---|
| `raw/claude_extractions/` | Claude's full answer for each report (JSON), including pages sent, cost and model. Never edit these by hand. |
| `raw/` (later) | Other untouched source data, e.g. EU ETS emissions and share prices |
| `processed/extracted.csv` | One row per company: every value with its page, quote, quote check and note |
| `processed/extracted_for_review.csv` | The same data with one row per value, for checking by hand |

The processed CSVs are rebuilt from `raw/claude_extractions/` every time the
extractor runs, so **don't edit them directly**. Save your checked copy under
a different name.
