# QuadPix RTL

SystemVerilog for the QuadPix encoder/decoder accelerator (project 11093).
Source of truth: `docs/arch_spec.pdf` (QuadPix-ARCH-001 v0.3), `docs/uarch_plan.pdf`,
`docs/decisions_2026-12-05.md`. Golden model: `matlab/accel/quadpix_encode.m`, `quadpix_decode.m`.

```
make            # from rtl/: lint + all tests; uses Icarus Verilog 12 if installed, else Xcelium (xrun)
make SIM=xcelium   # force a simulator (SIM=icarus or SIM=xcelium)
```

## Layout and status

| File | Block | Status |
|---|---|---|
| `quadpix_pkg.sv` | parameters, register map, error codes, `quantize()` / `reconstruct()` | done, tested (`tb_pkg_arith`) |
| `quadpix_top.sv` | ports, resets, register file, CDC, clock control, 4 stream FIFOs, engines | wired |
| `common/sync_2ff.sv` | 2-FF synchronizer (levels) | done |
| `common/toggle_sync.sv` | pulse synchronizer | done |
| `common/reset_sync.sv` | async assert / sync release reset | done |
| `common/clock_gate.sv` | latch + AND clock gate, replaceable cell | done |
| `common/stream_fifo.sv` | valid/ready FIFO, `ASYNC = 0/1` (Gray pointers) | done, tested (`tb_stream_fifo`) |
| `mem/huff_rom.sv` | one Huffman table, synchronous read, `$readmemh` | done, tested (via `tb_enc_front`) |
| `ctrl/quadpix_apb_regs.sv` | APB4 slave, 13 registers, IRQ, START rules | done, tested (`tb_top_smoke`, `tb_ctrl`) |
| `ctrl/quadpix_cdc.sv` | all pclk ↔ core crossings, DONE/ERR events | done, tested (`tb_ctrl`) |
| `ctrl/quadpix_clk_ctrl.sv` | throttle, on/off, soft resets, START hand-over | done, tested (`tb_ctrl`, 3 builds) |
| `enc/enc_unpack.sv` | E0 beats → pixels, position, input checks | done, tested (`tb_quadpix_enc`) |
| `enc/enc_predq.sv` | E1 closed-loop predict + quantize | done, tested (`tb_enc_front`) |
| `enc/enc_rle.sv` | E2 runs 1–256 | done, tested (`tb_enc_front`) |
| `enc/enc_huff.sv` | E3 code lookup (4 ROMs), raw literal | done, tested (`tb_enc_front`) |
| `enc/enc_pack.sv` | E4/E5 header, bit packer, flush, TKEEP | done, tested (`tb_enc_pack`) |
| `enc/enc_ctrl.sv` | encoder FSM, config latch, errors, cycles | done, tested (`tb_quadpix_enc`, `tb_top_enc`) |
| `enc/quadpix_enc.sv` | encoder wrapper | **complete encoder, tested** |
| `dec/dec_bitread.sv` | D0 header parser + bit window | done, tested (`tb_quadpix_dec`) |
| `dec/dec_huff.sv` | D1 canonical Huffman decoder (tables: `tools/export_dec_tables.py`) | done, tested (`tb_quadpix_dec`) |
| `dec/dec_runexp.sv` | D2 run expander | done, tested (`tb_dec_back`) |
| `dec/dec_invpq.sv` | D3 inverse predict + de-quantize | done, tested (`tb_dec_back`) |
| `dec/dec_pack.sv` | D4 pixels → beats, TUSER/TLAST/TKEEP | done, tested (`tb_quadpix_dec`) |
| `dec/dec_ctrl.sv` | decoder FSM, header results, errors, cycles | done, tested (`tb_quadpix_dec`, `tb_top_dec`) |
| `dec/quadpix_dec.sv` | decoder wrapper | **complete decoder, tested** |

Schematics of every module, generated from this RTL by Yosys + netlistsvg, plus a hand-laid top level: `docs/schematics.pdf` (rebuild: `python tools/schematics.py`, `python tools/schematic_top.py`).

Every block is written. Register-level equations and cycle traces for all of them: `docs/uarch_spec.pdf` (QuadPix-UARCH-001 v0.3); runnable model: `tools/uarch_model.py`.

## Tests

| Target | What it checks |
|---|---|
| `make lint` | whole design compiles (`-Wall`) |
| `make test_fifo` | `stream_fifo` sync + async at 3 clock ratios, 4 × 4000 words, order and no loss |
| `make test_front` | E1→E2→E3 on all 56 vector cases: reconstructed pixels, run count and **payload bytes byte-exact** vs the golden model; random throttle and back-pressure |
| `make test_pack` | E1→E5 on all 56 cases: **every stream byte** (header and payload), TKEEP, TLAST, byte count, EXPANDED, one DONE pulse; random throttle and back-pressure |
| `make test_enc` | the whole encoder engine: 56 cases byte-exact back to back with random stalls; 1 pixel/clock (1,536 pixels in 1,545 clocks); error codes 1–3; START ignored in ERROR; recovery after reset |
| `make test_dec` | the whole decoder engine: 56 streams exact back to back with random stalls (every pixel, TUSER, TLAST, TKEEP, DEC_SIZE/MODE); speed (1,536 pixels in 1,551 clocks); damaged streams → error codes 8, 9, 10 (twice), 12, 13 (twice); recovery. Removing the stop at the last pixel (uarch R5) gives 217 errors |
| `make test_back` | E1→E2→D2→D3 loopback on all 56 cases: decoded pixels, first/last flags |
| `make test_smoke` | `quadpix_top` over APB: ID, reset values, PSTRB, PSLVERR, CDC of EN/GATED |
| `make test_ctrl` | `quadpix_top` control path, 3 builds (71 MHz pclk + sync FIFOs with cclk = aclk, 10 MHz pclk + async FIFOs with a separate 161 MHz cclk, gated clocks): START rejected when off / busy / in ERROR, BUSY at once, tiny frames still interrupt, START right after SRST, SRST empties the FIFOs, throttled FIFO writes, FIFOs drain with the engine off. Uses a stand-in for `enc_ctrl`. Against commit 5186a13 it fails 14 checks |
| `make test_top_enc` | **56 images through `quadpix_top`** as software and a DMA would: APB configuration, START, streams with random gaps and back-pressure, interrupt, STATUS, ENC_OUT_BYTES, ENC_CYCLES, IRQ_STATUS; byte-exact. aclk 135 MHz, cclk 200 MHz (three clock domains) |
| `make test_top_dec` | **56 streams decoded through `quadpix_top`** (APB, DMA, irq, STATUS, DEC_SIZE, DEC_MODE, DEC_CYCLES, IRQ_STATUS), then **56 encode→decode loopbacks with both engines running at once** (`m_enc_axis` wired to `s_dec_axis`); exact. Two builds, three clock domains: aclk 50 MHz (a quarter of the core) and 263 MHz (faster than the core), cclk 200 MHz |
| `make test_arith` | dumps the `quantize()`/`reconstruct()` table (compared with Python) |

Test vectors: `tb/vectors/<case>_{pix,enc,dec}.hex` (one byte per line) and `index.txt`
(`name W H step pred stream_bytes runs`, step 0 = raw), exported by `matlab/tests/export_test_vectors.m`.

## Order of work (milestones M2–M4)

1. ~~`enc_pack`~~ done (15 Dec).
2. ~~`enc_unpack`, `enc_ctrl`, `tb_quadpix_enc`, `tb_top_enc`~~ done (15 Dec). **M2 reached: the encoder works through the whole chip.**
3. ~~decoder tables, `dec_bitread`, `dec_huff`, `dec_pack`, `dec_ctrl`, `tb_quadpix_dec`, `tb_top_dec`~~ done (16 Dec). **M3 reached: encoder and decoder work through the whole chip, also together.**
4. `tb_quadpix_top.sv`: driver-style test (configure over APB, stream through, IRQ, status), corrupted streams, soft reset, throttle. **= M4**
5. Protocol assertions (AXI-Stream: data stable while `valid & !ready`; APB phase order), random back-pressure on all four ports.
6. The 210-image regression (needs a vector export of the full images).

## Design rules

1. **A FIFO at every stream port** (in `quadpix_top`), parameter `ASYNC_AXI`. No logic between a port and its FIFO; protocol checks live after it, in the engine.
2. **The core never sees `aclk` by name**: it runs on `cclk`, a top-level port since spec v0.3.2 (three clocks, `ASYNC_AXI = 1`, async stream FIFOs). With `ASYNC_AXI = 0` tie `cclk` to `aclk`.
3. **The throttle (`ce`) acts on the core side only**; port TREADY comes from the FIFOs.
4. **One `reset_sync` per clock**, even while clocks are shared.
5. **Every pclk ↔ core signal goes through `quadpix_cdc`**, except quasi-static configuration (stable while busy) and `res_*` results (read only after DONE/ERR).
6. **Valid/ready everywhere**: `in_ready = ce && (!out_valid || out_ready)` for a plain register stage; data held while stalled.
7. **Encoder and decoder share the arithmetic** (`quadpix_pkg`). Exception: lossless decode uses `x = (p + sym) mod 256` (see `dec_invpq.sv`).
8. **Technology-specific cells in one wrapper each** (`clock_gate`, `huff_rom`, FIFO memory): decision 4 (ASIC or FPGA) is still open.
9. **The engine reset clears both FIFOs of that engine, on both sides** (each side through its own `reset_sync`). A FIFO refuses writes while in reset. Resetting one side of an async FIFO alone corrupts it.
10. **Gate the write into a FIFO with `ce`** (`m_valid = out_valid & ce` in the engine wrappers): the FIFO takes a word on every clock, a throttled stage holds its word for several.
11. **FIFOs run on the ungated core clock** and move data only when the engine's `ce = 1` (`ce = throttle & EN` in every build), so switching an engine off never traps data.
12. **Events cross as pulses, states as levels**: DONE/ERR reach the register file both as 2-FF levels (STATUS) and as toggle-synchronized events (IRQ_STATUS, end of a pending START).

## Conventions

- Files: one module per file, file name = module name. Active-low resets `*_rst_n`, async assert.
- `always_ff` for flops, continuous `assign` for datapath logic. **Avoid `always_comb` that writes and reads the same variable**: Icarus can re-trigger it forever at zero delay (this hung `dec_invpq`).
- Testbenches drive and sample on the **falling** clock edge (the DUT only changes on rising edges), print exactly one `PASS ...` or `FAIL ...` line, and read files relative to `rtl/`. Sampling TREADY or TVALID just after a rising edge reads the next cycle's value and sends a beat twice (this broke the first version of `tb_top_enc`). Zero every stimulus at the start of each case.
- Icarus limits met so far: no joining of string parameters at elaboration (join at run time, see `huff_rom`), no whole-array literal assignment, `$fgets` needs a `reg`, `$urandom(seed)` needs a variable, no `break` or `return` in loops/tasks, no `automatic` on a variable inside a block, nested `fork`/`disable` in a task can crash `vvp`, and `force` needs a `wire` (not a `logic` driven by a port).
- Defines: `QPX_GATE_CLOCKS` (real ICG per engine; default is clock enables), `QPX_FPGA`, `QPX_ASIC_ICG` (see `clock_gate.sv`).

## Decisions to confirm (found while writing)

| # | Question | Current choice in RTL |
|---|---|---|
| 1 | Reset value of CTRL.ENC_EN / DEC_EN | 0: engines off (gated) until software enables them |
| 2 | When is STATUS.CFG_IGNORED cleared? | by an accepted ENC_START (and the IRQ_STATUS bit by W1C) |
| 3 | START while the engine is off, busy or in ERROR, or with SRST in the same write | rejected, flagged as CFG_IGNORED (+ IRQ) |
| 3a | START after a soft reset | software waits until STATUS shows neither BUSY nor ERR; a START during the reset itself is held and delivered after it |
| 3b | Soft reset while the DMA still streams | the engine's FIFOs are emptied and refuse data during the reset: stop the DMA first |
| 4 | After an input error, drain the input stream to TLAST? | open (decisions 2026-12-05) - proposal: yes |
| 5 | Clock gating on by default? | no: clock enables (simulation-safe, FPGA-friendly); `QPX_GATE_CLOCKS` for ASIC |
