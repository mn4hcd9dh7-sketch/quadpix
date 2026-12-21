# QuadPix (Technion VLSI project 11093): notes for Claude

Image compression accelerator in SystemVerilog: quantize → DPCM → RLE →
Huffman, APB4 control, AXI4-Stream data. Overview in `README.md`; RTL status,
rules and conventions in `rtl/README.md`.

## Earlier Claude sessions

Earlier sessions left summaries in `claude/`. Start by reading the index and
its "Current state and next steps" section:

@claude/INDEX.md

Open a session summary in `claude/sessions/` before you change something it touched.

**At the end of every session** (or when the user asks for a summary):
1. Write `claude/sessions/YYYY-MM-DD_<short-topic>.md`. Cover what was done,
   which commits, decisions the user made, facts worth knowing, and what is
   still open. Use the same layout as the existing files.
2. Add a line at the top of the table in `claude/INDEX.md` and rewrite its
   "Current state and next steps" section.
3. Commit both. Push only when the user says so.

## Project skills and subagents

`.claude/skills/` holds the project's skills and `.claude/agents/` its
subagents. The plan and status are in `.claude/skills/README.md`.

## Working rules from the user

- **No code "in the air":** every parameter, value or behaviour must trace to
  a line in the spec (`docs/arch_spec.pdf`, section and page). If the spec is
  silent or contradicts itself, say so and fix the spec first.
- The spec is the source of truth; `docs/arch_spec.html` is the source of the
  PDF, and `tools/spec_figs.py` generates `docs/figs/`.
- This server has Xcelium, not Icarus: run the tests with
  `cd rtl && make SIM=xcelium`. Plain `make` uses Icarus, for the partner's setup.
- Testbenches drive and sample on the falling clock edge (`rtl/README.md`).
