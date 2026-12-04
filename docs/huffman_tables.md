# QuadPix fixed Huffman tables: retraining, tests and the loadable-table study

Date: 4 December 2026. Status: draft for the supervisor. Companion to the Architecture Specification (QuadPix-ARCH-001 v0.2) and the Integration Guide (QuadPix-INT-001).

## 1. Summary

- The golden model and the ROM tables now use the **closed-loop** quantizer of the specification, steps **1, 3 and 4**, plus **raw** mode and stream **header v2** (open issue 8, except the spec text).
- A rounding bug in the step-4 quantizer was found and fixed in both the RTL package and the golden model (section 2).
- The four ROMs were retrained (images 1–15 of every category, steps 1/3/4 pooled, at most 15 bits) and pass a new ROM unit test (section 4).
- Step 3 now has measured compression ratios (section 5).
- A software-loadable table interface was evaluated and is **not recommended**: at most +3–5 % on real images (and losses where a category's table overfits) for roughly 20–30 % more RTL and verification work (section 7).

## 2. Step-4 quantizer bug (fixed)

`quantize()` used `mag = (|r| + 2) >> 2`, which rounds a tie (|r| = 2) away from zero. In a flat area with value 130 and prediction 128:

| Pixel | p | r = x − p | q | x̂ = p + 4q |
|---|---|---|---|---|
| 1 | 128 | +2 | +1 | 132 |
| 2 | 132 | −2 | −1 | 128 |
| 3 | 128 | +2 | +1 | 132 |
| … | | | | |

The symbol stream alternates +1/−1 forever, so RLE never forms runs. On the blobs category step 4 dropped from ×133 to ×26. With `mag = (|r| + 1) >> 2` the tie rounds toward zero, the error bound stays ±2, and a flat area settles after one pixel. Step 3 has no ties (odd step).

Changed in `rtl/quadpix_pkg.sv`, `matlab/accel/quadpix_symbols.m`, `tools/table_test_bulk.py`, `tools/error_stats_bulk.py`, `tools/spec_figs.py`. The RTL arithmetic was re-simulated (iverilog, `rtl/tb/tb_pkg_arith.sv`): 12 288 cases, 0 mismatches against the golden formulas, error bound respected.

## 3. Table design decisions

| Decision | Choice | Reason |
|---|---|---|
| Number of ROMs | 4 (predictor off/on × value/length), shared by steps 1, 3, 4 | Per-step tables (12 ROMs) were tested: +6 % in lossless, but −3 % at steps 3 and 4 (they overfit the training half) |
| Training set | images 1–15 of each of the 7 categories (105 images) | images 16–30 stay unseen for testing |
| Smoothing | add-one, every symbol gets a code | any image must be encodable |
| Max code length | 15 bits (MAX_CODE_W) | decoder lookup width; longest used: V 15, C 12 |

Old open-loop tables and all old results are kept in `results/openloop_v1/`.

## 4. Tests

| Test | File | Result |
|---|---|---|
| ROM unit test: 256 entries = tables.mat, lengths 1–15 and codes fit, canonical order, prefix-free, complete (Kraft = 1), every code word decodes to its symbol, 20 000-symbol round trip | `matlab/tests/test_rom_tables.m` | 4 ROMs × 7 checks: all pass |
| Decoder error detection: bad magic, version, mode, size 0, truncated header / payload / raw | same file | 7 / 7 detected |
| Sizes 1×1 … 3840×2160 × 4 contents × steps {raw, 1, 3, 4} × predictor off/on: round trip, error ≤ ⌊s/2⌋, byte count | `matlab/tests/test_accel_sizes.m` | 480 / 480 pass |
| Python port bit-exact with MATLAB | `tools/table_test_bulk.py validate` | 924 rows, 0 mismatches |
| RTL test vectors (pixels, expected stream, expected decoded image) | `matlab/tests/export_test_vectors.m` → `rtl/tb/vectors/` | 56 cases |

**Finding: DEC_BAD_CODE is unreachable.** All four tables are complete (Kraft sum exactly 1), so every bit pattern starts with a valid code word. A corrupted payload can only be detected as DEC_RUN_OVERFLOW or DEC_TRUNCATED, and many corruptions decode silently into a wrong image. This supports the stream CRC-32 proposal (Integration Guide §7.4).

**Note for the decoder RTL.** In lossless mode the decoder must rebuild with 8-bit wrap-around, x̂ = (p + symbol) mod 256: the 9-bit q of the encoder cannot be recovered from the 8-bit symbol. `reconstruct()` (clip) is correct only for steps 3 and 4, where |q| ≤ 85.

## 5. Results with the new tables

Ratio = total original bytes ÷ total compressed bytes.

**All 210 images** (`matlab/run_accel_study.m`, predictor chosen per image, raw fallback when an image expands):

| Mode | Max error | Ratio |
|---|---|---|
| Lossless | 0 | ×2.56 |
| Step 3 | 1 | ×3.31 |
| Step 4 | 2 | ×3.71 |

Fixed predictor, all 210: lossless ×1.99 / ×2.38 (off / DPCM), step 3 ×2.74 / ×3.13, step 4 ×2.97 / ×3.51.

**Images the tables never saw**, fixed ROM against a table built for each image (+256 bytes to send it):

| Set | Mode (DPCM on) | Fixed ROM | Own table | Images that expand |
|---|---|---|---|---|
| Test half (105) | lossless | ×2.05 | ×2.42 | 18 |
| | step 3 | ×2.76 | ×3.15 | 4 |
| | step 4 | ×3.10 | ×3.51 | 2 |
| 41 real-world images | lossless / step 3 / step 4 | ×3.99 / ×6.99 / ×10.34 | ×4.37 / ×7.85 / ×11.57 | 0 |
| 10 000 Unsplash photos | lossless | ×1.79 | ×1.91 | 151 |
| | step 3 | ×2.61 | ×2.84 | 0 |
| | step 4 | ×3.16 | ×3.46 | 0 |

With the predictor off, 2 494 of the 10 000 photos expand in lossless mode, so DPCM should be the default and the raw fallback is needed.

## 6. Did the distributions change?

Old (open-loop, steps 1/2/4/8) against new (closed-loop, steps 1/3/4) training histograms:

| ROM | Probability mass that moved | Same length | Within 1 bit | Old table on new symbols |
|---|---|---|---|---|
| DPCM values | 7.4 % | 237 / 256 | 251 / 256 | +6.1 % bits |
| DPCM run lengths | 0.9 % | 148 / 256 | 256 / 256 | −0.4 % |
| No-pred values | 15.2 % | 137 / 256 | 254 / 256 | +1.8 % |
| No-pred run lengths | 1.5 % | 37 / 256 | 256 / 256 | −1.0 % |

DPCM residuals keep the same shape (0: 21 % → 20 %, ±1: 11 % each, ±2: 4.5 % each), and the codes of 0, ±1, ±2, ±3 keep the same lengths. The changes are in the rare large residuals. Run lengths are practically identical (84 % have length 1). Without the predictor the peaks move from 255/8, 255/4, 255/2 (32, 64, 128) to 255/3, 255/4 (85, 64) because the divisors changed. **Conclusion: the tables are robust; even an out-of-date table costs at most about 6 %.**

## 7. Should software be able to load its own tables?

### 7.1 Expected gain

One table per category, trained on that category's training half (the realistic case of an application-specific table), tested on its test half, DPCM on:

| Category | Lossless: ROM → category table | Step 4: ROM → category table |
|---|---|---|
| natural | ×1.33 → ×1.38 (+3.8 %) | ×2.17 → ×2.14 (−1.6 %) |
| medical | ×2.65 → ×2.76 (+4.0 %) | ×4.65 → ×4.80 (+3.2 %) |
| textured | ×1.02 → ×1.07 (+5.0 %) | ×1.56 → ×1.60 (+2.9 %) |
| blobs | ×114 → ×171 (+50 %) | ×133 → ×222 (+67 %), images already tiny |
| QR codes | ×127 → ×193 (+52 %) | ×122 → ×195 (+59 %), images already tiny |
| high-frequency | ×3.26 → ×3.20 (−2.0 %) | ×4.00 → ×3.25 (−18.6 %), overfit |
| gradients/noise | ×1.02 → ×0.85 (−17.4 %) | ×1.48 → ×1.03 (−30.4 %), overfit |
| **all 105 test images** | ×2.05 → ×1.98 (−3.3 %) | ×3.10 → ×2.71 (−12.7 %) |

Even a perfect table per image is only about +13 % over the ROM before its own 256-byte cost. A badly chosen table can lose 30 %.

### 7.2 Cost

| Part | What is needed | Difficulty |
|---|---|---|
| Storage | 4 ROMs become RAMs (≈ 19.5 kbit per engine). A RAM cannot reset to ROM contents, so keep the ROMs and add `TBL_SEL` (reset 0 = ROM): table area doubles | medium |
| APB | `TBL_ADDR` (auto-increment), `TBL_DATA` (4-bit length + 15-bit code); 1 024 writes per load, only while idle | easy |
| CDC | written on pclk, read on aclk: dual-clock RAM or per-word handshake, plus a CDC waiver | hard |
| Invalid tables | a non-prefix or incomplete set of lengths makes undecodable streams with no error; hardware must check the Kraft sum on load | medium |
| Decoder | canonical tables (first code / count per length, sorted symbol list) rebuilt after each load | medium |
| Stream format | table inside the stream (+256 bytes, header v3) or agreed out of band (a mismatch decodes silently into garbage) | medium–hard |
| Verification | twice the modes, load/readback, invalid-table and CDC tests | largest |

Estimated +20–30 % RTL and verification effort.

### 7.3 Recommendation

1. **Keep the fixed ROMs** (decision proposed: AGREED after supervisor review).
2. Optional low-cost variant: a second built-in table set for synthetic graphics (blobs, QR, text), selected by a mode bit `TBL_SET`. One more ROM pair and one header bit; no CDC, no invalid tables, no stream compatibility problem.
3. Record loadable tables as future work with the design of 7.2.

## 8. Spec updates still to do

- Table 6: replace the open-loop numbers with section 5; fill in step 3.
- Open issue 3 (Huffman tables): fixed ROM, retrained; loadable rejected (section 7).
- Open issue 8 (golden model): done except the spec text; test vectors exported.
- §5 quantizer formula: step 4 is (|r| + 1) >> 2.
- Error report on 10 000 photos (`tools/error_stats_bulk.py`) to rerun with the fixed step-4 rounding.

## Reproduce

```
matlab -batch "cd matlab; addpath accel codecs; accel_train_tables(fullfile('..','images'),'accel'); run tests/test_rom_tables.m; run tests/test_accel_sizes.m; table_robustness; run run_accel_study.m; run tests/export_test_vectors.m"
python tools/table_test_bulk.py validate
python tools/table_test_bulk.py run 10000 12
python tools/table_report.py
```
