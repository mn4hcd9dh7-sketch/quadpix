# Claude session log: QuadPix (project 11093)

What earlier Claude sessions did in this repo. Newest first. Each line links to
the full summary in `claude/sessions/`. Read the summary of a session before
changing what it touched.

| Date | Summary | Topics |
|---|---|---|
| 2026-12-21 | [GitHub setup, package docs, spec v0.3.1, merge, Xcelium](sessions/2026-12-21_github-merge-spec-xcelium.md) | gh login, `quadpix_pkg` spec references, spec figure fixes, merged `rtl-skeleton`, root tidy-up, `make SIM=xcelium` all PASS |

## Current state and next steps

*Keep this section current: update it at the end of every session.*

**State (2026-12-21):** `main` has the complete encoder and decoder RTL.
Every test passes under Xcelium (`cd rtl && make SIM=xcelium`). Spec is
v0.3.1 in HTML; the PDFs still show v0.3 figures.

**Next steps, in order:**
1. Re-print `docs/arch_spec.pdf` and `docs/uarch_plan.pdf` from the HTML in Edge.
2. Run `make` under Icarus once (the partner's setup) to confirm both simulators agree.
3. Test error code 11 `DEC_BAD_CODE`: `tb_quadpix_dec` covers 8–10, 12 and 13 but not 11.
4. Make `tb_pkg_arith` check its own results (PASS/FAIL). Its Python
   comparison script is not in the repo.
5. M4: `tb_quadpix_top.sv` (driver-style full-chip test), protocol assertions
   with random back-pressure on all four ports, then the 210-image regression
   (`rtl/README.md` "Order of work").
6. Supervisor decisions: implementation target ASIC/FPGA (decision 24, which
   blocks synthesis), decisions 9, 29, 30 and 31 (spec §13), and the 5 items in
   `rtl/README.md` "Decisions to confirm".
7. Then synthesis (Yosys-ready code) and timing at 200 MHz. Critical paths:
   the predict/quantize loop and the Huffman decoder.
