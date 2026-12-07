<!-- Copyright (c) 2026 Ashutosh Sinha. Proprietary. All rights reserved. -->
# Let the Agent Describe the Screen, Not Write It

### How Drishti GenUI turns a question into a live, governed dashboard, without running a single line of model-written code

![From a question to a live screen](medium/01-architecture-flow.png)

Ask a risk analyst a question and you usually get a number. Ask them what they really wanted and you get a screen: their desks, the breaches first, the drill they always do, figures that keep moving while they look.

Somebody has to build that screen. Today that somebody is a developer with a backlog, or a dashboard designer, or, increasingly, a language model that writes HTML.

This post is about a fourth option we have been building and testing: the model does not write the screen. It writes a **description** of the screen, and the platform does the rest. I will show a real example, the architecture behind it, what is built and what is still on the way, and how it compares with other approaches I have read about.

Everything here is drawn from the sample application's own code and documentation ([drishti-genui-sample](https://github.com/drishti-platform/drishti-genui-sample)), as of release 1.2.0 ([release page](https://github.com/drishti-platform/drishti-genui-sample/releases/tag/v1.2.0)). Where something is not built yet, I say so.

---

## 1. The problem: two bad ways to get a dashboard

**Dashboards are slow to build.** Every new question is a change request. A fixed dashboard serves an average user; the person asking today is never quite average. By the time the screen exists, the question has moved on.

**LLM-generated UIs are either toys or risks.** Ask a model for a dashboard and it will happily produce HTML, CSS and JavaScript. That works well for a prototype. In a regulated setting it has three problems:

- The code runs in the user's browser, with the user's session, and nobody reviewed it before it ran.
- To draw a chart the model needs numbers, so rows pass through the model: cost, leakage, a prompt injected through a cell, and a figure the model may have quietly changed.
- Two runs of the same question give two different designs, two different number formats, two different accessibility stories.

> The question is not whether a model can write a dashboard. It is whether anyone can trust the one it wrote, for this user, on this data, in the next five seconds.

So the interesting design question became: *what is the smallest thing an agent can safely hand over?*

---

## 2. The idea: write a description, not code

Drishti's answer is the **Sutra**: a declarative document, in YAML, that describes a screen. It is part of Rachana, the grammar Drishti uses for every screen it ships, and it is what the agent writes.

A Sutra does not contain script, HTML, CSS, event handlers or addresses. It contains *which reviewed fragments to use*, *which table fills each one*, *which controls the user gets*, and *how the page is laid out*. The fragments (a VaR-by-desk bar chart, a limit table, a live trade blotter) were written, documented and tested by people, in versioned libraries.

Here is a real, complete Sutra from the sample app: a VaR-by-desk chart with a desk drop-down. I generated it with the app's own builder (`app/sutra.py`) and the library fragment `banking-risk/var-by-desk-bars`:

```yaml
rachana: 1.4
sutra: var-by-desk
version: 1
doc: {summary: 'VaR and ES by desk, filtered by desk.', category: market-risk}
libraries: [banking-risk@1]
title: {id: '''VaR by desk'''}
controls:
- id: desk
  kind: dropdown
  label: Desk
  options: [All, Rates, FX, Credit]
  default: All
data:
  desks:
    table: var_by_desk
    mode: server
    where: "((ctl.desk ?? 'All') == 'All' || @.desk == (ctl.desk ?? 'All'))"
panels:
- use: banking-risk/var-by-desk-bars@1
  with: {rows: $.desks, title: VaR and ES by desk, span: 8}
```

Read it as a sentence: *show the `var_by_desk` table as the VaR-and-ES bar fragment, with a Desk drop-down that filters it.*

Three things to notice.

1. **There are no numbers in it.** `data.desks` names a table. The page reads the rows itself.
2. **The filter is declarative.** The drop-down is a Sutra *control*; its value becomes a filter that is sent to the server, and the table is answered again. The page computes nothing.
3. **The fragment is looked up, not invented.** `use:` names a reviewed fragment at a pinned major version. Within a major version the same parameters and data give the same screen.

> The model has a lot of freedom in *what to compose*. It has none in *what a composition can do*.

That separation is the whole idea. The number of possible screens is unbounded. The number of things any screen can *do* is small and fixed, because it is set by the grammar and not by the model's good behaviour.

---

## 3. Architecture

![Request sequence](medium/02-request-sequence.png)

### 3.1 The path of one request

1. **A person asks** a question in words.
2. **The agent** (a live model, or in the sample a deterministic mock planner) calls MCP tools to learn what exists: `describe_data` for the tables, their columns, types and which columns are links; `search_fragments` and `get_fragment` for the catalogue.
3. **The agent writes a Sutra** composed from the fragments it found, mapped onto the columns it was told about.
4. **`check_sutra`** validates it. If there are problems, each comes back with a code, a position and the names that were *expected*, nearest first. The agent changes only the lines named. Attempts are bounded.
5. **`publish_ui`** takes the checked Sutra and the table *sources* (not rows) and makes a **board**. When streaming is on, the agent writes the screen in frames instead (`begin_ui`, `add_panel`, `end_ui`; section 4) and the last one makes the board.
6. **The page** compiles the same Sutra again, asks the Drishti server for the rows as the signed-in user, and **Drishti Elements** paints it.

The sample's trace tab shows every one of those calls, with its JSON-RPC request and result. Some first drafts carry a deliberate slip (a wrong column name) so you can watch a failed check and its repair.

### 3.2 The components, by name

![Components](medium/06-components.png)

**The GenUI app (`app/`).** A FastAPI application with plain JavaScript on the page. `agent.py` and `planner.py` hold the agent loop: a tool-using model loop for the live agent, a deterministic planner for the mock. `llm.py` is one provider abstraction (Anthropic, OpenAI, and OpenAI-compatible servers such as Ollama or vLLM). `mcpclient.py` talks to the tools either in-process (*builtin*) or to a remote MCP server over streamable HTTP. `activity.py` publishes each agent step to the page as it happens. `stream.py` relays the screen-stream ops from the tool calls to the page (section 4). `static/host.js` gives the painter its hooks: roles, link resolution, form answers.

**The MCP server and its Rachana tool pack.** The tools are the Rachana GenUI kit's, served as plugins on the MCP server: `describe_data`, `search_fragments`, `get_fragment`, `check_sutra`, `publish_ui` and `describe_links`, and for streaming `begin_ui`, `add_panel` and `end_ui`. One MCP server, not a bespoke one per product. The sample ships a mock implementation of the five that build a screen, and of the three that stream it, so you can run the whole loop without any server; point `mcp.mode: remote` at a real one when you have it.

**The Sutra and its validation.** Two layers. First the kit's own rules (`RGK-…` codes) about the *deployment*: sizes, which tables were offered, which libraries are allowed, no addresses, no markup, no data rows written into the Sutra. Then the Rachana compiler (`RCH-…` codes) about the *language*: parameters, types, expressions, layout. The compiler is a JavaScript bundle; in the sample it runs on V8 on the server when `mini-racer` is installed, and *always* in the browser, which compiles again before painting. A compile verdict is cached under the SHA-256 of the Sutra text and the library contents; data is never cached.

**The Drishti server.** It owns the data and the rules. Its Data Protocol serves tables, queries (the filter travels as a syntax tree, never as text) and live changes. Roles, masks and pack switches are applied per caller. A link map says where each *kind* of record opens. Entity columns carry their kind from the data host, so no agent ever writes a link.

**Drishti Elements.** The views painter in the browser. It draws the compiled ViewModel, applies live patches as grid transactions (only changed cells repaint), and in 3.7.0 adds streaming ops and a single Trusted Types policy for every HTML sink.

**The deployment.** Everything is configuration. In `config.yaml` and environment variables: which agent (`agent: mock | live`), which model (`model.provider`), the MCP mode and URL, the Drishti Data Protocol URL, and the *name* of the environment variable that holds the token. A key written in the file is refused; keys and header values are scrubbed from every trace and error. The app, the MCP server and the Drishti server can run on one host or on three. The browser is the only place the page is drawn.

### 3.3 Two paths, kept apart

![Control path and data path](medium/07-data-flow.png)

This is the part I would put on a slide for a risk or security reviewer.

| | Control path | Data path |
|---|---|---|
| Carries | fragment docs, table *shapes* (names and types), the Sutra text, problems, a board id | rows |
| Passes through the model | yes | **never** |
| Size | kilobytes | as large as the table |
| Governed by | the kit's rules and the compiler | the Drishti server's rights, masks and row rules for the viewer |

There is no arrow from the lake or the server to the agent. The Sutra holds table *names*; `publish_ui` is given sources, not rows. That absence is the design.

### 3.4 Why it is safe to run

![Trust boundaries](medium/05-trust-boundaries.png)

- **No generated code runs.** The grammar has no place for script, HTML, CSS or handlers. The page is also served with a strict Content-Security-Policy (`script-src 'self'`, no inline script, no `eval`), and every string from the server is set as text.
- **The agent is an untrusted author.** What it writes is checked by the kit, then again by the page. The page does not trust the kit either.
- **Masks and roles are the server's.** Every call is the user's own call. A column you see masked has no value for the model, and cannot be used to filter or sort (`RCH-9161`). A table or fragment you may not use is absent, answered exactly as an unknown name.
- **Figures are not invented.** A generated view shows figures the data already holds. Sums and averages over ratios, rates or balances are refused unless a data contract says they are additive (`RGK-114`).
- **Links are made from data, not written.** A Sutra that contains `link(...)`, a link kind or an address built from a column is refused (`RGK-135`).
- **Trusted Types.** The page runs under Trusted Types: `security.trusted_types` is `report` (the default), `enforce` or `off`. Elements has one policy, `drishti-elements`, for every HTML sink, and the vendored ECharts is patched so its hover tooltips create no raw HTML.
- **Bounded and audited.** In the Drishti-hosted door ("Ask"): at most 8 model turns and 3 checks per question, 400 characters per question, 50 live boards per user, boards that expire after 24 hours unless kept. Each board step is an audit event that carries the user, the board and the hashes, never the question text, the model's words or a row.

None of these depends on the model behaving. That is the point.

![From a Sutra to a screen](medium/04-sutra-to-screen.png)

---

## 4. Streaming: skeleton, panels, done

Waiting for a whole dashboard before seeing anything is a poor experience. So the answer is drawn *while the agent works*.

Released in GenUI sample 1.2.0, on Elements 3.7.0 and Rachana 1.6.0.

![Streaming lifecycle](medium/03-streaming-lifecycle.png)

The agent writes the screen in frames: `begin_ui` with the head of the Sutra (everything but the panels) and a plan of the panels to come, then `add_panel` once per panel, then `end_ui`. The painter has four stream ops, and the server relays each one as its call happens:

| Step | What sends it | What it does |
|---|---|---|
| `skeleton` | `begin_ui`, once the head passes the check | reserves a place per planned panel at the height of its kind, so nothing below moves |
| `panel-add` | `add_panel`, once per panel | draws the panel with the rows it reads, in order (`panel-replace` if a panel is sent again) |
| `done` | `end_ui` | removes places nobody filled and clears the busy mark; the settled screen takes the stage |
| `error` | a refused frame or a failure | shows the reason in words (`role="alert"`) in place of the stream |

The ops travel on the question's activity stream (Server-Sent Events) as events of kind `screen`. The page asks the library's own `streamProblems` before it hands an op to the painter and reports a refusal in words.

**Each frame is checked before anything is painted.** The frame goes through the same rules as a whole screen. An unsafe link or table is refused in the frame where it appears, not at the end; the problems go back to the agent, which mends that panel and sends it again (three tries). Rachana's conformance run splits every example into frames in seven ways and checks that the streamed screen equals the whole one: 195 of 208 are equal, 13 are counted as not streamable as written, and none differ. The end of a stream says whether it matched, and the sample simply paints the settled view in place of the stream.

**Limits** are Rachana's, inside the painter's: 60 panels in a stream (the painter allows 200), a head of 32 KB, a panel of 16 KB, 64 KB in all, 30 seconds of quiet, 5 minutes in all, error words cut to 500 characters.

**What it needs.** The compiler must run on the server (V8 through `mini-racer`). With only the browser check, or against a remote MCP server, the agent is not given the three tools and the whole screen is published at once. If you turn streaming off (`stream.enabled: false`), the answer is painted at once, as before.

---

## 5. Live data, links, drill-through, embed in place

**Live data.** A Sutra names a live table with `live: true` and a `key`. The runtime follows the table by key and applies each patch as one grid transaction: only changed cells repaint, flashing green or red. In the sample, a seeded generator ticks trade blotters, FX and rates prices, P&L by desk, limit alerts and an order book. Tables are bounded by windows, so memory does not grow, and with no reader on a ticking table the ticker generates nothing. A hidden tab closes its stream and costs the server nothing. A ten-minute test checks that the heap stops growing and that the patches, applied by key, reproduce the table.

**Links intact.** A trade id, a counterparty, a desk, a limit, a gene: on a generated screen each is a link, and nobody writes it. The data host declares which columns hold ids of which *kind*; the compiler turns every such cell into a link; one setting says where a kind opens. In the sample a record opens its own detail page. Connected to Drishti with a personal API token (read scope), it opens Drishti's page. A per-kind override is also possible, for example sending trades to a trading system.

**Drill-through.** A click on a bar sets a control and the other panels re-answer (cross-filtering). Tabs, row actions with a `requires:` permission, a firm-desk-book hierarchy: all are Sutra constructs, so an agent can compose them without a line of code.

**Live feeds from tools.** An MCP streaming tool can feed a live table (`mcp.streams`, off by default). The app holds the upstream subscription, with its own credential and never the browser's: one subscription per table, shared by every reader and closed shortly after the last one leaves. The page reads the table like any other live table. `GET /api/streams` says whether each feed is live, waiting, stale or off, and a feed that fails never stops the app. It is not tick-grade: a feed suits ones to tens of changes a second, a fraction of a second late.

**Embedded in place.** The answer appears *in the page you are on*. A streamed panel is the painter's own frame and takes the same host hooks and link resolver as the settled screen, so a link in a streaming panel goes exactly where the final link goes. No new window opens, which also means the host application's navigation and permissions stay in charge. In Drishti's console, the view opens in place of the page you were on and Back returns to it, under a banner that says *Generated; not reviewed*.

A generated view is a **board**: private to its author, expiring after 24 hours unless kept. To share a layout with others it must be saved as a Sutra and approved by a second person.

---

## 6. What it takes to adopt

I would rather be plain about this than selling it.

1. **Try the sample first.** Python 3.10+, `pip install -r requirements.txt` into the Python you choose, then `python run.py` (`py -3.13 run.py` on Windows). It needs no model, no network and no Drishti server. Libraries are vendored, with no CDN and no build step. The repository also carries a deployment guide, a QA guide and an IDE guide (PyCharm, IntelliJ IDEA, VS Code). Sign in with the demo credential, click through the example ladder (one number, a table, a chart, filters, cross-filtering, a live monitor, an explain page).
2. **Add a real model.** Set `agent: live`, choose a provider, and name the environment variable that holds the key. Small models write weaker Sutras; the check-and-repair loop is what makes them usable, bounded by `live.max_repairs`.
3. **Add a real MCP server.** `mcp.mode: remote` with the URL, an `allowed_tools` list, and `data_origins` for the hosts your tables come from.
4. **Connect to your data.** In Drishti, make a personal API token with the `read` scope, give it to the app as an environment variable, and set the Data Protocol URL. If Drishti is configured but refuses the token or does not answer, the page says so with a banner and falls back to the sample data. It is never silent.
5. **Write your own fragments.** The value is in the *library*, not the agent. A fragment carries a `doc` block (what it shows, when to use it and when not, the data contract, parameters) that the agent searches. Fragment quality is the most important adoption cost, and it is human work that gets reviewed once and reused many times.
6. **Decide who may ask.** In Drishti, GenUI is off by default and absent when off. Turning on "Ask" needs two switches, a chat model with tool calls, and an AI policy with roles and a daily cost cap.

**Honest caveats.** The sample's data is synthetic and its default agent is a mock. The sample is not a Drishti deployment; the Drishti pieces are optional and are exercised through a token. Quality depends on the fragment library and on the model. The mock agent needs the builtin tools.

---

## 7. Related work: where this sits

This is a young field and I do not claim a survey. These are the neighbours I know best, and I have tried to be fair to each. Where I am not certain of a specific publication I describe the category instead of citing it.

**Free-form generated HTML and React.** Tools such as Vercel's v0 and the generative-UI features of common AI SDKs have a model write markup or components, often streamed into a preview. This is fast and flexible; it is excellent for prototyping and for UI that a developer will read, edit and ship. The trade-off is review: the output is code, so it needs the same scrutiny as any code before it touches real data and real users.

**Declarative visualisation grammars.** Wilkinson's *The Grammar of Graphics* (1999) and Vega-Lite (Satyanarayan, Moritz, Wongsuphasawat, Heer, 2017) are the clearest precedent for the approach: describe the chart, let a renderer draw it, and the description is checkable. Vega-Lite is a strong target for LLMs for exactly that reason. A Sutra is in the same family but wider in scope: not one chart but a *page*, with controls, filters, links, row actions, live tables and permission checks.

**Declarative UI specs and forms.** JSON-Schema-driven forms (for example react-jsonschema-form) and Microsoft's Adaptive Cards describe UI as data that a host application renders in its own style. Adaptive Cards in particular were designed for safe, portable snippets inside host applications. They are card-sized and action-oriented rather than analytical dashboards over governed tables.

**Server-driven UI.** Mobile teams have long sent screen descriptions from the server (Airbnb Engineering has written about its system) so that layouts change without an app release. The mechanism is close to this one. The difference is the author: here the author is a model, so the checker, the bounded repair loop and the audit trail carry far more weight.

**Low-code and BI builders.** Power BI, Tableau, Apache Superset and their relatives let people compose dashboards by hand, with real governance over data sources. They are mature and well governed, and a GenUI agent does not replace them; it addresses the long tail of one-off questions that nobody will queue a dashboard for. The designer in this world is a person with a canvas; here the designer is an agent with a catalogue.

**Research on natural language to visualisation.** There is a substantial literature, and I cite only what I am sure of:

- *DataTone: Managing Ambiguity in Natural Language Interfaces for Data Visualization* (Gao, Dontcheva, Adar, Liu, Karahalios, UIST 2015) is an early interface that asks the user to resolve ambiguity.
- *Synthesizing Natural Language to Visualization (NL2VIS) Benchmarks from NL2SQL Benchmarks* (Luo et al., SIGMOD 2021) built benchmarks for translating questions into charts.
- *Data Formulator: AI-powered Concept-driven Visualization Authoring* (Wang, Thompson, Lee, IEEE TVCG 2023) combines AI with direct manipulation to author charts from data.
- *Chat2VIS: Generating Data Visualizations via Natural Language Using ChatGPT, Codex and GPT-3 Large Language Models* (Maddigan and Susnjak, IEEE Access 2023) generates plotting code from a prompt.
- *LIDA: A Tool for Automatic Generation of Grammar-Agnostic Visualizations and Infographics using Large Language Models* (Dibia, ACL 2023 system demonstrations, Microsoft Research) summarises data, proposes goals and generates visualisations.

Most of this work targets the single chart, and many systems produce plotting *code* that is executed in a sandbox. The questions they answer are largely about chart correctness and ambiguity in the question.

**Tool protocols.** Anthropic's Model Context Protocol (introduced in 2024) is how the agent reaches its tools here. Several newer proposals describe declarative UI payloads for agents; I will not name them without having checked them closely, but they point in the same direction.

### What is different here

| Question | Typical LLM-to-UI approach | Drishti GenUI |
|---|---|---|
| What does the model output? | markup, components or plotting code | a declarative, schema-checked Sutra |
| What is the unit? | a chart or a component | a page: controls, filters, links, row actions, live tables |
| Where do the figures come from? | the model, or code it wrote | the server, per filter, per user |
| Who enforces access? | the application around it | the Drishti server: roles, masks, row rules, pack switches |
| What does the model see? | often sample rows | names, types, documentation; never rows |
| Links and drill-through | written by the model | made from the data's declared kinds |
| Streaming | the model's tokens | skeleton, panels, done, with a place reserved per panel (Elements 3.7.0) |
| Where does it appear? | a preview or new window | in place, in the host page |

I want to be careful about what that table claims. It describes *design choices*, not a benchmark. I have not measured Drishti GenUI against the systems above, and the references describe research prototypes with different goals. What I am confident about is that the combination (declarative, validated, over governed live data, with access enforced server-side) is a deliberate trade: less freedom for the model in exchange for something a risk function can reason about.

---

## 8. What is next

Marked clearly, because none of it should be read as shipped:

- **Serving the same streamed frames from the Drishti server itself.** Today the sample hosts its streams; the Drishti backend refuses the three framed tools in words.
- **An activity-list component** in Elements. The sample's agent sidebar is plain DOM today; an `activity-list` is on the Elements wish list.
- **A sign-in flow for outside agents** that replaces the fixed personal token (one token is one person today).
- **More fragments and domains.** The sample's catalogue has 239 fragments in eleven libraries, including a few synthetic genomics ones that are for research display only. The real work is growing reviewed libraries.

---

## Closing thought

The most useful thing I learned is that the hard part is not the model. It is deciding what the model is *allowed to hand you*. Hand it a blank file and you inherit every security question of software. Hand it a vocabulary, a checker and a catalogue, and the questions become ones you already know how to ask: is the fragment right, is the data right, is the person allowed.

If you try the sample, or have thought about this problem differently, I would like to hear how.

---

## References

1. **drishti-genui-sample**, Drishti Platform. README, CHANGELOG and guides in the repository: https://github.com/drishti-platform/drishti-genui-sample
2. **GenUI on Rachana and Drishti: the architecture**, and the **GenUI guide**, Drishti documentation (the Rachana and Drishti repositories).
3. Wilkinson, L. *The Grammar of Graphics.* Springer, 1999 (2nd ed. 2005).
4. Satyanarayan, A., Moritz, D., Wongsuphasawat, K., Heer, J. **Vega-Lite: A Grammar of Interactive Graphics.** IEEE TVCG (InfoVis), 2017. https://vega.github.io/vega-lite/
5. Gao, T., Dontcheva, M., Adar, E., Liu, Z., Karahalios, K. **DataTone: Managing Ambiguity in Natural Language Interfaces for Data Visualization.** ACM UIST, 2015.
6. Luo, Y., et al. **Synthesizing Natural Language to Visualization (NL2VIS) Benchmarks from NL2SQL Benchmarks.** ACM SIGMOD, 2021.
7. Wang, C., Thompson, J., Lee, B. **Data Formulator: AI-powered Concept-driven Visualization Authoring.** IEEE TVCG, 2023.
8. Maddigan, P., Susnjak, T. **Chat2VIS: Generating Data Visualizations via Natural Language Using ChatGPT, Codex and GPT-3 Large Language Models.** IEEE Access, 2023.
9. Dibia, V. **LIDA: A Tool for Automatic Generation of Grammar-Agnostic Visualizations and Infographics using Large Language Models.** ACL 2023 (System Demonstrations).
10. **Adaptive Cards**, Microsoft. https://adaptivecards.io
11. **Model Context Protocol**, Anthropic. https://modelcontextprotocol.io
12. Product documentation for v0 (Vercel), Power BI, Tableau and Apache Superset, and Airbnb Engineering's writing on its server-driven UI system: cited by name as categories; check each vendor's current documentation.

*Reference details are given from memory of the published works; please verify titles, years and author lists before quoting them.*
