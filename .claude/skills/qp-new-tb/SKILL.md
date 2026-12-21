---
name: qp-new-tb
description: Create a new QuadPix testbench skeleton that follows the house rules (falling-edge drive/sample, one PASS/FAIL line, vectors relative to rtl/, zeroed stimulus) and register it in rtl/Makefile. Use when the user wants a new test for a module.
argument-hint: "<module under test> [test name]"
---

# /qp-new-tb

1. Read the module's ports (`rtl/**/<module>.sv`), its spec section, and one
   existing testbench of the same kind as a model: `tb/tb_quadpix_enc.sv` for
   an engine, `tb/tb_top_enc.sv` for the top, `tb/tb_stream_fifo.sv` for a
   small block.
2. Write `rtl/tb/tb_<name>.sv`:
   - `` `timescale 1ns/1ps ``, `import quadpix_pkg::*;`, a header comment saying
     what is checked and the run command.
   - Drive and sample **only on the falling edge**; the DUT changes on rising edges.
   - A `check(ok, what)` task that counts errors and prints the first 20.
   - Exactly one final line: `PASS tb_<name>: <what was covered>` or
     `FAIL tb_<name>: <n> errors`, then `$finish`, plus a timeout that
     prints FAIL.
   - Files read relative to `rtl/` (`tb/vectors/...`); every stimulus zeroed
     at the start of each case.
   - Declare everything before use, and avoid the Icarus limits in
     `rtl/README.md`, so that both simulators accept it.
3. Add `test_<name>` to `rtl/Makefile` (with `$(call run,...)`) and to `TESTS`,
   and add a row to the test table in `rtl/README.md`.
4. Run `cd rtl && make test_<name>`. The skeleton must at least compile. Tell
   the user which checks are still TODO.
