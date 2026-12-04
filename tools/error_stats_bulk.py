"""Pixel-error statistics of the near-lossless modes on the cached Unsplash photos.

The error e = reconstructed - original depends only on the quantizer (not on the Huffman tables or on
whether the run is coded with fixed or per-image tables). Designs measured:
  model_s4   golden model today: quantize the pixel, then DPCM      x^ = min(4*round(x/4), 255)
  spec_s3    spec / RTL: closed-loop DPCM, step 3                    q = sign(r)*((|r|*171+256)>>9)
  spec_s4    spec / RTL: closed-loop DPCM, step 4                    q = sign(r)*((|r|+1)>>2)  (tie toward zero)
             with r = x - p, x^ = clip(p + q*s, 0, 255), p = previous x^ (0 at each row start)
  (same formulas as rtl/quadpix_pkg.sv quantize()/reconstruct())

Usage: python tools/error_stats_bulk.py [workers]   -> results/error_unsplash.csv (one row per photo and design)
Only photos already in results/table_unsplash.csv are used, so both tests cover the same set.
"""
import csv
import math
import os
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IMG = os.path.expanduser("~/datasets/unsplash_lite/img")
DESIGNS = ("model_s4", "spec_s3", "spec_s4")


def model_open(x, s):
    return np.minimum(np.floor(x / s + 0.5) * s, 255).astype(np.int32)


def spec_closed(x, s):
    h, w = x.shape
    out = np.empty_like(x)
    p = np.zeros(h, dtype=np.int32)
    for c in range(w):
        r = x[:, c] - p
        a = np.abs(r)
        m = ((a * 171 + 256) >> 9) if s == 3 else ((a + 1) >> 2)
        xh = np.clip(p + np.sign(r) * m * s, 0, 255)
        out[:, c] = xh
        p = xh
    return out


def stats(pid):
    x = np.asarray(Image.open(os.path.join(IMG, pid + ".jpg")).convert("L")).astype(np.int32)
    rows = []
    for d in DESIGNS:
        xh = model_open(x, 4) if d == "model_s4" else spec_closed(x, int(d[-1]))
        e = (xh - x).ravel()
        lim = 2 if d.endswith("4") else 1
        assert np.abs(e).max() <= lim, (pid, d, np.abs(e).max())
        cnt = np.bincount(e + 2, minlength=5)
        n = e.size
        mean = float(e.mean()); mse = float((e.astype(np.float64) ** 2).mean())
        rows.append(dict(PhotoId=pid, Design=d, Pixels=n, e_m2=int(cnt[0]), e_m1=int(cnt[1]), e_0=int(cnt[2]),
                         e_p1=int(cnt[3]), e_p2=int(cnt[4]), MeanErr=mean, StdErr=math.sqrt(max(mse - mean ** 2, 0)),
                         MSE=mse, PSNR=10 * math.log10(255 ** 2 / mse) if mse > 0 else float("inf"),
                         MaxAbsErr=int(np.abs(e).max())))
    return rows


if __name__ == "__main__":
    workers = int(sys.argv[1]) if len(sys.argv) > 1 else 12
    ids = sorted({r["PhotoId"] for r in csv.DictReader(open(os.path.join(ROOT, "results", "table_unsplash.csv")))})
    out = os.path.join(ROOT, "results", "error_unsplash.csv")
    fields = ["PhotoId", "Design", "Pixels", "e_m2", "e_m1", "e_0", "e_p1", "e_p2", "MeanErr", "StdErr", "MSE", "PSNR", "MaxAbsErr"]
    with open(out, "w", newline="") as f, ProcessPoolExecutor(workers) as ex:
        wr = csv.DictWriter(f, fieldnames=fields); wr.writeheader()
        for i, rows in enumerate(ex.map(stats, ids, chunksize=8), 1):
            wr.writerows(rows)
            if i % 1000 == 0:
                print(f"{i}/{len(ids)}", flush=True)
    print(f"done: {len(ids)} photos -> {out}")
