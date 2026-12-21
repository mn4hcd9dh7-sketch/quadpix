# QuadPix decisions, 5 December 2026

Answers to the open and proposed items of the Architecture Specification v0.2 (Table 1 and Table 14). To be folded into spec v0.3.

| # | Question | Decision | Notes |
|---|---|---|---|
| 1 | Clock domains | **Two clocks now** (pclk for APB, aclk for engines and streams); extend later to three domains | Keep the CDC design of spec §8.7 (toggle and 2-FF synchronizers, quasi-static configuration). Planned extension to **three domains: APB (pclk), AXI (stream/DMA clock) and QuadPix core**; then the four stream channels cross through asynchronous FIFOs (see below). |
| 2 | Target clock | **200 MHz** (aclk) | |
| 3 | Area budget | **No limit; report usage** | |
| 4 | Implementation target | **Not decided** (ASIC or FPGA) | Keep RTL technology-neutral: clock gate and RAM as replaceable wrapper cells. |
| 5 | Frames per START | **One image per START** | |
| 6 | Huffman tables | **Fixed ROM** | Loadable tables evaluated and rejected: docs/huffman_tables.md §7 |
| 7 | Output / input FIFO depth | **64 × 32 bit**, parameter FIFO_DEPTH | Chosen by us; confirm with RTL simulation under DMA back-pressure |
| 8 | Maximum image size | **65535 × 65535** (header limit) | |
| 9 | Cycle counters | **Yes** (ENC_CYCLES, DEC_CYCLES) | |
| 10 | Pixel depth | **8 bit** (RTL parameterized by PIXEL_W) | |
| 11 | Data path | **AXI4-Stream, 32 bit**, external DMA | |
| 12 | Frame marking | **TUSER = start of frame, TLAST = end of frame** | Chosen by us |
| 13 | TKEEP | **Added** on all four stream ports (W·H need not be a multiple of 4) | Closes open issue 9 |
| 14 | Stream header | **Written by the encoder**, format v2 | |
| 15 | Control bus | **APB4** | |
| 16 | Extras | **Clock gating per engine + frequency change** (CLK_DIV clock-enable throttle) | |
| 17 | Expanding images | **ENC_EXPANDED flag + software re-encodes in raw mode** | Chosen by us |
| 18 | Corruption and errors | **Reported**: engine stops, error code in STATUS, interrupt | |

## Still open

- ASIC or FPGA.
- Stream CRC-32 trailer / header CRC (Integration Guide §7.4).
- Decoder draining in_dec to TLAST after an error (Integration Guide §5.4).

## Plan for the three-domain extension (APB, AXI, QuadPix core)

| Crossing | Now (2 clocks) | With 3 clocks |
|---|---|---|
| APB ↔ core: START, SRST, EN, status | toggle / 2-FF synchronizers | unchanged |
| APB ↔ core: MODE, SIZE, CLK_DIV, counters | quasi-static, no synchronizer | unchanged |
| AXI ↔ core: in_enc, out_enc, in_dec, out_dec | same clock, no crossing | **4 asynchronous FIFOs** (Gray-code pointers, 2-FF pointer synchronizers) |

To make the extension a parameter change instead of a redesign, the first RTL already places one FIFO at each of the four stream ports (the 64 × 32 FIFOs of decision 7), with a parameter `ASYNC_AXI` (0 = synchronous FIFO, 1 = asynchronous FIFO, same ports). With 4 pixels per beat, the AXI clock may run as low as a quarter of the core clock without slowing the engines.

## Update 2026-12-21: three clock domains done

Decision 1 is now implemented: `cclk` is a top-level port and `ASYNC_AXI = 1` by default (spec v0.3.2, §8.7.4). aresetn resets the core too (synchronized into cclk); there is no third reset pin. `ASYNC_AXI = 0` still builds, with cclk tied to aclk.
