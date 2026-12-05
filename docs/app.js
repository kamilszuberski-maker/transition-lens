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
  // Compare: bar chart and full table
  // ---------------------------------------------------------------------------

  const CHART_OPTIONS = [
    { value: "scope1_tco2e", label: "Scope 1" },
    { value: "scope2_market_tco2e", label: "Scope 2" },
    { value: "scope3_tco2e", label: "Scope 3" },
    { value: "taxonomy_aligned_capex_pct", label: "Green capex" },
    { value: "renewable_generation_share_pct", label: "Renewables" },
  ];

  function BarChart(props) {
    const key = props.metric;
    const info = FIELD[key];
    const isPercent = key.slice(-4) === "_pct";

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
          (isPercent ? "Per cent" : "Tonnes of CO2-equivalent") + ", latest reporting year, highest first. Select a bar to see its source.")),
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
      alt: true,
      title: countWord(DATA.companies.length, true) + " utilities, side by side.",
      intro: "Pick a measure to rank the companies. Every bar and value opens the page and the sentence it came from.",
    },
      h("div", { className: "tl-panel" },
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
      h("div", { className: "tl-panel-flat" },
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

    return h(Modal, {
      open: true,
      size: "md",
      title: company.name + ": " + info.label,
      onClose: props.onClose,
      actions: h(Button, { onClick: props.onClose }, "Done"),
    },
      body,
      h("p", { className: "tl-ev-explain" }, info.explain));
  }

  // ---------------------------------------------------------------------------
  // Method, limits and about
  // ---------------------------------------------------------------------------

  function Method() {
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
      alt: true,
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
          ["$" + DATA.cost_usd.toFixed(2), "total AI cost"],
        ].map(function (stat) {
          return h("div", { key: stat[1], className: "tl-stat" }, h("dt", null, stat[1]), h("dd", null, stat[0]));
        })),
      h("h3", { className: "title-3 tl-subhead" }, "What each measure means"),
      h("dl", { className: "tl-defs" },
        DATA.fields.map(function (f) {
          return h("div", { key: f.key }, h("dt", null, f.label), h("dd", null, f.explain));
        })));
  }

  function Limits() {
    const points = [
      "AI can misread a table. That's why every value links to its page and quote, and quotes that don't match are marked 'Check by hand'.",
      "These are the companies' own figures, taken as reported. Nothing here is adjusted or audited.",
      "Companies draw their boundaries differently, for example in which Scope 3 categories they count, so compare with care.",
      "The renewable share is only shown when a report states it as a percentage. It isn't worked out from other figures.",
      "One reporting year only, and no scores yet: a transparent scoring framework is the next step.",
      "This is a student project, not investment advice.",
    ];
    return h(Section, { id: "limits", title: "What to keep in mind." },
      h("ul", { className: "tl-limits body" }, points.map(function (p, i) { return h("li", { key: i }, p); })));
  }

  function About() {
    return h("section", { id: "about", className: "tl-section tl-section-alt", "aria-labelledby": "about-title" },
      h("div", { className: "tl-about" },
        h("h2", { id: "about-title", className: "title-1" }, "About"),
        h("p", { className: "intro" }, "Built by Kamil Szuberski, first-year Accounting and Finance student at Durham University."),
        h("div", { className: "tl-about-links" },
          h(Link, { href: LINKEDIN_URL, external: true }, "LinkedIn"),
          h(Link, { href: GITHUB_URL, external: true }, "Code on GitHub")),
        h("p", { className: "body-strong", style: { marginTop: "var(--space-10)" } }, "Coming next"),
        h("ol", { className: "tl-roadmap body" },
          h("li", null, "A transparent ESG scoring framework"),
          h("li", null, "A greenwashing detector"),
          h("li", null, "A net-zero progress tracker"),
          h("li", null, "A portfolio backtest"))));
  }

  // ---------------------------------------------------------------------------
  // The whole page
  // ---------------------------------------------------------------------------

  const NAV = [
    { label: "Findings", href: "#findings" },
    { label: "Compare", href: "#compare" },
    { label: "Companies", href: "#companies" },
    { label: "Method", href: "#method" },
    { label: "About", href: "#about" },
  ];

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
          intro: countWord(n, true) + " European utilities’ climate data, read from their own reports by AI and checked against the source.",
          actions: h(React.Fragment, null,
            h(Button, { href: "#compare" }, "Compare the companies"),
            h(Link, { href: "#method", chevron: true }, "How it works")),
        }),
        h(Findings),
        h(Compare, { onOpen: openEvidence }),
        h(Companies, { onOpen: openEvidence }),
        h(Method),
        h(Limits),
        h(About)),
      h(Footer, {
        note: h("p", null,
          "Figures are taken from each company's latest annual or sustainability report, extracted with AI and checked automatically. Last updated " +
          DATA.generated + ". Not investment advice."),
        columns: [
          { title: "On this page", links: NAV.slice(0, 4) },
          { title: "Project", links: [{ label: "Code on GitHub", href: GITHUB_URL }, { label: "LinkedIn", href: LINKEDIN_URL }] },
        ],
        legal: "Copyright 2026 Kamil Szuberski.",
      }),
      h(Evidence, { open: evidence, onClose: closeEvidence }));
  }

  ReactDOM.createRoot(root).render(h(App));
})();
