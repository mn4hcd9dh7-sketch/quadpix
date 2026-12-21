---
name: qp-explain
description: Explain a QuadPix module, protocol, decision or result in plain language for the partner, supervisor or a presentation - grounded in the RTL, the spec (with page references) and the schematics. Use when the user asks "explain X", "how does X work", or wants teaching material.
argument-hint: "<module | protocol | topic> [--page]"
---

# /qp-explain

1. Gather the sources: the spec section (`docs/arch_spec.html`, with the page
   from `docs/arch_spec.pdf`), the uarch section (`docs/uarch_spec.html`), the
   RTL (`rtl/**`), the schematic (`docs/schematics/<module>.svg`), and any
   existing material in `explainers/` or `learn/` (don't duplicate it; link to it).
2. Explain, in this order:
   - **What it is for**: one paragraph.
   - **How data flows through it**: inputs → stages → outputs, with widths.
   - **Timing**: what happens on each clock.
   - **Corner cases and errors**: with error codes.
   - **How it's tested**: which testbench and what it checks.
   Use the project's own names and numbers, and cite the spec as `§x p.N`
   for every claim. If the RTL and the spec disagree, say so plainly.
   That is a finding, not something to smooth over.
3. By default, answer in the chat. With `--page` (or if the user wants to share
   it), write a self-contained HTML page `explainers/<topic>.html` in the style of
   the existing explainers, embedding the schematic SVG.
