---
name: qp-verify
description: Run the QuadPix RTL regression (lint + all testbenches, or named ones) with the available simulator and triage every failure as DUT bug, testbench race or tool difference. Use after any change under rtl/, or when the user asks "do the tests pass?".
argument-hint: "[make targets, e.g. test_enc test_ctrl] [--both]"
---

# /qp-verify

1. Launch the **tb-verifier** agent (Agent tool, `subagent_type: tb-verifier`).
   Pass it the targets from `$ARGUMENTS` (default: everything) and the current
   commit (`git rev-parse --short HEAD`, and say if the tree has uncommitted
   changes).
2. With `--both`, if both `xrun` and `iverilog` exist, launch two tb-verifier
   agents in parallel, one per simulator (`SIM=xcelium`, `SIM=icarus`), and
   compare their results. A test that passes on one simulator and fails on
   the other is almost always a testbench race or a tool issue.
3. Relay the result to the user: the `n/m PASS` line, each FAIL with its triage
   and suggested fix. Don't fix anything unless the user asks. If they do, use
   `/qp-implement` or edit directly, then run `/qp-verify` again.
4. If everything passes and a tracker task was about tests, offer to mark it
   done (`/qp-track`).
