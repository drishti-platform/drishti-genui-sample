<!-- Copyright (c) 2026 Ashutosh Sinha. Proprietary. All rights reserved. -->
# LinkedIn post (draft)

Working in capital-markets risk technology, I keep meeting the same problem.
Someone asks a question about counterparty exposure or limits, and what they want is a screen, not a number.
That screen has to respect permissions, and it has to stay live.

Dashboards take a backlog to build.
A model that writes HTML is quick, but I would not want unreviewed code running beside risk data.

So I have been trying a smaller hand-over.
The agent writes a description of the screen, not code.
A checker validates it and returns errors the agent can repair.
The server keeps the data, roles and masks in charge, so rows never pass through the model.
The browser then paints the live screen, with links intact.

It follows the same instinct as my last piece: let the model do the flexible part, and keep the deterministic part deterministic.

Honest limits: the quality of the reviewed building blocks matters more than the model. The newest release paints the screen panel by panel while the agent writes it, and each piece is checked before it is drawn; the write-up says what is still to come.

Full write-up with architecture and related work: <MEDIUM_LINK>

My open question: how are you keeping LLM-generated interfaces deterministic and governed, especially over permissioned data? Where has this approach failed for you, or where would you draw the line differently?

#GenerativeAI #RiskTechnology #SoftwareArchitecture #MCP

---

## Alternative opening lines

1. "A model can write a dashboard in seconds. Whether anyone can trust it over permissioned risk data is another matter."
2. "What if the agent only described the screen, and the server decided what it was allowed to show?"
