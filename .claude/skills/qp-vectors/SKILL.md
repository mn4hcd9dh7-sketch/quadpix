---
name: qp-vectors
description: Export golden test vectors from the QuadPix MATLAB model (pixels, expected stream, expected decoded image) for the RTL testbenches - the 56 small cases or the full 210-image regression. Use when vectors are missing, the golden model changed, or for the 210-image regression (tracker T023/T024).
argument-hint: "[small | full]"
---

# /qp-vectors

1. Read `matlab/tests/export_test_vectors.m` to see what it exports and where:
   `rtl/tb/vectors/<case>_{pix,enc,dec}.hex` plus `index.txt`, with columns
   `name W H step pred stream_bytes runs`; step 0 means raw.
2. MATLAB: `command -v matlab`. If missing, say so: the vectors must be
   exported where MATLAB exists, then committed. Don't try to rewrite the golden
   model in another language, because the vectors must come from the
   bit-exact model.
3. **small** (default): run
   `matlab -batch "addpath('matlab/accel','matlab/tests','matlab/codecs'); export_test_vectors"`
   from the repo root, then `git diff --stat rtl/tb/vectors`. If vectors
   changed, the golden model changed: run `/qp-verify` and tell the user what
   changed.
4. **full** (210 images): the test images are not in git (`.gitignore`; source
   lists in `images/**/SOURCES.txt`, download scripts in `tools/`). Check that
   they exist locally first. Full-size vectors are large: write them outside git
   (e.g. `rtl/build/vectors_full/`, which is ignored) and point the regression
   testbench at that folder. Commit the export script, not the data.
5. Sanity checks that need no MATLAB: each `<case>_pix.hex` and `_dec.hex` has
   exactly W×H lines, each `_enc.hex` has `stream_bytes` lines (per
   `index.txt`), and every case in `index.txt` has its three files.
