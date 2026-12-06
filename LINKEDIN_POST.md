<!-- Copyright (c) 2026 Ashutosh Sinha. Proprietary. All rights reserved. -->
# LinkedIn post (draft)

Ask a risk analyst a question and you usually get a number.
What they wanted was a screen: their desks, the breaches first, figures that keep moving.

I kept running into the same two options.
A dashboard somebody built last year for an average user.
Or a model that writes HTML, which I would not want running next to real data.

So I tried a third approach.
The agent does not write code. It writes a validated description of a screen (a declarative document), built from reviewed parts.
A checker accepts or rejects it, with errors the agent can repair.
The server stays in charge of the data: rows never pass through the model, and roles and masks are applied as the viewer.
The browser then paints the live screen in place, with links intact.

Two things I am still learning:
- The quality of the reviewed parts matters more than the model. Small models write weaker descriptions; the check and repair loop is what makes them usable.
- Streaming the answer while the agent works is partly built. Some of it waits on releases that are not out yet, and I say which in the write-up.

I wrote it up with the architecture, a real example, and a section on related work (including where other approaches do things better).

Full write-up with architecture and related work: <MEDIUM_LINK>

I would value comments, especially from anyone who has tried to put generated UI in front of governed data.

#GenerativeUI #DataVisualization #MCP #SoftwareArchitecture

---

## Alternative opening lines

1. "A model can write a dashboard in seconds. The harder question is whether anyone can trust it."
2. "What if the agent only described the screen, and the platform decided what it was allowed to do?"
