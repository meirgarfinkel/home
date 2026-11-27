# homedocs: requirements

Not ported yet (phase 4). The source is the old repo's `REQUIREMENTS.md` (homedocs `1e1c1e2`, 0.13.0), which
also records the model choices, the speed budget and the experiments tried and not kept.

What will change in the port: the Qt window and its "Paper" look go (installers and updates
stay, per ADR 0010, in a form still to decide); "web or
mobile versions" moves from not planned to the point of the app.

To look at in phase 4: Semantica, a knowledge-graph and GraphRAG framework (see TODO "Later"). It's adopted
only if it improves the eval and fits the 8 GB, CPU-only, few-dependencies rules.

Decided ahead of the port (ADR 0015): one shared set of folders per install; setup says plainly that everyone
who can reach HomeDocs can ask about every file in them.
