<!-- Copyright (c) 2026 Ashutosh Sinha. Proprietary. All rights reserved. -->
> **DRAFT.** The owner publishes this text; nothing here has been posted.
# From GenAI to GenUI: let the model describe the screen, not write it

A model can write a dashboard in seconds. Whether anyone can trust it, over permissioned risk data, is another matter.

In risk technology the request is rarely "give me a number". It is "give me the screen": my desks, the breaches first, figures that keep moving. Dashboards take a backlog to build, and model-written HTML puts unreviewed code next to sensitive data.

So I have been building and testing, in my spare time, a smaller hand-over. The agent writes a description of the screen, not code. A checker validates it and sends back errors the agent can repair. The data host stays in charge of roles, and rows never pass through the model. The browser then draws the live screen, with links intact, and in the latest release paints it panel by panel while the agent is still writing.

The limits are real. The quality of the reviewed building blocks matters more than the model, I have not benchmarked any of this, and the public sample is a mock agent over synthetic data, there to show the mechanism.

Write-up with diagrams and related work: https://medium.com/@ajsinha/let-the-agent-describe-the-screen-not-write-it-32cd1746ce3e
Sample code: https://github.com/drishti-platform/drishti-genui-sample

My open question: how are you keeping LLM-generated interfaces governed over permissioned data? Where would you draw the line on what an agent is allowed to produce?

#GenerativeAI #RiskTechnology #SoftwareArchitecture
