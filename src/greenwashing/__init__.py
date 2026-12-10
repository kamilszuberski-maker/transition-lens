"""
Module 2: Greenwashing detector (claim check).

Stage 1 (this code): find each company's most prominent climate claims in
its reports and check them against its own reported figures.

  claims.py       what counts as a claim, the four results, Claude's instructions
  pages.py        which pages are sent (headline pages + Module 1's data pages)
  find_claims.py  sends the pages to Claude (shows the cost and asks first)
  review.py       automatic quote checks and your decisions (data/claim_reviews.csv)
  credibility.py  the claim credibility score and the CSV files (free)

Stage 2 (later) will add independent evidence: EU ETS verified emissions
per power plant and Ember generation data.
"""
