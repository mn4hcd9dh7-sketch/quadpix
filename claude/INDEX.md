# Claude session log: QuadPix (project 11093)

What earlier Claude sessions did in this repo. Newest first. Each line links to
the full summary in `claude/sessions/`. Read the summary of a session before
changing what it touched.

| Date | Summary | Topics |
|---|---|---|
| 2026-12-21 | [GitHub setup, package docs, spec v0.3.1, merge, Xcelium, skills, tracker](sessions/2026-12-21_github-merge-spec-xcelium.md) | gh login, `quadpix_pkg` spec references, spec figure fixes, merged `rtl-skeleton`, `make` all PASS on Xcelium, 12 skills + 8 agents (`docs/claude_tooling_spec.md`), tracker + daily report |

## Current state and next steps

*Keep this section current: update it at the end of every session (`/qp-summary`).*

**State (2026-12-21):** `main` has the complete encoder and decoder RTL;
`cd rtl && make` passes 13/13 on Xcelium. Spec is v0.3.1 in HTML (PDFs still
v0.3). Tooling: 12 skills (`/qp-…`), 8 agents, tracker (`tracker/`), and a daily
GitHub report, specified in `docs/claude_tooling_spec.md`.

**Next steps:** the live list is the tracker. Run `python3 tools/tracker.py next`
or `/qp-track`. Top items on 2026-12-21:
1. T031: run the daily-status workflow once by hand (pushing it needs the `workflow` scope).
2. T033: set milestone due dates (ask the user).
3. T018: check that the Icarus regression passes (first daily report).
4. T019: test error code 11 `DEC_BAD_CODE`.
5. T021: `tb_quadpix_top`, the driver-style full-chip test (M4).
6. T025: implementation target ASIC/FPGA, blocked on the supervisor; it blocks synthesis.
