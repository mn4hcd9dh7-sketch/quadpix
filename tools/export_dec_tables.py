"""Canonical-decoder tables for dec_huff, derived from the encoder ROMs (matlab/accel/rom_<mode>_<V|C>.hex).

Writes, for mode in {nopred, dpcm} and table in {V, C}:
  matlab/accel/dec_<mode>_<T>_sym.hex   256 lines, 2 hex digits: symbols sorted by (code length, value)
  matlab/accel/dec_<mode>_<T>_lim.hex    16 lines (index = code length, 0 unused), 10 hex digits:
                                         count (3 hex) | first code (4 hex) | base index (3 hex)
Canonical rule (same as canonical_codes.m / quadpix_decode.m canon()): codes of one length are consecutive,
first[l] = (first[l-1] + count[l-1]) << 1, base[l] = number of symbols with a shorter code.
Run from the project root: python tools/export_dec_tables.py   (re-run whenever the ROMs are retrained)
"""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ACC = os.path.join(ROOT, "matlab", "accel")

for mode in ("nopred", "dpcm"):
    for t in ("V", "C"):
        rows = [int(l, 16) for l in open(os.path.join(ACC, f"rom_{mode}_{t}.hex")).read().split()]
        lens = [r >> 16 for r in rows]
        codes = [r & 0x7FFF for r in rows]
        order = sorted(range(256), key=lambda s: (lens[s], s))
        count = [0] * 16
        for l in lens: count[l] += 1
        first, base, c, i = [0] * 16, [0] * 16, 0, 0
        for l in range(1, 16):
            first[l], base[l] = c, i
            c, i = (c + count[l]) << 1, i + count[l]
        # self-check: every encoder code word decodes back to its symbol with these tables
        for s in range(256):
            l, code = lens[s], codes[s]
            assert first[l] <= code < first[l] + count[l] and order[base[l] + code - first[l]] == s, (mode, t, s)
        with open(os.path.join(ACC, f"dec_{mode}_{t}_sym.hex"), "w") as f:
            f.writelines(f"{s:02X}\n" for s in order)
        with open(os.path.join(ACC, f"dec_{mode}_{t}_lim.hex"), "w") as f:
            f.writelines(f"{count[l]:03X}{first[l]:04X}{base[l]:03X}\n" for l in range(16))
        print(f"dec_{mode}_{t}: lengths {min(x for x in lens if x)}..{max(lens)}, all 256 code words decode back")
