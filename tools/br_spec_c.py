# Copyright (c) 2026 Ashutosh Sinha. Proprietary. All rights reserved.
"""The questions each banking-risk fragment answers and the fragments it combines with (doc keys `questions` and `combines-with`, Rachana libraries 1.4.x):
the catalogue's ranker scores a request against the questions (a close one gets a bonus) and hands the partners to the agent when it picks a second fragment.
Merged into the specs of br_spec_a.py and br_spec_b.py by build_banking_risk.py."""

EXTRA: dict[str, dict] = {}


def x(name: str, questions: list[str], combines: list[tuple[str, str]]) -> None:
    EXTRA[name] = {"questions": questions, "combines_with": [{"fragment": f, "how": h} for f, h in combines]}


x("var-es-strip", ["What are our headline VaR, expected shortfall, P&L today and limit use?", "Give me the headline risk figures for the firm in one row.",
                   "How big is VaR and ES today and how much of the limit is used?"],
  [("banking-risk/var-trend-limit", "the history under the headline row"), ("banking-risk/var-by-desk-bars", "the desks behind the headline")])
x("var-headline", ["What is the firm's 1-day 99% VaR today?", "How much VaR do we have and what changed since yesterday?"],
  [("banking-risk/var-trend-limit", "the same VaR over time"), ("banking-risk/limit-utilisation-gauge", "how close it is to the limit")])
x("limit-utilisation-gauge", ["How much of the VaR limit is used?", "How close is this desk to its limit?", "Is the limit breached and how much headroom is left?"],
  [("banking-risk/status-alert", "the state said in words"), ("banking-risk/limit-utilisation-table", "all the limits next to it")])
x("limit-utilisation-table", ["Show the limit utilisation by book, the breaches first.", "Which limits are nearly used up?", "How much headroom does each limit have?"],
  [("banking-risk/limit-breach-list", "the ones in breach, with actions"), ("banking-risk/limit-utilisation-gauge", "one limit in detail")])
x("limit-breach-list", ["Which limits are breached? Let me act on them.", "List the limits over their warning level with acknowledge and raise buttons.",
                        "What breaches does the risk manager need to see today?"],
  [("banking-risk/limit-hierarchy-tree", "where in the limit tree the breach sits"), ("banking-risk/status-alert", "a banner above the list")])
x("limit-hierarchy-tree", ["Drill down the limit hierarchy from firm to desk to book.", "Where in the hierarchy is the limit breached?"],
  [("banking-risk/limit-breach-list", "the breaches as rows"), ("banking-risk/desk-tabs", "a tab per desk")])
x("desk-tabs", ["Give me a tab per desk with its VaR, limit, status and P&L.", "Show each desk on its own tab."],
  [("banking-risk/limit-hierarchy-tree", "the drill beside the tabs")])
x("desk-card-group", ["Give me a card per desk with a status and a commentary.", "Show every desk as a card with VaR, limit used and P&L."],
  [("banking-risk/status-alert", "a banner for the worst desk")])
x("top-movers-table", ["What moved most today? Show the top P&L movers.", "Which trades moved the P&L the most?"],
  [("banking-risk/pnl-by-desk-bars", "the desks the movers belong to")])
x("trade-table", ["Show me the trades and positions with search and sort.", "List the trades of this book."],
  [("banking-risk/trade-event-timeline", "the same trades over time")])
x("stress-scenario-table", ["What do the stress scenarios cost, the worst first?", "Show the stress test results."],
  [("banking-risk/backtest-zone", "model performance next to stress"), ("banking-risk/scenario-histogram", "the scenario distribution")])
x("var-contributors", ["What makes up the VaR? Which positions contribute most?", "Who contributes most to the desk VaR?"],
  [("banking-risk/pnl-waterfall-bridge", "the move being explained"), ("banking-risk/explain-note", "the written explanation")])
x("trade-event-timeline", ["Show trades booked and events on a timeline.", "What happened to this book over the last weeks?"],
  [("banking-risk/var-trend-limit", "the VaR on the same dates")])
x("news-list", ["What is the latest news about this counterparty?", "Show the newest headlines with their source."],
  [("banking-risk/counterparty-card", "the name the news is about")])
x("counterparty-card", ["Show the counterparty at a glance: rating, country, sector, exposure, limit used.", "Give me the card of this counterparty.",
                        "Who is this counterparty and how much do we have with them?"],
  [("banking-risk/pfe-profile", "its exposure through time"), ("banking-risk/collateral-summary", "its collateral")])
x("counterparty-table", ["List the counterparties with their exposure, rating and status.", "Which counterparties are we most exposed to?"],
  [("banking-risk/exposure-by-group-bars", "the same exposure by group")])
x("collateral-summary", ["What collateral is held and posted, with haircuts?", "Show the collateral of this counterparty."],
  [("banking-risk/counterparty-card", "the counterparty it belongs to")])
x("pd-lgd-ead-table", ["Show PD, LGD and EAD by obligor with the expected loss.", "Which obligors carry the most expected loss?"],
  [("banking-risk/credit-stage-mix", "the stage mix above the table")])
x("live-desk-monitor", ["Monitor intraday P&L and limits live.", "Show the desks ticking with their status."],
  [("banking-risk/intraday-pnl-curve", "the firm curve above the desks"), ("banking-risk/limit-utilisation-gauge", "the firm limit")])
x("explain-note", ["Why did the VaR move? Explain it in words.", "Write what changed and what is behind it."],
  [("banking-risk/pnl-waterfall-bridge", "the bridge it explains"), ("banking-risk/var-contributors", "the contributors it names")])
x("pnl-tiles-row", ["What is P&L today, month to date and year to date?", "Show P&L as three tiles."],
  [("banking-risk/pnl-by-desk-bars", "the desks behind the P&L")])
x("exposure-strip", ["What is our counterparty exposure, PFE and collateral in one row?", "Give me the headline credit exposure figures."],
  [("banking-risk/exposure-by-group-bars", "the split by group"), ("banking-risk/exposure-heat-map", "rating by sector")])
x("lcr-gauge", ["Do we meet the liquidity coverage ratio?", "How much HQLA do we have against net outflows?"],
  [("banking-risk/status-alert", "the position in words")])
x("status-alert", ["Say the state of the limits in words: a breach, a warning or fine.", "Give me a banner that follows the status."],
  [("banking-risk/limit-breach-list", "the rows behind the banner")])
x("var-trend-limit", ["Show VaR history against the limit for the last 250 days.", "How has VaR moved against its limit?"],
  [("banking-risk/var-es-strip", "today's figures above the history"), ("banking-risk/backtest-chart", "the P&L against it")])
x("var-by-desk-bars", ["Show VaR and expected shortfall by desk as bars.", "Which desk carries the most VaR?"],
  [("banking-risk/limit-utilisation-table", "the limit of each desk")])
x("pnl-by-desk-bars", ["Show P&L by desk ranked as bars.", "Which desks made and lost money today?"],
  [("banking-risk/top-movers-table", "the movers"), ("banking-risk/pnl-tiles-row", "the totals")])
x("pnl-waterfall-bridge", ["Bridge yesterday's VaR to today's through its effects.", "Show the P&L attribution as a waterfall."],
  [("banking-risk/var-contributors", "the contributors"), ("banking-risk/explain-note", "the words")])
x("scenario-histogram", ["Show the distribution of the scenario P&L behind the VaR.", "How are the 500 scenarios spread, and where is the tail?"],
  [("banking-risk/var-contributors", "who sits in the tail")])
x("pfe-profile", ["Show expected and potential future exposure through time against the limit.", "How does the exposure to this counterparty develop?"],
  [("banking-risk/counterparty-card", "the counterparty"), ("banking-risk/collateral-summary", "the collateral against it")])
x("exposure-by-group-bars", ["Show exposure by rating as ranked bars I can click to filter.", "Where is the exposure concentrated by sector, country or region?",
                             "Split the counterparty exposure by rating."],
  [("banking-risk/exposure-heat-map", "two dimensions at once"), ("banking-risk/counterparty-table", "the counterparties behind a bar")])
x("exposure-heat-map", ["Show exposure by rating and sector as a heat map.", "Which rating and sector pairs hold the most exposure?"],
  [("banking-risk/exposure-by-group-bars", "one dimension as bars")])
x("risk-factor-heat-map", ["Show risk-factor sensitivities as a heat map.", "Which factors and maturities is the book most sensitive to?"],
  [("banking-risk/sensitivity-ladder", "the same numbers as a table")])
x("sensitivity-ladder", ["Show the sensitivities as a table by risk factor and bucket.", "Give me the sensitivity ladder with totals."],
  [("banking-risk/risk-factor-heat-map", "the same numbers as colours")])
x("credit-stage-mix", ["How is the loan book split by IFRS 9 stage?", "What share of the book is in stage 2 and stage 3?"],
  [("banking-risk/pd-lgd-ead-table", "the obligors behind the stages")])
x("backtest-chart", ["Show daily P&L against VaR with the exceptions.", "On which days did the loss exceed VaR?"],
  [("banking-risk/backtest-zone", "the verdict on those exceptions")])
x("backtest-zone", ["How is the VaR model performing? How many exceptions and which zone?", "Is the backtest green, amber or red?"],
  [("banking-risk/backtest-chart", "the exceptions it counts"), ("banking-risk/stress-scenario-table", "stress next to backtest")])
x("intraday-pnl-curve", ["Show intraday P&L minute by minute as a live line.", "How has the firm P&L moved since the open?"],
  [("banking-risk/live-desk-monitor", "the desks under the curve")])
