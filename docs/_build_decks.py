"""Builds the two architecture decks + the 3-slide demo-cases deck from the visual-explainer slide template (engine copied as is).

    python3 docs/_build_decks.py
-> docs/architecture-deck.html (6 slides), docs/architecture-2-slides.html (2 slides),
   docs/demo-cases-3-slides.html (3 slides: demo, personas, the 3 demo questions)
"""
from pathlib import Path

TEMPLATE = Path.home() / ".claude/plugins/cache/visual-explainer-marketplace/visual-explainer/0.12.0/templates/slide-deck.html"
OUT = Path(__file__).parent
tpl = TEMPLATE.read_text()

# ------------------------------------------------------------------ pieces of the template
head_end = tpl.index("<style>")
engine_css = tpl[tpl.index("  /* ===== ENGINE ===== */"):tpl.index("  /* ===== SKIN: restyle freely ===== */")]
script = tpl[tpl.index("<script>\n  // ===== DELIVERY CHECK"):tpl.index("</body>")]

FONTS = ('<link rel="preconnect" href="https://fonts.googleapis.com">\n'
         '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>\n'
         '<link href="https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@500;600&'
         'family=IBM+Plex+Sans:wght@400;500;600&display=swap" rel="stylesheet">')

TOKENS = """
  :root {
    color-scheme: light dark;
    --font-display: 'IBM Plex Sans', 'Segoe UI', sans-serif;
    --font-body: 'IBM Plex Sans', 'Segoe UI', sans-serif;
    --font-mono: 'IBM Plex Mono', ui-monospace, monospace;
    --bg: #f2f6fa; --surface: #ffffff; --border: #d6e0ea; --border-bright: #818f9e;
    --text: #0f1a26; --text-dim: #4d6074; --accent: #a34700; --accent-dim: rgba(163,71,0,.13);
    --ok: #1c7443; --warn: #776300; --risk: #b0341e; --info: #145f99;
    --node-top: var(--surface); --lift: rgb(18 22 20 / .12); --halo: 22%;
  }
  @media (prefers-color-scheme: dark) {
    :root {
      --bg: #0d1520; --surface: #132031; --border: #22324a; --border-bright: #596b87;
      --text: #e3ecf5; --text-dim: #92a6bb; --accent: #ffb547; --accent-dim: rgba(255,181,71,.14);
      --ok: #6fd3a0; --warn: #e8d36a; --risk: #ff7b6b; --info: #7cc0f0;
      --node-top: color-mix(in srgb, var(--text) 7%, var(--surface)); --lift: rgb(0 0 0 / .45); --halo: 32%;
    }
  }
  * { margin: 0; padding: 0; box-sizing: border-box; }
  body { font-family: var(--font-body); color: var(--text); background: var(--bg); overflow: hidden;
         -webkit-font-smoothing: antialiased; font-kerning: normal; font-synthesis: none; }
  ::selection { background: var(--accent-dim); }
"""

SKIN = """
  /* ===== SKIN: Blueprint register ===== */
  .slide { background-image: linear-gradient(color-mix(in srgb, var(--border) 50%, transparent) 1px, transparent 1px),
           linear-gradient(90deg, color-mix(in srgb, var(--border) 50%, transparent) 1px, transparent 1px);
           background-size: 24px 24px; }
  .slide__hero { font: 600 clamp(44px, 6.4vw, 92px)/1.02 var(--font-display); letter-spacing: -.035em; text-wrap: balance; max-width: 18ch; }
  .slide__heading { font: 600 clamp(26px, 3.1vw, 44px)/1.1 var(--font-display); letter-spacing: -.015em; text-wrap: balance; max-width: 40ch; }
  .slide__body { font-size: clamp(18px, 1.7vw, 22px); line-height: 1.45; color: var(--text-dim); max-width: 60ch; text-wrap: pretty; }
  .slide__label { display: flex; align-items: center; gap: 10px; font: 600 clamp(12px, 1.1vw, 14px) var(--font-mono); letter-spacing: .08em; text-transform: uppercase; color: var(--accent); }
  .slide__label::before { content: ''; width: 28px; height: 2px; background: var(--accent); }
  .slide__meta { display: flex; flex-wrap: wrap; gap: 24px; padding-top: 16px; border-top: 1px solid var(--border); font: 500 clamp(12px, 1.1vw, 14px) var(--font-mono); color: var(--text-dim); }
  .slide--title { justify-content: flex-end; }
  .slide--title .slide__body { max-width: 52ch; }

  /* figure frame + diagram kit at slide scale */
  .frame { position: relative; background: radial-gradient(circle at 1px 1px, color-mix(in srgb, var(--text) 13%, transparent) 1px, transparent 1.5px) 0 0 / 20px 20px, var(--bg);
           border: 1px solid var(--border); border-radius: 4px; padding: clamp(10px, 1.6vh, 20px); overflow-x: auto; }
  .ve-svg { display: block; width: 100%; height: auto; max-height: 56dvh; font-family: var(--font-body); }
  figcaption { margin-top: 10px; font-size: clamp(14px, 1.25vw, 17px); color: var(--text-dim); line-height: 1.4; max-width: 110ch; }
  figcaption b { font: 600 .9em var(--font-mono); color: var(--text); margin-right: 6px; }
  .ve-n .sh { fill: url(#ve-node); stroke: var(--border-bright); stroke-width: 2; filter: drop-shadow(0 6px 14px var(--lift)); }
  .ve-n .lid { fill: var(--node-top); }
  .ve-n.is-key .sh { fill: color-mix(in srgb, var(--accent) 11%, var(--surface)); stroke: var(--accent); stroke-width: 2.5; filter: drop-shadow(0 0 16px color-mix(in srgb, var(--accent) var(--halo), transparent)); }
  .ve-n.is-mock .sh { stroke-dasharray: 7 5; }
  .ve-n.is-risk .sh { stroke: var(--risk); stroke-width: 2.5; fill: color-mix(in srgb, var(--risk) 8%, var(--surface)); }
  .ve-n text { fill: var(--text); text-anchor: middle; dominant-baseline: central; font-weight: 600; font-size: 24px; }
  .ve-n .sub { fill: var(--text-dim); font: 500 16px var(--font-mono); }
  .ve-e { fill: none; stroke: var(--text-dim); stroke-width: 2.5; marker-end: url(#ve-ah); }
  .ve-e.is-hot { stroke: var(--accent); stroke-width: 3.5; filter: drop-shadow(0 0 5px color-mix(in srgb, var(--accent) 55%, transparent)); }
  .ve-e.is-async { stroke-dasharray: 7 6; }
  .ve-e.is-risk { stroke: var(--risk); }
  .ve-el { fill: var(--text-dim); font: 500 18px var(--font-mono); text-anchor: middle; paint-order: stroke; stroke: var(--bg); stroke-width: 6px; stroke-linejoin: round; }
  .ve-el.l { text-anchor: end; } .ve-el.r { text-anchor: start; }
  .ve-zone { fill: none; stroke: var(--border-bright); stroke-width: 1.5; stroke-dasharray: 6 6; }
  .ve-zone-l { fill: var(--text-dim); font: 600 15px var(--font-mono); letter-spacing: .06em; }
  .kind { stroke: none; } .kind.native { fill: var(--info); } .kind.config { fill: var(--warn); } .kind.custom { fill: var(--accent); } .kind.mock { fill: none; stroke: var(--border-bright); stroke-width: 2; stroke-dasharray: 3 3; }
  .ve-co circle { fill: var(--surface); stroke: var(--accent); stroke-width: 2; }
  .ve-co text { fill: var(--accent); font: 600 17px var(--font-mono); text-anchor: middle; dominant-baseline: central; }
  .legend { display: inline-flex; flex-wrap: wrap; gap: 6px 16px; margin-left: 4px; vertical-align: middle; }
  .legend span { display: inline-flex; align-items: center; gap: 6px; font: 500 .95em var(--font-mono); color: var(--text); }
  .legend i { width: 12px; height: 12px; border-radius: 2px; display: inline-block; }
  .legend .native i { background: var(--info); } .legend .config i { background: var(--warn); } .legend .custom i { background: var(--accent); }
  .legend .mock i { border: 2px dashed var(--border-bright); }

  /* tables */
  .table-scroll { overflow: auto; border: 1px solid var(--border); border-radius: 4px; background: var(--surface); }
  table.grid { width: 100%; border-collapse: collapse; font-size: clamp(14px, 1.2vw, 17px); line-height: 1.35; }
  table.grid th { text-align: left; font: 600 clamp(11px, 1vw, 13px) var(--font-mono); letter-spacing: .06em; text-transform: uppercase; color: var(--text-dim); padding: 10px 14px; border-bottom: 1px solid var(--border-bright); background: var(--bg); }
  table.grid td { padding: clamp(6px, 1.05vh, 11px) 14px; border-bottom: 1px solid var(--border); vertical-align: top; }
  table.grid tr:last-child td { border-bottom: 0; }
  table.grid td:first-child { font-weight: 600; white-space: nowrap; }
  table.grid code { font: 500 .9em var(--font-mono); color: var(--text); background: var(--bg); padding: 1px 5px; border-radius: 2px; }
  table.grid .dim { color: var(--text-dim); }
  table.grid td.c-native { border-left: 3px solid var(--info); }
  table.grid td.c-config { border-left: 3px solid var(--warn); }
  table.grid td.c-custom { border-left: 3px solid var(--accent); }
  table.grid th.c-native { color: var(--info); } table.grid th.c-config { color: var(--warn); } table.grid th.c-custom { color: var(--accent); }

  @media (max-height: 700px) { .slide { padding-block: 28px; gap: 12px; } .ve-svg { max-height: 50dvh; } figcaption { margin-top: 6px; } }
  @media (max-height: 600px) { .slide { padding: 20px clamp(24px, 6vw, 64px); gap: 10px; } .slide__label { display: none; } .ve-svg { max-height: 54dvh; }
                                table.grid td { padding-block: 4px; } table.grid { font-size: 13px; } }
  @media (max-height: 500px) { .deck-dots { display: none; } figcaption { display: none; } }
  @media (max-width: 768px) { .frame .ve-svg { min-width: 720px; } }
"""

DEFS = """<svg width="0" height="0" style="position:absolute" aria-hidden="true"><defs>
  <marker id="ve-ah" viewBox="0 0 10 10" refX="9" refY="5" markerUnits="userSpaceOnUse" markerWidth="16" markerHeight="16" orient="auto"><path d="M0 0L10 5L0 10z" fill="context-stroke"/></marker>
  <linearGradient id="ve-node" x1="0" y1="0" x2="0" y2="1"><stop offset="0" style="stop-color:var(--node-top)"/><stop offset="1" style="stop-color:var(--surface)"/></linearGradient>
</defs></svg>"""

LEGEND = ('<span class="legend"><span class="native"><i></i>native</span><span class="config"><i></i>configured</span>'
          '<span class="custom"><i></i>custom code</span><span class="mock"><i></i>mock in this demo</span></span>')


def node(x, y, w, title, sub=None, kind=None, extra="", h=92):
    """Rect node; `kind` draws the native/configured/custom marker in the top-left corner."""
    cls = "ve-n" + ("" if not extra else " " + extra)
    mark = ""
    if kind:
        mark = f'<rect class="kind {kind}" x="10" y="10" width="14" height="14" rx="2"/>'
    ty = h / 2 - (12 if sub else 0)
    s = f'<text class="sub" x="{w/2}" y="{h/2 + 18}">{sub}</text>' if sub else ""
    return (f'<g class="{cls}" transform="translate({x} {y})"><rect class="sh" width="{w}" height="{h}" rx="4"/>'
            f'{mark}<text x="{w/2}" y="{ty}">{title}</text>{s}</g>')


def cyl(x, y, w, title, sub=None, kind=None, h=96):
    mark = f'<rect class="kind {kind}" x="10" y="22" width="14" height="14" rx="2"/>' if kind else ""
    s = f'<text class="sub" x="{w/2}" y="{h/2 + 26}">{sub}</text>' if sub else ""
    return (f'<g class="ve-n" transform="translate({x} {y})"><path class="sh" d="M0 12V{h-12}A{w/2} 12 0 0 0 {w} {h-12}V12"/>'
            f'<ellipse class="sh lid" cx="{w/2}" cy="12" rx="{w/2}" ry="12"/>{mark}'
            f'<text x="{w/2}" y="{h/2 + 2}">{title}</text>{s}</g>')


def edge(d, label=None, lx=0, ly=0, cls="", anchor=""):
    e = f'<path class="ve-e {cls}" d="{d}"/>'
    if label:
        e += f'<text class="ve-el {anchor}" x="{lx}" y="{ly}">{label}</text>'
    return e


# ================================================================== FIGURE 1: the one diagram
def fig_overview(n=1):
    W, H = 1190, 590
    parts = [
        # boundary: everything inside runs in the Databricks workspace, deployed from one DAB
        '<rect class="ve-zone" x="210" y="18" width="600" height="562" rx="4"/>',
        '<text class="ve-zone-l" x="224" y="44">DATABRICKS WORKSPACE · ONE BUNDLE (DAB)</text>',
        # edges first
        edge("M180 268H205V122H232", "SSO", 222, 196, anchor="l"),
        edge("M432 122H552", "start", 492, 112),
        edge("M762 100H900", "model calls", 831, 90),
        edge("M675 168V250", "checkpoint", 685, 214, anchor="r"),
        edge("M762 132H820V242H900", "SQL", 860, 232, cls="is-async"),
        edge("M762 150H800V382H900", "features", 850, 372),
        edge("M572 168V470", "approved Tasks", 562, 410, cls="is-hot", anchor="l"),
        edge("M432 516H552", "MQO batch", 492, 506, cls="is-hot"),
        edge("M762 516H900", "upsert", 831, 506, cls="is-hot"),
        edge("M700 470V354", "audit", 710, 416, cls="is-async", anchor="r"),
        # nodes
        node(10, 222, 170, "RevOps users", "25 → 250 · SSO"),
        node(232, 76, 200, "Databricks App", "UI + operator view", "native"),
        node(552, 76, 210, "Orchestrator", "LangGraph steps", "custom", "is-key"),
        cyl(600, 250, 150, "Lakebase", "state · audit", "native", h=104),
        node(900, 54, 280, "Models", "Claude · churn · RAG", "native"),
        node(900, 196, 280, "Snowflake", "contract · billing", "mock", "is-mock"),
        node(900, 336, 280, "Unity Catalog", "usage features", "native"),
        node(232, 470, 200, "Lakeflow Job", "MQO · scheduled", "config"),
        node(552, 470, 210, "SF writer", "1 identity · audit", "custom", "is-key"),
        node(900, 470, 280, "Salesforce", "Task · MQO__c", "mock", "is-mock"),
    ]
    svg = (f'<svg class="ve-svg" viewBox="0 0 {W} {H}" role="img" aria-label="Architecture: users reach a Databricks App over SSO; '
           'a LangGraph orchestrator checkpoints state in Lakebase, calls models, reads Snowflake and Unity Catalog; '
           'both the app and a scheduled Lakeflow Job write to Salesforce through one shared writer that audits to Lakebase.">'
           + "".join(parts) + "</svg>")
    return (f'<figure class="reveal"><div class="frame">{svg}</div><figcaption><b>Fig. {n}</b>'
            f'Users never open the workspace. Both write paths (hot) meet in one writer. {LEGEND}</figcaption></figure>')


# ================================================================== FIGURE 2: interactive flow
def fig_flow(n=2, caption=None):
    W, H = 1200, 380
    xs = [10 + i * 170 for i in range(7)]
    steps = [("Intake", "LLM · schema", "custom"), ("Snowflake", "3 SQL queries", "mock"),
             ("Score", "churn model", "native"), ("Validate", "3 checks", "custom"),
             ("Draft", "LLM + policy", "custom"), ("Approve", "> 15% only", "custom"),
             ("Write", "Tasks · IDs", "custom")]
    parts = []
    for i in range(6):
        hot = " is-hot" if i >= 0 else ""
        parts.append(edge(f"M{xs[i]+150} 96H{xs[i+1]}", cls=hot.strip()))
    # clarify loop under intake
    parts += [edge(f"M{xs[0]+45} 142V250", "ambiguous", xs[0] + 115, 200, cls="is-async", anchor="r"),
              edge(f"M{xs[0]+105} 250V142", cls="is-async")]
    # blocked branch under validate
    parts += [edge(f"M{xs[3]+75} 142V250", "any check fails", xs[3] + 85, 200, cls="is-risk", anchor="r")]
    # approval pause to lakebase
    parts += [edge(f"M{xs[5]+75} 142V250", "pause", xs[5] + 85, 200, cls="is-async", anchor="r")]
    for (t, s, k), x in zip(steps, xs):
        parts.append(node(x, 50, 150, t, s, k, "is-key" if t == "Validate" else ""))
    parts += [node(xs[0], 250, 150, "Clarify", "1 question", None, "is-mock"),
              node(xs[3] - 35, 250, 220, "Blocked", "no draft · no write", None, "is-risk"),
              cyl(xs[5] - 40, 250, 230, "Lakebase", "survives redeploy", "native", h=100)]
    # callouts number the workflow steps 1-7 (the request's demo steps 3-9)
    for i, x in enumerate(xs):
        label = str(i + 1)
        parts.append(f'<g class="ve-co" transform="translate({x + 75} 22)"><circle r="14"/><text>{label}</text></g>')
    svg = (f'<svg class="ve-svg" viewBox="0 0 {W} {H}" role="img" aria-label="Seven steps from intake to Salesforce write. '
           'Ambiguous intake loops through one clarifying question. A failed validation check blocks the run. '
           'Offers above 15 percent pause for approval with state checkpointed in Lakebase.">'
           + "".join(parts) + "</svg>")
    caption = caption or ('Steps 1–7 here are the request\'s demo steps 3–9. Access (steps 1–2) is on slide 5 and the scheduled job '
                          '(step 10) on slide 4. Every step is a traced span with latency, tokens and cost.')
    return (f'<figure class="reveal"><div class="frame">{svg}</div><figcaption><b>Fig. {n}</b>'
            f'{caption}</figcaption></figure>')


# ================================================================== FIGURE 3: one writer, two callers
def fig_writer(n=3):
    W, H = 1180, 430
    writer = ('<g class="ve-n is-key" transform="translate(430 110)"><rect class="sh" width="320" height="220" rx="4"/>'
              '<rect class="kind custom" x="10" y="10" width="14" height="14" rx="2"/>'
              '<text x="160" y="46">SalesforceWriter</text><text class="sub" x="160" y="76">telcompany_core</text>'
              + "".join(f'<text class="sub" x="160" y="{118 + i * 26}" style="fill:var(--text)">{t}</text>'
                        for i, t in enumerate(["skip open MQOs", "upsert by external id", "≤ 200 per call · retry",
                                               "roll back a batch"]))
              + '</g>')
    parts = [
        '<rect class="ve-zone" x="380" y="20" width="420" height="390" rx="4"/>',
        '<text class="ve-zone-l" x="394" y="48">SP TELCOMPANY-SF-WRITER</text>',
        edge("M260 106H400V180H430", "Tasks", 330, 96, cls="is-hot"),
        edge("M260 336H400V270H430", "MQOs", 330, 326, cls="is-hot"),
        edge("M750 160H850V106H900", "upsert", 800, 150, cls="is-hot"),
        edge("M900 130H870V206H750", "IDs back", 810, 228),
        edge("M750 286H850V332H900", "audit", 800, 276, cls="is-async"),
        node(20, 60, 240, "Retention app", "human approved", "native"),
        node(20, 290, 240, "Lakeflow Job", "scheduled", "config"),
        writer,
        node(900, 60, 260, "Salesforce", "integration user", "mock", "is-mock"),
        cyl(900, 280, 260, "Audit log", "who · what · IDs", "native", h=104),
    ]
    svg = (f'<svg class="ve-svg" viewBox="0 0 {W} {H}" role="img" aria-label="The interactive app and the scheduled job both call one '
           'SalesforceWriter running as service principal telcompany-sf-writer. It upserts by external id in batches of up to 200, '
           'reads back record IDs, and writes every record outcome to the audit log.">'
           + "".join(parts) + "</svg>")
    return (f'<figure class="reveal"><div class="frame">{svg}</div><figcaption><b>Fig. {n}</b>'
            'Re-running either path creates 0 duplicates. In the demo the job created 15 MQOs, skipped 5 open ones, '
            'retried 1 lock error, then created 0 on the second run.</figcaption></figure>')


IDENTITY_TABLE = """
<div class="table-scroll reveal"><table class="grid">
  <thead><tr><th>Action</th><th>Runs as</th><th>Enforced by</th></tr></thead>
  <tbody>
    <tr><td>Open the app</td><td>The user, over SSO</td><td>Apps gateway: <code>CAN_USE</code> only for 2 account groups</td></tr>
    <tr><td>Request or approve</td><td>The user</td><td>Group check on every call (user's own token) · denials audited</td></tr>
    <tr><td>Read Databricks features</td><td>App service principal</td><td>Unity Catalog grants: <code>SELECT</code> on 2 schemas</td></tr>
    <tr><td>Query Snowflake</td><td>Service role <code>TELCO_REVOPS_SVC</code></td><td><code>QUERY_TAG</code> carries run + requester <span class="dim">(mock)</span></td></tr>
    <tr><td>Call models + policy index</td><td>App service principal</td><td><code>CAN_QUERY</code> on the endpoint · <code>SELECT</code> on the index</td></tr>
    <tr><td>Write to Salesforce</td><td>SP <code>telcompany-sf-writer</code></td><td>Secret-scope ACL · one integration user · audit row per record</td></tr>
    <tr><td>Run the MQO job</td><td>Same writer SP (<code>run_as</code>)</td><td>Jobs <code>run_as</code> + <code>servicePrincipal.user</code> role</td></tr>
    <tr><td>Keep workflow state</td><td>App service principal</td><td>Lakebase Postgres grants on <code>lg</code>, <code>rr</code>, <code>audit</code></td></tr>
  </tbody>
</table></div>"""

NATIVE_TABLE = """
<div class="table-scroll reveal"><table class="grid">
  <thead><tr><th>Layer</th><th class="c-native">Native</th><th class="c-config">Configured (DAB)</th><th class="c-custom">Custom code</th></tr></thead>
  <tbody>
    <tr><td>UI + access</td><td class="c-native">Databricks Apps, SSO gateway</td><td class="c-config">group <code>CAN_USE</code>, app resources</td><td class="c-custom">React UI · group check (100 lines)</td></tr>
    <tr><td>Orchestration + state</td><td class="c-native">Lakebase Postgres</td><td class="c-config">project, 2 databases</td><td class="c-custom">LangGraph workflow (680 lines)</td></tr>
    <tr><td>Models</td><td class="c-native">Foundation Model API, Model Serving, UC registry</td><td class="c-config">endpoint, <code>@champion</code> alias</td><td class="c-custom">prompts + Pydantic schemas</td></tr>
    <tr><td>Policy retrieval</td><td class="c-native">Vector Search, managed embeddings</td><td class="c-config">Delta-sync index</td><td class="c-custom">query builder</td></tr>
    <tr><td>Data access</td><td class="c-native">Unity Catalog, SQL warehouse</td><td class="c-config">grants task</td><td class="c-custom">Snowflake adapter <span class="dim">(mock)</span></td></tr>
    <tr><td>Validation gate</td><td class="c-native dim">—</td><td class="c-config dim">—</td><td class="c-custom">3 checks (~55 lines)</td></tr>
    <tr><td>Salesforce writer</td><td class="c-native dim">—</td><td class="c-config">secret scope, service principal</td><td class="c-custom">SalesforceWriter (280 lines, shared)</td></tr>
    <tr><td>Schedule + operations</td><td class="c-native">Lakeflow Jobs, MLflow Tracing</td><td class="c-config">paused schedule, experiment</td><td class="c-custom">MQO script · operator view</td></tr>
  </tbody>
</table></div>"""


def deck(title, slides):
    return ("<!DOCTYPE html>\n<html lang=\"en\">\n<head>\n<meta charset=\"UTF-8\">\n"
            "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1.0\">\n"
            f"<title>{title}</title>\n"
            "<script>document.documentElement.classList.add('js');</script>\n"
            f"{FONTS}\n<style>{TOKENS}\n{engine_css}{SKIN}</style>\n</head>\n<body>\n{DEFS}\n"
            "<div class=\"deck\">\n" + "\n".join(slides) + "\n</div>\n\n" + script + "</body>\n</html>\n")


S_TITLE = """<section class="slide slide--title">
  <p class="slide__label reveal">Architecture · 10 min</p>
  <h1 class="slide__hero reveal">One governed path from a manager's question to Salesforce</h1>
  <p class="slide__body reveal">A small team builds the workflow once. Up to 250 business users run it from an app, and a scheduled job writes through the same door.</p>
  <p class="slide__meta reveal"><span>Telcompany · Revenue Operations</span><span>Retention review + scheduled MQOs</span><span>Synthetic data</span></p>
</section>"""

S_OVERVIEW = f"""<section class="slide">
  <p class="slide__label reveal">The one diagram</p>
  <h2 class="slide__heading reveal">Every layer runs on Databricks. The team writes only the workflow and the writer.</h2>
  {fig_overview(1)}
</section>"""

S_FLOW = f"""<section class="slide">
  <p class="slide__label reveal">Interactive path · 7 steps</p>
  <h2 class="slide__heading reveal">Seven steps, two stops: a validation gate and a manager approval</h2>
  {fig_flow(2)}
</section>"""

S_WRITER = f"""<section class="slide">
  <p class="slide__label reveal">Interactive + scheduled · step 10</p>
  <h2 class="slide__heading reveal">The app and the job share one writer, one identity and one audit trail</h2>
  {fig_writer(3)}
</section>"""

S_IDENTITY = f"""<section class="slide">
  <p class="slide__label reveal">Identity · steps 1–2</p>
  <h2 class="slide__heading reveal">People are recorded on every call. Service identities do the work.</h2>
  {IDENTITY_TABLE}
</section>"""

S_NATIVE = f"""<section class="slide">
  <p class="slide__label reveal">Native · configured · custom</p>
  <h2 class="slide__heading reveal">The platform supplies hosting, state, models and governance. The team owns about 2,400 lines of Python.</h2>
  {NATIVE_TABLE}
</section>"""

S_OVERVIEW_SHORT = S_OVERVIEW.replace('<p class="slide__label reveal">The one diagram</p>',
                                      '<p class="slide__label reveal">Architecture · Telcompany retention review</p>')
S_NATIVE_SHORT = S_NATIVE

(OUT / "architecture-deck.html").write_text(deck(
    "Telcompany — Team-Level Agentic Workflows: Architecture",
    [S_TITLE, S_OVERVIEW, S_FLOW, S_WRITER, S_IDENTITY, S_NATIVE]))
(OUT / "architecture-2-slides.html").write_text(deck(
    "Telcompany — Architecture (2 slides)", [S_OVERVIEW_SHORT, S_NATIVE_SHORT]))
print("wrote", OUT / "architecture-deck.html", "and", OUT / "architecture-2-slides.html")


# ================================================================== DEMO-CASES DECK (3 slides)
PERSONA_TABLE = """
<div class="table-scroll reveal"><table class="grid">
  <thead><tr><th>Persona</th><th>Group</th><th>What they do in the demo</th><th>Where</th></tr></thead>
  <tbody>
    <tr><td>RevOps manager</td><td><code>service_team_manager</code></td><td>Asks the question in plain English, answers the clarifying question, approves or rejects each offer above 15%</td><td class="dim">New review · My runs · Approvals</td></tr>
    <tr><td>Service operator</td><td><code>service_team_operator</code></td><td>Watches every run: steps, Snowflake query IDs, Salesforce IDs, cost, traces, rollback. Gets <b>Access denied</b> on <i>Start review</i>, and the denial is recorded</td><td class="dim">Operator tab · MLflow traces</td></tr>
    <tr><td>Anyone else</td><td class="dim">neither group</td><td>Stopped at the app gateway. Never reaches the workflow</td><td class="dim">—</td></tr>
    <tr><td>Service identities</td><td class="dim">not people</td><td>App SP reads features and keeps state. <code>telcompany-sf-writer</code> writes to Salesforce for the app <i>and</i> the MQO job. Snowflake reads run as <code>TELCO_REVOPS_SVC</code>, tagged with the requester</td><td class="dim">Audit log · QUERY_TAG</td></tr>
  </tbody>
</table></div>"""

CASES_TABLE = """
<div class="table-scroll reveal"><table class="grid">
  <thead><tr><th>Case</th><th>Question the manager asks</th><th>What happens</th><th>Outcome</th></tr></thead>
  <tbody>
    <tr><td class="c-native">1 · Normal</td><td><i>"Give me a retention review of mid-market accounts with contracts ending in the next 90 days."</i></td>
        <td>Intake resolves the spec with no question: <code>MID_MARKET</code>, 90 days, as-of today, risk ≥ 0.60. 3 Snowflake queries, churn scoring, 3/3 checks pass, drafts cite score + contract + policy. Offers above 15% pause for approval</td>
        <td>Approved Tasks land in Salesforce. Re-run creates 0 duplicates</td></tr>
    <tr><td class="c-config">2 · Clarification</td><td><i>"Which of our mid-size customers renewing soon are at risk?"</i></td>
        <td>"Mid-size" and "soon" don't map to the schema, so the agent asks <b>one</b> question with the options. The manager answers <i>"Mid-market, next 90 days."</i> No data is touched until the spec resolves</td>
        <td>Same spec as case 1, then the same path to approval and Salesforce</td></tr>
    <tr><td class="c-custom">3 · Gate</td><td><i>"Run a retention review for enterprise accounts with contracts ending in the next 90 days."</i></td>
        <td>The spec resolves and the data is pulled, but the validation gate finds a duplicate account × circuit row and 3 features dated after the as-of date</td>
        <td><b style="color:var(--risk)">Blocked.</b> Nothing drafted, nothing written. Shows red in the Operator view</td></tr>
  </tbody>
</table></div>"""

D_DEMO = f"""<section class="slide">
  <p class="slide__label reveal">The demo · Telcompany retention review</p>
  <h2 class="slide__heading reveal">A manager asks one question. A governed workflow returns approved retention actions in Salesforce.</h2>
  <p class="slide__body reveal">About 25 RevOps users run it from an app URL. They never open Databricks. Every run is checkpointed, so a pending approval survives a closed tab or a redeploy.</p>
  {fig_flow(1, "Two stops guard the write: the validation gate (case 3) and a manager approval for offers above 15%. "
               "A vague request loops through one clarifying question (case 2). A scheduled MQO job reuses the same Salesforce writer.")}
</section>"""

D_PERSONAS = f"""<section class="slide">
  <p class="slide__label reveal">Personas · who does what</p>
  <h2 class="slide__heading reveal">Two groups of people, each limited to its job. Service identities do the reads and writes.</h2>
  {PERSONA_TABLE}
</section>"""

D_CASES = f"""<section class="slide">
  <p class="slide__label reveal">Three questions · three paths</p>
  <h2 class="slide__heading reveal">The same workflow, three outcomes: it runs, it asks, or it stops</h2>
  {CASES_TABLE}
</section>"""

(OUT / "demo-cases-3-slides.html").write_text(deck(
    "Telcompany — Retention Review Demo: Personas and Cases", [D_DEMO, D_PERSONAS, D_CASES]))
print("wrote", OUT / "demo-cases-3-slides.html")
