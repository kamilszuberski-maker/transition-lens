/*
 * Transition Lens website.
 *
 * Builds the whole page from window.TL_DATA, which lives in docs/data.js and
 * is made by:  python -m src.website.build_data
 *
 * It uses React and the Orchard design system's components (window.Orchard).
 * It's written without JSX, so the browser can run it as it is, with no build
 * step. The only difference is how elements are written:
 *     h("p", { className: "intro" }, "Hello")   is the same as   <p className="intro">Hello</p>
 *
 * Text from the data is always passed to React as plain text, never as HTML,
 * so nothing in a report can inject code into the page.
 */
(function () {
  "use strict";

  const root = document.getElementById("root");
  const DATA = window.TL_DATA;

  // If data.js is missing (the extraction hasn't been run yet), say so plainly.
  if (!window.React || !window.Orchard || !DATA) {
    const message = document.createElement("p");
    message.className = "tl-fallback";
    message.textContent = !DATA
      ? "No results yet. Run the extraction, then python -m src.website.build_data, to create docs/data.js."
      : "The page couldn't load. Please refresh.";
    root.appendChild(message);
    return;
  }

  const h = React.createElement;
  const { useState, useEffect, useRef } = React;
  const { NavBar, Hero, Button, Link, Badge, Card, TilesGrid, SegmentedControl, Select, Modal, Footer, Icon } =
    window.Orchard;

  const GITHUB_URL = "https://github.com/kamilszuberski-maker/transition-lens";
  const LINKEDIN_URL = "https://www.linkedin.com/in/kamil-szuberski2007";

  // ---------------------------------------------------------------------------
  // Small helpers
  // ---------------------------------------------------------------------------

  // Look up a data point's labels by its key, e.g. FIELD.scope1_tco2e.label
  const FIELD = {};
  DATA.fields.forEach(function (f) { FIELD[f.key] = f; });

  const COMPANY = {};
  DATA.companies.forEach(function (c) { COMPANY[c.id] = c; });

  // 8 -> "eight", so headings read naturally
  const WORDS = ["no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten"];
  function countWord(n, capital) {
    const word = n < WORDS.length ? WORDS[n] : String(n);
    return capital ? word.charAt(0).toUpperCase() + word.slice(1) : word;
  }

  // "on page 57" -> "on page", so it can be looked up in DATA.quote_checks
  function checkKind(check) {
    return check && check.indexOf("on page") === 0 ? "on page" : check;
  }

  // The badge shown for each result of the automatic quote check
  const CHECK_BADGES = {
    "exact": { tone: "success", text: "Exact quote" },
    "close": { tone: "success", text: "Close match" },
    "on page": { tone: "warning", text: "Page differs" },
    "not found": { tone: "danger", text: "Check by hand" },
    "no quote": { tone: "neutral", text: "No quote" },
    "not checked": { tone: "neutral", text: "Not checked" },
  };

  function CheckBadge(props) {
    const badge = CHECK_BADGES[checkKind(props.check)] || CHECK_BADGES["no quote"];
    return h(Badge, { tone: badge.tone }, badge.text);
  }

  // One badge that sums up a value: its quote check, a conflict, or not found
  function StatusBadge(props) {
    const field = props.field;
    if (field.status === "conflict") { return h(Badge, { tone: "warning" }, "Conflict"); }
    if (field.status === "missing") { return h(Badge, { tone: "neutral" }, "Not found"); }
    if (field.hand_checked) { return h(Badge, { tone: "accent" }, "Checked by hand"); }
    return h(CheckBadge, { check: field.check });
  }

  // "Page 123, Integrated Annual Report 2025"
  function sourceLine(ev) {
    return (ev.page ? "Page " + ev.page + ", " : "") + ev.report;
  }

  // A white panel sits on a grey section, a grey panel on a white one
  function panelClass(alt) { return alt ? "tl-panel" : "tl-panel-flat"; }

  // A page section with a heading and an optional intro line
  function Section(props) {
    return h("section", {
      id: props.id,
      className: "tl-section" + (props.alt ? " tl-section-alt" : "") + (props.className ? " " + props.className : ""),
      "aria-labelledby": props.id + "-title",
    },
      h("div", { className: "tl-inner" },
        h("div", { className: "tl-section-head" },
          h("h2", { id: props.id + "-title", className: "headline" }, props.title),
          props.intro ? h("p", { className: "intro" }, props.intro) : null),
        props.children));
  }

  // Keep track of the part of the address after "#", e.g. "#compare"
  function useHash() {
    const [hash, setHash] = useState(window.location.hash);
    useEffect(function () {
      function update() { setHash(window.location.hash); }
      window.addEventListener("hashchange", update);
      return function () { window.removeEventListener("hashchange", update); };
    }, []);
    return hash;
  }

  // ---------------------------------------------------------------------------
  // Findings
  // ---------------------------------------------------------------------------

  function Findings() {
    const findings = DATA.findings;
    if (!findings.length) { return null; }
    return h(Section, {
      id: "findings",
      className: "tl-findings",
      title: "What the reports say.",
      intro: "A few facts that stand out. Code works each one out from the values below, so you can check them the same way.",
    },
      h(TilesGrid, { columns: 2 },
        findings.map(function (finding, i) {
          // With an odd number of tiles, the first one spans the full width
          const wide = findings.length % 2 === 1 && i === 0;
          return h(Card, { key: i, variant: "tile", eyebrow: finding.topic, title: finding.number, span: wide ? 2 : 1 },
            h("p", null, finding.text));
        })));
  }

  // ---------------------------------------------------------------------------
  // Scores: out of 100, half "where they are now", half "where they're heading".
  // The points come from src/scoring/score.py; this page only re-weights the
  // two halves when the slider moves.
  // ---------------------------------------------------------------------------

  const SCORING = DATA.scoring;
  const HALF_LABEL = {};
  SCORING.halves.forEach(function (half) { HALF_LABEL[half.key] = half.label; });
  const MEASURE_BY_FIELD = {};
  SCORING.measures.forEach(function (m) { MEASURE_BY_FIELD[m.field] = m; });
  function measuresIn(half) { return SCORING.measures.filter(function (m) { return m.half === half; }); }

  // Total out of 100, with weightNow per cent on "where they are now"
  function totalScore(company, weightNow) {
    const halves = company.score.halves;
    return (weightNow / 100) * halves.now + (1 - weightNow / 100) * halves.heading;
  }

  // Companies ranked by total, highest first (ties in alphabetical order)
  function ranked(weightNow) {
    return DATA.companies.slice().sort(function (a, b) {
      return totalScore(b, weightNow) - totalScore(a, weightNow) || a.name.localeCompare(b.name);
    });
  }

  function WeightSlider(props) {
    const now = props.value;
    const heading = 100 - now;
    return h("div", { className: "tl-weight" },
      h("div", { className: "tl-weight-labels", "aria-hidden": "true" },
        h("span", null, HALF_LABEL.now + " ", h("strong", { className: "tl-num" }, now + "%")),
        h("span", null, HALF_LABEL.heading + " ", h("strong", { className: "tl-num" }, heading + "%"))),
      h("input", {
        type: "range",
        className: "tl-range",
        min: 0,
        max: 100,
        step: 10,
        value: now,
        "aria-label": "Weight on " + HALF_LABEL.now.toLowerCase(),
        "aria-valuetext": HALF_LABEL.now + " " + now + "%, " + HALF_LABEL.heading.toLowerCase() + " " + heading + "%",
        onChange: function (e) { props.onChange(Number(e.target.value)); },
      }),
      h("div", { className: "tl-weight-reset" },
        h(Button, {
          variant: "plain",
          size: "sm",
          disabled: now === SCORING.default_weight_now,
          onClick: function () { props.onChange(SCORING.default_weight_now); },
        }, "Back to " + SCORING.default_weight_now + "/" + (100 - SCORING.default_weight_now))));
  }

  function ScoreChart(props) {
    const weight = props.weight;
    return h("figure", { className: "tl-chart" },
      h("figcaption", { className: "tl-chart-head" },
        h("h3", { className: "title-4" }, "Total score"),
        h("p", { className: "callout tl-muted" }, "Out of 100, highest first. Hover over a bar to see both halves.")),
      h("ul", { className: "tl-bars" },
        ranked(weight).map(function (c) {
          const total = totalScore(c, weight);
          const halves = c.score.halves;
          const split = "Now " + Math.round(halves.now) + " · Heading " + Math.round(halves.heading);
          return h("li", { key: c.id, className: "tl-bar-row" },
            // Not a button: there is nothing to open. It can still be reached
            // with the keyboard, so the tooltip shows on focus too.
            h("div", {
              className: "tl-bar-button tl-bar-static",
              tabIndex: 0,
              "aria-label": c.name + ": " + Math.round(total) + " out of 100. " + split + ".",
            },
              h("span", { className: "tl-bar-name" }, c.name),
              h("span", { className: "tl-bar-track", "aria-hidden": "true" },
                h("span", { className: "tl-bar tl-bar-score", style: { width: "calc((100% - 88px) * " + (total / 100).toFixed(4) + ")" } }),
                h("span", { className: "tl-bar-value" }, String(Math.round(total))))),
            h("div", { className: "tl-tip", "aria-hidden": "true" },
              h("strong", null, Math.round(total) + " out of 100"),
              h("span", null, split)));
        })));
  }

  // One cell of the points table: opens the value's source and its points
  function PointsCell(props) {
    const c = props.company;
    const m = props.measure;
    const result = c.score.measures[m.key];
    return h("button", {
      type: "button",
      className: "tl-cell",
      "aria-label": c.name + ", " + m.label + ": " + Math.round(result.points) + " points" +
        (result.stated ? "" : ", not stated") + ". Show details.",
      onClick: function () { props.onOpen(c.id, m.field); },
    }, result.stated
      ? h("span", null, String(Math.round(result.points)))
      : h("span", { className: "tl-missing" }, "Not stated"));
  }

  function ScoreTable(props) {
    const weight = props.weight;
    const groups = SCORING.halves.map(function (half) {
      return { key: half.key, label: half.label, measures: measuresIn(half.key), weight: half.key === "now" ? weight : 100 - weight };
    });
    return h("div", null,
      h("div", { className: "tl-table-wrap", role: "region", "aria-label": "Points for each measure", tabIndex: 0 },
        h("table", { className: "tl-table tl-score-table" },
          h("caption", { className: "oc-sr-only" }, "Points out of 100 for each measure, by company, highest total first. Select a value to see its source."),
          h("thead", null,
            h("tr", null,
              h("th", { scope: "col", rowSpan: 2 }, "Company"),
              h("th", { scope: "col", rowSpan: 2 }, "Total"),
              groups.map(function (g) {
                return h("th", { key: g.key, scope: "colgroup", colSpan: g.measures.length + 1, className: "tl-group-head" },
                  g.label + " · " + g.weight + "%");
              })),
            h("tr", null,
              groups.map(function (g) {
                return [
                  g.measures.map(function (m) { return h("th", { key: m.key, scope: "col", title: m.label }, m.short); }),
                  h("th", { key: g.key + "-avg", scope: "col", className: "tl-half-col" }, "Average"),
                ];
              }))),
          h("tbody", null,
            ranked(weight).map(function (c) {
              return h("tr", { key: c.id },
                h("th", { scope: "row" }, c.name),
                h("td", { className: "tl-total" }, String(Math.round(totalScore(c, weight)))),
                groups.map(function (g) {
                  return [
                    g.measures.map(function (m) {
                      return h("td", { key: m.key }, h(PointsCell, { company: c, measure: m, onOpen: props.onOpen }));
                    }),
                    h("td", { key: g.key + "-avg", className: "tl-half-col" }, String(Math.round(c.score.halves[g.key]))),
                  ];
                }));
            })))),
      h("p", { className: "tl-table-key" },
        "Points out of 100. Select any value to see where it came from and how it was scored. " +
        "Not stated earns 0 points. Each half is the average of its measures. Scroll sideways on small screens."));
  }

  function ScoreRules() {
    return h("div", { className: "tl-rules" },
      SCORING.halves.map(function (half) {
        return h("div", { key: half.key },
          h("h4", { className: "body-strong" }, half.label),
          h("dl", null,
            measuresIn(half.key).map(function (m) {
              return h("div", { key: m.key, className: "tl-rule" },
                h("dt", null, m.label),
                h("dd", null, m.rule),
                m.sources.length
                  ? h("dd", { className: "tl-rule-sources" },
                    m.sources.map(function (src) {
                      return h(Link, { key: src.url, href: src.url, external: true }, src.name);
                    }))
                  : null);
            })));
      }));
  }

  function Scores(props) {
    const [weight, setWeight] = useState(SCORING.default_weight_now);
    return h(Section, {
      id: "scores",
      alt: props.alt,
      title: "Scored out of 100.",
      intro: "Half the score is where each company is now, half is where it's heading. Every point comes from a " +
        "published benchmark, and missing values earn nothing. Move the slider to change the balance.",
    },
      h("div", { className: panelClass(props.alt) },
        h(WeightSlider, { value: weight, onChange: setWeight }),
        h(ScoreChart, { weight: weight })),
      h("h3", { className: "title-3 tl-subhead" }, "Points for each measure"),
      h(ScoreTable, { weight: weight, onOpen: props.onOpen }),
      h("h3", { className: "title-3 tl-subhead" }, "How the points work"),
      h("p", { className: "body tl-rules-intro" },
        "Each measure earns 0 to 100 points on a straight line between two benchmark values. " +
        "Scope 2 and 3 emissions are shown in the data but not scored."),
      h(ScoreRules));
  }

  // ---------------------------------------------------------------------------
  // Claims: each company's most prominent climate claims, checked against its
  // own figures, and a credibility score kept separate from the ESG score.
  // Made by src/greenwashing/; this section stays hidden until that has run.
  // ---------------------------------------------------------------------------

  const CLAIMS = DATA.claims || null;
  const RESULT = {};
  if (CLAIMS) { CLAIMS.results.forEach(function (r) { RESULT[r.key] = r; }); }

  function claimsOf(companyId) { return CLAIMS.companies[companyId] || null; }

  // The companies that have claims, best credibility score first. Companies
  // without a score (e.g. still awaiting review) come last.
  function rankedByCredibility() {
    return DATA.companies
      .filter(function (c) { return claimsOf(c.id); })
      .sort(function (a, b) {
        const sa = claimsOf(a.id).credibility.score;
        const sb = claimsOf(b.id).credibility.score;
        if (sa === null || sb === null) { return (sa === null) - (sb === null) || a.name.localeCompare(b.name); }
        return sb - sa || a.name.localeCompare(b.name);
      });
  }

  function ResultBadge(props) {
    const r = RESULT[props.result];
    return h(Badge, { tone: r.tone }, r.label);
  }

  // "9 of 10 checked claims backed", the plain-English version of each half
  function evidenceText(cred) {
    return cred.tested
      ? cred.supported + " of " + cred.tested + " testable claims backed by figures"
      : "no claims could be tested";
  }
  function clarityText(cred) {
    return cred.specific + " of " + cred.claims + " claims specific";
  }
  function whole(value) { return value === null ? "–" : String(Math.round(value)); }

  function CredibilityChart() {
    const companies = rankedByCredibility();
    const unscored = companies.filter(function (c) { return claimsOf(c.id).credibility.score === null; });
    return h("figure", { className: "tl-chart" },
      h("figcaption", { className: "tl-chart-head" },
        h("h3", { className: "title-4" }, "Claim credibility"),
        h("p", { className: "callout tl-muted" },
          "Out of 100, highest first. Hover over a bar to see both halves.")),
      h("ul", { className: "tl-bars" },
        companies.filter(function (c) { return claimsOf(c.id).credibility.score !== null; }).map(function (c) {
          const cred = claimsOf(c.id).credibility;
          const split = "Evidence " + whole(cred.evidence) + " · Clarity " + whole(cred.clarity);
          return h("li", { key: c.id, className: "tl-bar-row" },
            h("div", {
              className: "tl-bar-button tl-bar-static",
              tabIndex: 0,
              "aria-label": c.name + ": " + whole(cred.score) + " out of 100. " + split + ".",
            },
              h("span", { className: "tl-bar-name" }, c.name),
              h("span", { className: "tl-bar-track", "aria-hidden": "true" },
                h("span", { className: "tl-bar tl-bar-claims", style: { width: "calc((100% - 88px) * " + (cred.score / 100).toFixed(4) + ")" } }),
                h("span", { className: "tl-bar-value" }, whole(cred.score)))),
            h("div", { className: "tl-tip", "aria-hidden": "true" },
              h("strong", null, whole(cred.score) + " out of 100"),
              h("span", null, "Evidence " + whole(cred.evidence) + ": " + evidenceText(cred)),
              h("span", null, "Clarity " + whole(cred.clarity) + ": " + clarityText(cred))));
        })),
      unscored.length
        ? h("ul", { className: "tl-chart-notes" },
          unscored.map(function (c) {
            return h("li", { key: c.id }, c.name + ": no score yet (" + claimsOf(c.id).credibility.why_no_score + ").");
          }))
        : null);
  }

  function ClaimCounts() {
    const columns = ["supported", "contradicted", "cannot_check", "vague"];
    return h("div", null,
      h("div", { className: "tl-table-wrap", role: "region", "aria-label": "Claims by result", tabIndex: 0 },
        h("table", { className: "tl-table tl-claims-table" },
          h("caption", { className: "oc-sr-only" }, "Number of claims of each kind, and the credibility score, by company."),
          h("thead", null,
            h("tr", null,
              h("th", { scope: "col" }, "Company"),
              h("th", { scope: "col" }, "Claims"),
              columns.map(function (key) { return h("th", { key: key, scope: "col", title: RESULT[key].label }, RESULT[key].short); }),
              h("th", { scope: "col", className: "tl-half-col" }, "Evidence"),
              h("th", { scope: "col", className: "tl-half-col" }, "Clarity"),
              h("th", { scope: "col" }, "Credibility"))),
          h("tbody", null,
            rankedByCredibility().map(function (c) {
              const cred = claimsOf(c.id).credibility;
              return h("tr", { key: c.id },
                h("th", { scope: "row" }, c.name),
                h("td", null, String(cred.claims)),
                columns.map(function (key) { return h("td", { key: key }, String(cred[key])); }),
                h("td", { className: "tl-half-col" }, whole(cred.evidence)),
                h("td", { className: "tl-half-col" }, whole(cred.clarity)),
                h("td", { className: "tl-total" }, cred.score !== null ? whole(cred.score)
                  : h("span", { className: "tl-missing" }, cred.awaiting_review ? "Pending" : "–")));
            })))),
      h("p", { className: "tl-table-key" },
        "Evidence: backed ÷ (backed + contradicted). Clarity: specific claims ÷ all claims. Claims that can't be " +
        "checked count as specific but not in Evidence. Scroll sideways on small screens."));
  }

  // "Page 6, Annual Report 2025", linked straight to the page where possible
  function ClaimSource(props) {
    const s = props.source;
    const text = (s.page ? "Page " + s.page + ", " : "") + s.report;
    if (!s.url) { return h("span", null, text); }
    return h(Link, { href: s.url, external: true }, s.opens_page ? text : text + " (download page)");
  }

  function ClaimCard(props) {
    const claim = props.claim;
    const ev = claim.evidence;
    return h("li", { className: "tl-claim" },
      h("div", { className: "tl-claim-head" },
        h(ResultBadge, { result: claim.result }),
        h("span", { className: "tl-muted" }, claim.topic)),
      h("blockquote", { className: "tl-ev-quote" }, "“" + claim.quote + "”"),
      h("p", { className: "tl-claim-source" }, h(ClaimSource, { source: claim })),
      h("p", { className: "tl-claim-why" }, claim.explanation),
      ev
        ? h("div", { className: "tl-claim-evidence" },
          h("p", { className: "tl-claim-label" }, "Evidence"),
          h("p", null, "“" + ev.quote + "”"),
          h("p", { className: "tl-claim-source" }, h(ClaimSource, { source: ev })))
        : null,
      claim.check_note && !claim.reviewed ? h("p", { className: "tl-ev-note" }, claim.check_note) : null,
      claim.reviewed
        ? h("div", { className: "tl-ev-hand" },
          h("p", { className: "tl-ev-hand-title" }, claim.changed ? "Changed by hand" : "Checked by hand"),
          claim.review_reason ? h("p", null, claim.review_reason) : null,
          claim.changed ? h("p", { className: "tl-muted" }, "The AI's answer was: " + RESULT[claim.ai_result].label + ".") : null)
        : null);
  }

  function ClaimBrowser() {
    const companies = rankedByCredibility();
    const [companyId, setCompanyId] = useState(companies[0].id);
    const [filter, setFilter] = useState("all");
    const data = claimsOf(companyId);
    const shown = data.claims.filter(function (claim) { return filter === "all" || claim.result === filter; });
    const options = [{ value: "all", label: "All " + data.claims.length }].concat(CLAIMS.results.map(function (r) {
      return { value: r.key, label: r.short + " " + data.credibility[r.key] };
    }));
    const company = COMPANY[companyId];

    return h("div", null,
      h("div", { className: "tl-picker" },
        h(Select, {
          label: "Company",
          value: companyId,
          onChange: function (e) { setCompanyId(e.target.value); setFilter("all"); },
          options: companies.map(function (c) { return { value: c.id, label: c.name }; }),
        })),
      h("div", { className: "tl-chart-controls" },
        h(SegmentedControl, { options: options, value: filter, onChange: setFilter, label: "Show claims" })),
      shown.length
        ? h("ul", { className: "tl-claims", "aria-label": company.name + "'s claims" },
          shown.map(function (claim) { return h(ClaimCard, { key: claim.id, claim: claim }); }))
        : h("p", { className: "tl-claims-empty tl-muted" }, "None of " + company.name + "'s claims are in this group."),
      data.credibility.awaiting_review
        ? h("p", { className: "tl-table-key" },
          data.credibility.awaiting_review + " more claim(s) marked as contradicted are being checked by hand and will appear here once checked.")
        : null);
  }

  function ClaimRules() {
    return h("div", { className: "tl-rules" },
      h("div", null,
        h("h4", { className: "body-strong" }, "The four results"),
        h("dl", null,
          CLAIMS.results.map(function (r) {
            return h("div", { key: r.key, className: "tl-rule" }, h("dt", null, r.label), h("dd", null, r.explain));
          }))),
      h("div", null,
        h("h4", { className: "body-strong" }, "The credibility score"),
        h("dl", null,
          h("div", { className: "tl-rule" },
            h("dt", null, "Evidence · " + CLAIMS.weight_evidence + "%"),
            h("dd", null, "Of the claims that could be tested against the company's own figures, the share the figures back up.")),
          h("div", { className: "tl-rule" },
            h("dt", null, "Clarity · " + (100 - CLAIMS.weight_evidence) + "%"),
            h("dd", null, "The share of claims that are specific rather than vague.")),
          h("div", { className: "tl-rule" },
            h("dt", null, "Where 'vague' comes from"),
            h("dd", null, "The idea of a 'generic environmental claim' in EU consumer law: a green claim made without " +
              "the details that back it up. That law covers advertising to consumers, not reports to investors, " +
              "so it's used here as a yardstick, not a legal test."),
            h("dd", { className: "tl-rule-sources" },
              h(Link, { href: "https://eur-lex.europa.eu/eli/dir/2024/825/oj", external: true },
                "Directive (EU) 2024/825, Empowering Consumers for the Green Transition"))))));
  }

  function Claims(props) {
    return h(Section, {
      id: "claims",
      alt: props.alt,
      title: "Climate claims, checked.",
      intro: "Claude picked up to " + CLAIMS.max_claims + " of each company's most prominent climate claims and " +
        "checked every specific one against the figures in its own reports. Every 'contradicted' result was " +
        "checked by hand. This score is separate from the one above.",
    },
      h("div", { className: panelClass(props.alt) }, h(CredibilityChart)),
      h("h3", { className: "title-3 tl-subhead" }, "Claims by result"),
      h(ClaimCounts),
      h("h3", { className: "title-3 tl-subhead" }, "Every claim, with its source"),
      h(ClaimBrowser),
      h("h3", { className: "title-3 tl-subhead" }, "How the check works"),
      h("p", { className: "body tl-rules-intro" },
        "Claude read the opening pages of each report (letters, highlights, strategy), the pages that use climate " +
        "claim words most, and the data pages used for the numbers above. Code then checked that every claim and " +
        "every piece of evidence appears, word for word, on the page cited."),
      h(ClaimRules));
  }

  // ---------------------------------------------------------------------------
  // Compare: bar chart and full table
  // ---------------------------------------------------------------------------

  const CHART_OPTIONS = [
    { value: "scope1_tco2e", label: "Scope 1" },
    { value: "scope2_market_tco2e", label: "Scope 2" },
    { value: "scope3_tco2e", label: "Scope 3" },
    { value: "scope1_intensity_gco2e_per_kwh", label: "Per kWh" },
    { value: "taxonomy_aligned_capex_pct", label: "Green capex" },
    { value: "renewable_generation_share_pct", label: "Renewables" },
  ];

  function BarChart(props) {
    const key = props.metric;
    const info = FIELD[key];
    const isPercent = key.slice(-4) === "_pct";
    const unit = isPercent ? "Per cent" : key.slice(-8) === "_per_kwh" ? "Grams of CO2e per kWh" : "Tonnes of CO2-equivalent";

    const rows = DATA.companies.map(function (c) { return { company: c, field: c.fields[key] }; });
    const found = rows
      .filter(function (r) { return r.field.status === "found" && typeof r.field.number === "number"; })
      .sort(function (a, b) { return b.field.number - a.field.number; });
    const conflicts = rows.filter(function (r) { return r.field.status === "conflict"; });
    const missing = rows.filter(function (r) { return r.field.status === "missing"; });

    // Percentages are drawn out of 100; emissions against the largest value
    const largest = Math.max.apply(null, found.map(function (r) { return r.field.number; }).concat([0]));
    const scaleMax = isPercent ? 100 : largest || 1;

    function names(list) { return list.map(function (r) { return r.company.name; }).join(", "); }

    return h("figure", { className: "tl-chart" },
      h("figcaption", { className: "tl-chart-head" },
        h("h3", { className: "title-4" }, info.label),
        h("p", { className: "callout tl-muted" },
          unit + ", latest reporting year, highest first. Select a bar to see its source.")),
      found.length
        ? h("ul", { className: "tl-bars" },
          found.map(function (r) {
            const ev = r.field;
            // The bar shares the row with its value label, so it uses at most
            // the row's width minus room for that label.
            const share = Math.max(ev.number, 0) / scaleMax;
            return h("li", { key: r.company.id, className: "tl-bar-row" },
              h("button", {
                type: "button",
                className: "tl-bar-button",
                "aria-label": r.company.name + ": " + ev.full + ". Show the source.",
                onClick: function () { props.onOpen(r.company.id, key); },
              },
                h("span", { className: "tl-bar-name" }, r.company.name),
                h("span", { className: "tl-bar-track", "aria-hidden": "true" },
                  h("span", { className: "tl-bar", style: { width: "calc((100% - 88px) * " + share.toFixed(4) + ")" } }),
                  h("span", { className: "tl-bar-value" }, ev.short))),
              h("div", { className: "tl-tip", "aria-hidden": "true" },
                h("strong", null, ev.full),
                h("span", null, sourceLine(ev))));
          }))
        : h("p", { className: "body tl-muted" }, "None of the companies' reports gave this value."),
      (conflicts.length || missing.length)
        ? h("ul", { className: "tl-chart-notes" },
          conflicts.length ? h("li", null, "Two different values found, so none is shown: " + names(conflicts) + ". See the table below.") : null,
          missing.length ? h("li", null, "Not found in the pages read: " + names(missing) + ".") : null)
        : null);
  }

  // One cell of the big table
  function Cell(props) {
    const company = props.company;
    const field = company.fields[props.fieldKey];
    const label = FIELD[props.fieldKey].label;
    let content;
    let spoken;
    if (field.status === "found") {
      const unchecked = checkKind(field.check) === "not found";
      content = [
        h("span", { key: "v" }, field.short),
        unchecked ? h(Icon, { key: "i", name: "alert", size: 14, strokeWidth: 2 }) : null,
        field.hand_checked ? h(Icon, { key: "u", name: "user", size: 14, strokeWidth: 2, className: "tl-hand-icon" }) : null,
      ];
      spoken = field.full + (unchecked ? ", quote needs checking by hand" : "") +
        (field.hand_checked ? ", decided by hand" : "");
    } else if (field.status === "conflict") {
      content = h(Badge, { tone: "warning" }, "Conflict");
      spoken = "two different values found";
    } else {
      content = h("span", { className: "tl-missing", "aria-hidden": "true" }, "—");
      spoken = "not found";
    }
    return h("button", {
      type: "button",
      className: "tl-cell",
      "aria-label": company.name + ", " + label + ": " + spoken + ". Show details.",
      onClick: function () { props.onOpen(company.id, props.fieldKey); },
    }, content);
  }

  function DataTable(props) {
    return h("div", null,
      h("div", { className: "tl-table-wrap", role: "region", "aria-label": "All values, by company", tabIndex: 0 },
        h("table", { className: "tl-table" },
          h("caption", { className: "oc-sr-only" }, "Every extracted value, by company. Select a value to see its source."),
          h("thead", null,
            h("tr", null,
              h("th", { scope: "col" }, "Company"),
              DATA.fields.map(function (f) { return h("th", { key: f.key, scope: "col", title: f.label }, f.short); }))),
          h("tbody", null,
            DATA.companies.map(function (c) {
              return h("tr", { key: c.id },
                h("th", { scope: "row" }, c.name),
                DATA.fields.map(function (f) {
                  return h("td", { key: f.key }, h(Cell, { company: c, fieldKey: f.key, onOpen: props.onOpen }));
                }));
            })))),
      h("p", { className: "tl-table-key" },
        "Select any cell to see its source. — means not found in the pages read. ",
        h(Icon, { name: "alert", size: 14, strokeWidth: 2 }),
        " means the quote couldn't be matched automatically, so the value needs checking by hand. ",
        h(Icon, { name: "user", size: 14, strokeWidth: 2, className: "tl-hand-icon" }),
        " means the value was decided by hand, with the reason given. Scroll sideways on small screens."));
  }

  function Compare(props) {
    const [metric, setMetric] = useState(CHART_OPTIONS[0].value);
    return h(Section, {
      id: "compare",
      alt: props.alt,
      title: countWord(DATA.companies.length, true) + " utilities, side by side.",
      intro: "Pick a measure to rank the companies. Every bar and value opens the page and the sentence it came from.",
    },
      h("div", { className: panelClass(props.alt) },
        h("div", { className: "tl-chart-controls" },
          h(SegmentedControl, { options: CHART_OPTIONS, value: metric, onChange: setMetric, label: "Measure to compare" })),
        h(BarChart, { metric: metric, onOpen: props.onOpen })),
      h("h3", { className: "title-3 tl-subhead" }, "All the data"),
      h(DataTable, { onOpen: props.onOpen }));
  }

  // ---------------------------------------------------------------------------
  // One company at a time
  // ---------------------------------------------------------------------------

  function Companies(props) {
    const [companyId, setCompanyId] = useState(DATA.companies[0].id);
    const company = COMPANY[companyId];
    const details = [company.legal_name || company.name, company.country, company.year ? "reporting year " + company.year : null]
      .filter(Boolean).join(" · ");

    return h(Section, {
      id: "companies",
      alt: props.alt,
      title: "One company at a time.",
      intro: "Every value for one company, with the report and page it came from.",
    },
      h("div", { className: "tl-picker" },
        h(Select, {
          label: "Company",
          value: companyId,
          onChange: function (e) { setCompanyId(e.target.value); },
          options: DATA.companies.map(function (c) { return { value: c.id, label: c.name }; }),
        })),
      h("div", { className: panelClass(props.alt) },
        h("div", { className: "tl-company-head" },
          h("h3", { className: "title-2" }, company.name),
          h("p", { className: "callout tl-muted" }, details)),
        h("ul", { className: "tl-facts" },
          DATA.fields.map(function (f) {
            const field = company.fields[f.key];
            let value = "Not found";
            let source = "Not found in the pages read";
            if (field.status === "found") {
              value = field.full;
              source = sourceLine(field);
            } else if (field.status === "conflict") {
              value = "Two values found";
              source = field.candidates.length + " different values";
            }
            return h("li", { key: f.key },
              h("button", {
                type: "button",
                className: "tl-fact",
                onClick: function () { props.onOpen(company.id, f.key); },
              },
                h("span", { className: "tl-fact-label" }, f.label, h("span", { className: "tl-fact-source" }, source)),
                h("span", { className: "tl-fact-value" + (field.status === "found" ? "" : " tl-missing") }, value),
                h("span", { className: "tl-fact-end" },
                  h(StatusBadge, { field: field }),
                  h(Icon, { name: "chevron-right", size: 16, strokeWidth: 2 }))));
          })),
        h("div", { className: "tl-sources" },
          h("h4", { className: "body-strong" }, "Reports read"),
          h("ul", null,
            company.reports.map(function (r) {
              const pages = r.pages_total ? r.pages_read + " of " + r.pages_total + " pages read" : r.pages_read + " pages read";
              return h("li", { key: r.file },
                r.url ? h(Link, { href: r.url, external: true }, r.report) : r.report,
                h("span", { className: "tl-muted" }, " (" + pages + ")"));
            })))));
  }

  // ---------------------------------------------------------------------------
  // Evidence pop-up: the value, its page, the quote and the automatic check
  // ---------------------------------------------------------------------------

  function SourceBlock(props) {
    const ev = props.ev;
    const kind = checkKind(ev.check);
    const pageMoved = kind === "on page";
    return h("div", { className: "tl-ev" },
      h("p", { className: "tl-ev-value" }, ev.full),
      h("p", { className: "tl-ev-source" }, sourceLine(ev) + (pageMoved ? " (cited by Claude)" : "")),
      ev.quote ? h("blockquote", { className: "tl-ev-quote" }, "“" + ev.quote + "”") : null,
      h("div", { className: "tl-ev-check" },
        h(CheckBadge, { check: ev.check }),
        h("span", null, DATA.quote_checks[kind] || "")),
      ev.note ? h("p", { className: "tl-ev-note" }, "Note from the extraction: " + ev.note) : null,
      // Values decided by a person: why, and what the AI said before
      ev.hand_checked
        ? h("div", { className: "tl-ev-hand" },
          h("p", { className: "tl-ev-hand-title" }, "Checked by hand"),
          h("p", null, ev.reason),
          ev.ai_answer ? h("p", { className: "tl-muted" }, "The AI's answer was: " + ev.ai_answer + ".") : null)
        : null,
      ev.url
        ? h("p", { className: "tl-ev-link" },
          h(Link, { href: ev.url, external: true },
            // Some companies only offer a download page, not a direct PDF link
            ev.opens_page && ev.link_page
              ? "Open page " + ev.link_page + " of the report"
              : "Go to the report's download page" + (ev.link_page ? " (then page " + ev.link_page + ")" : "")))
        : null);
  }

  function Evidence(props) {
    const open = props.open;
    if (!open) { return h(Modal, { open: false, title: "" }); }
    const company = COMPANY[open.companyId];
    const field = company.fields[open.fieldKey];
    const info = FIELD[open.fieldKey];

    let body;
    if (field.status === "found") {
      body = h(SourceBlock, { ev: field });
    } else if (field.status === "conflict") {
      body = h("div", null,
        h("p", { className: "body" },
          "Claude found different values in " + company.name + "'s reports. Rather than pick one, the table leaves it blank and shows each value with its quote:"),
        field.candidates.map(function (candidate, i) { return h(SourceBlock, { key: i, ev: candidate }); }));
    } else {
      body = h("div", null,
        h("p", { className: "body" }, "Not found in the pages Claude read from " + company.name + "'s reports."),
        field.note ? h("p", { className: "tl-ev-note" }, "Note from the extraction: " + field.note) : null);
    }

    // If this value counts towards the score, show its points and the rule
    const measure = MEASURE_BY_FIELD[open.fieldKey];
    const scored = measure ? company.score.measures[measure.key] : null;

    return h(Modal, {
      open: true,
      size: "md",
      title: company.name + ": " + info.label,
      onClose: props.onClose,
      actions: h(Button, { onClick: props.onClose }, "Done"),
    },
      body,
      scored
        ? h("div", { className: "tl-ev-score" },
          h("p", { className: "tl-ev-score-title" },
            "In the score: " + Math.round(scored.points) + " of 100 points" + (scored.stated ? "" : " (not stated)")),
          h("p", null, "Scored on: " + scored.detail + "."),
          h("p", { className: "tl-muted" }, measure.rule))
        : null,
      h("p", { className: "tl-ev-explain" }, info.explain));
  }

  // ---------------------------------------------------------------------------
  // Method, limits and about
  // ---------------------------------------------------------------------------

  function claimCount() {
    return Object.keys(CLAIMS.companies).reduce(function (sum, id) { return sum + CLAIMS.companies[id].claims.length; }, 0);
  }

  function Method(props) {
    const cov = DATA.coverage;
    const pages = DATA.pages_total
      ? "Keyword search picks the pages about emissions, renewables, coal, green capex and targets: " +
        DATA.pages_read.toLocaleString("en-GB") + " of " + DATA.pages_total.toLocaleString("en-GB") + " pages in total. This keeps the cost down."
      : "Keyword search picks the pages about emissions, renewables, coal, green capex and targets, which keeps the cost down.";
    const steps = [
      { title: "Collect the reports", text: DATA.reports + " official reports for the latest year, downloaded only from each company's investor relations or sustainability pages." },
      { title: "Pick the relevant pages", text: pages },
      { title: "Read them with AI", text: "Claude, Anthropic's AI model, reads those pages and returns each value in a fixed format, with its page number and the exact sentence it came from." },
      { title: "Check every quote", text: "Code looks for each quote on the cited page of the PDF. Different values from two reports are flagged as a conflict, not picked, and values that need judgement are decided by hand, with the reason shown." },
    ];

    return h(Section, {
      id: "method",
      alt: props.alt,
      title: "How it works.",
      intro: "Four steps, from PDF to the numbers on this page. The code is open on GitHub.",
    },
      h("div", { className: "tl-steps" },
        steps.map(function (step, i) {
          return h(Card, { key: i, eyebrow: "Step " + (i + 1), title: step.title }, h("p", null, step.text));
        })),
      h("h3", { className: "title-3 tl-subhead" }, "In numbers"),
      h("dl", { className: "tl-stats" },
        [
          [String(DATA.reports), "reports read"],
          [DATA.pages_read.toLocaleString("en-GB"), "pages sent to the AI"],
          [cov.found + " of " + cov.total, "values found"],
          [cov.quotes_verified + " of " + cov.found, "quotes matched on the cited page"],
          [String(cov.hand_checked), "values decided by hand, with reasons"],
          CLAIMS ? [String(claimCount()), "climate claims checked"] : null,
          ["$" + (DATA.cost_usd + (CLAIMS ? CLAIMS.cost_usd : 0)).toFixed(2), "total AI cost"],
        ].filter(Boolean).map(function (stat) {
          return h("div", { key: stat[1], className: "tl-stat" }, h("dt", null, stat[1]), h("dd", null, stat[0]));
        })),
      h("h3", { className: "title-3 tl-subhead" }, "What each measure means"),
      h("dl", { className: "tl-defs" },
        DATA.fields.map(function (f) {
          return h("div", { key: f.key }, h("dt", null, f.label), h("dd", null, f.explain));
        })));
  }

  function Limits(props) {
    const points = [
      "AI can misread a table. That's why every value links to its page and quote, and quotes that don't match are marked 'Check by hand'.",
      "These are the companies' own figures, taken as reported. Nothing here is adjusted or audited.",
      "Companies draw their boundaries differently, for example whether emissions per kWh include heat, or which Scope 3 categories they count, so compare with care.",
      "Where a report gives the figures but not the percentage or the emissions per kWh, they were worked out by hand, with the sum shown.",
      "The score is one way of weighing the data, not a verdict. Each benchmark is a judgement, so the rules and sources are listed with the scores, and you can change the weights.",
      "Scope 2 and 3 emissions are shown but not scored, because companies count them too differently to compare fairly.",
      "Interim targets are compared by their yearly pace, whether they cut total tonnes or emissions per kWh. The pace used comes from SBTi guidance published in 2020.",
      "One reporting year only. This is a student project, not investment advice.",
    ];
    if (CLAIMS) {
      // Lowest and highest credibility score, to show how close together they are
      const scores = Object.keys(CLAIMS.companies)
        .map(function (id) { return CLAIMS.companies[id].credibility.score; })
        .filter(function (s) { return s !== null; });
      if (scores.length > 1) {
        points.splice(points.length - 1, 0,
          "The credibility scores sit close together (" + whole(Math.min.apply(null, scores)) + " to " +
          whole(Math.max.apply(null, scores)) + "), because most claims either check out or can't be tested yet. " +
          "A gap of a few points between two companies means little.");
      }
      points.splice(points.length - 1, 0,
        "The claim check only uses the companies' own reports, so a claim can't be caught out if the reports leave out the figure that would contradict it. Independent data is the next stage.",
        "Claude chose up to " + CLAIMS.max_claims + " claims per company, the most prominent first. A different choice of claims could give a different credibility score.",
        "'Vague' borrows an idea from EU consumer law, which covers advertising rather than investor reports. It describes how a claim is worded, not whether the company broke any rule.");
    }
    return h(Section, { id: "limits", alt: props.alt, title: "What to keep in mind." },
      h("ul", { className: "tl-limits body" }, points.map(function (p, i) { return h("li", { key: i }, p); })));
  }

  function About(props) {
    return h("section", { id: "about", className: "tl-section" + (props.alt ? " tl-section-alt" : ""), "aria-labelledby": "about-title" },
      h("div", { className: "tl-about" },
        h("h2", { id: "about-title", className: "title-1" }, "About"),
        h("p", { className: "intro" }, "Built by Kamil Szuberski, first-year Accounting and Finance student at Durham University."),
        h("div", { className: "tl-about-links" },
          h(Link, { href: LINKEDIN_URL, external: true }, "LinkedIn"),
          h(Link, { href: GITHUB_URL, external: true }, "Code on GitHub")),
        h("p", { className: "body-strong", style: { marginTop: "var(--space-10)" } }, "Coming next"),
        h("ol", { className: "tl-roadmap body" },
          h("li", null, CLAIMS ? "Independent evidence for the claim check (EU emissions trading data)" : "A greenwashing detector"),
          h("li", null, "A net-zero progress tracker"),
          h("li", null, "A portfolio backtest"))));
  }

  // ---------------------------------------------------------------------------
  // The whole page
  // ---------------------------------------------------------------------------

  const NAV = [
    { label: "Findings", href: "#findings" },
    { label: "Scores", href: "#scores" },
    CLAIMS ? { label: "Claims", href: "#claims" } : null,
    { label: "Compare", href: "#compare" },
    { label: "Companies", href: "#companies" },
    { label: "Method", href: "#method" },
    { label: "About", href: "#about" },
  ].filter(Boolean);

  function App() {
    const hash = useHash();
    const [evidence, setEvidence] = useState(null);  // which value's pop-up is open
    const opener = useRef(null);                     // the button that opened it

    function openEvidence(companyId, fieldKey) {
      opener.current = document.activeElement;
      setEvidence({ companyId: companyId, fieldKey: fieldKey });
    }
    function closeEvidence() {
      setEvidence(null);
      // Put keyboard focus back on the button that opened the pop-up
      const button = opener.current;
      if (button && button.focus) { setTimeout(function () { button.focus({ preventScroll: true }); }, 0); }
    }

    // Stop the page behind the pop-up from scrolling
    useEffect(function () {
      document.body.style.overflow = evidence ? "hidden" : "";
    }, [evidence]);

    const n = DATA.companies.length;
    return h(React.Fragment, null,
      // The key makes the bar start fresh after each jump, which closes its
      // menu on phones once a link is chosen.
      h(NavBar, {
        key: hash,
        brand: "Transition Lens",
        brandHref: "#",
        label: "Sections",
        links: NAV.map(function (l) { return { label: l.label, href: l.href, current: l.href === hash }; }),
      }),
      h("main", null,
        h(Hero, {
          ground: "alt",
          eyebrow: "Transition Lens",
          title: "Every number, back to its page.",
          intro: countWord(n, true) + " European utilities’ climate data, read from their own reports by AI, checked against the source and scored against published benchmarks" +
            (CLAIMS ? ", with their climate claims checked against their own figures." : "."),
          actions: h(React.Fragment, null,
            h(Button, { href: "#scores" }, "See the scores"),
            h(Link, { href: "#method", chevron: true }, "How it works")),
        }),
        // Sections alternate white and grey, starting white after the grey hero
        [Findings, Scores, CLAIMS ? Claims : null, Compare, Companies, Method, Limits, About]
          .filter(Boolean)
          .map(function (Part, i) { return h(Part, { key: i, onOpen: openEvidence, alt: i % 2 === 1 }); })),
      h(Footer, {
        note: h("p", null,
          "Figures are taken from each company's latest annual or sustainability report, extracted with AI and checked automatically. Last updated " +
          DATA.generated + ". Not investment advice."),
        columns: [
          { title: "On this page", links: NAV.slice(0, 5) },
          { title: "Project", links: [{ label: "Code on GitHub", href: GITHUB_URL }, { label: "LinkedIn", href: LINKEDIN_URL }] },
        ],
        legal: "Copyright 2026 Kamil Szuberski.",
      }),
      h(Evidence, { open: evidence, onClose: closeEvidence }));
  }

  ReactDOM.createRoot(root).render(h(App));
})();
