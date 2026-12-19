<!-- managed by boilerplate sha256=046a660e5a1baeab5e48bf7eadacdbc67ba0cf67ef5ee7a3b01ecddf7ef1a213 -->
# Agent rules

Managed by boilerplate; do not edit by hand.

- **Limits.** A file holds at most 250 code lines (blank and comment-only lines do not count).
  A function has at most 5 parameters, 10 branches, 40 statements and complexity 10.
- **Plan before code.** List the modules, each one's layer and single job, and its expected size.
- **One job per module.** Keep I/O, logic and formatting in separate modules. No grab-bag modules.
- **Layers.** Keep I/O at the edges: logic modules never import I/O modules (the layer rules arrive with `[architecture]`).
- **Interfaces** (Protocol, `interface`, trait) only where a second implementation or a test double exists.
- **Branching.** More than 3 cases on a kind that will grow become a table or a strategy.
- **Deep modules.** A small interface with real behaviour behind it. No single-use wrappers or pass-through layers.
- **When a check fails, restructure.** Restructure the code; never suppress a finding and never delete comments to fit.
