# QuadPix (Technion VLSI project 11093): notes for Claude

Image compression accelerator in SystemVerilog: quantize → DPCM → RLE →
Huffman, APB4 control, AXI4-Stream data. Overview in `README.md`; RTL status,
rules and conventions in `rtl/README.md`.

## Earlier Claude sessions

Earlier sessions left summaries in `claude/`. Start by reading the index and
its "Current state and next steps" section:

@claude/INDEX.md

Open a session summary in `claude/sessions/` before you change something it touched.

**At the end of every session** (or when the user asks for a summary), run
`/qp-summary`, which does the following:
1. Write `claude/sessions/YYYY-MM-DD_<short-topic>.md`. Cover what was done,
   which commits, decisions the user made, facts worth knowing, and what is
   still open. Use the same layout as the existing files.
2. Add a line at the top of the table in `claude/INDEX.md` and rewrite its
   "Current state and next steps" section.
3. Commit both. Push only when the user says so.

## Project skills and subagents

`.claude/skills/` (12 skills, `/qp-…`) and `.claude/agents/` (8 subagents)
are specified in `docs/claude_tooling_spec.md`: roles, what each may write,
rules R1–R10, tips and warnings. Follow its rules. Use the skills instead of
ad-hoc work where one fits, e.g. `/qp-verify` after RTL changes, `/qp-track`
for status and planning, `/qp-summary` at the end of a session.

The tracker (`tracker/*.csv`, through `tools/tracker.py`) is the task
database. GitHub Actions posts a daily status report from it
(`.github/workflows/daily-status.yml`).

## Working rules from the user

- **No code "in the air":** every parameter, value or behaviour must trace to
  a line in the spec (`docs/arch_spec.pdf`, section and page). If the spec is
  silent or contradicts itself, say so and fix the spec first.
- The spec is the source of truth; `docs/arch_spec.html` is the source of the
  PDF, and `tools/spec_figs.py` generates `docs/figs/`.
- `cd rtl && make` picks the simulator by itself: Icarus if installed
  (partner, GitHub Actions), else Xcelium (Technion server). Force one with `SIM=`.
- Python on the server is 3.6: scripts in `tools/` must not use newer features.
- Testbenches drive and sample on the falling clock edge (`rtl/README.md`).
