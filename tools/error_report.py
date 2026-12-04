"""Summarize results/error_unsplash.csv: pixel-error distribution, its std, and the spread across photos.

Usage: python tools/error_report.py   -> prints the summary, writes results/error_unsplash.png
"""
import csv
import collections

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

NAMES = {"model_s4": "golden model today, step 4 (quantize, then DPCM)",
         "spec_s3": "spec / RTL, closed-loop step 3",
         "spec_s4": "spec / RTL, closed-loop step 4"}
R = collections.defaultdict(list)
for r in csv.DictReader(open("results/error_unsplash.csv")):
    R[r["Design"]].append(r)

fig, ax = plt.subplots(1, 2, figsize=(12, 4.4))
vals = np.arange(-2, 3)
colors = {"model_s4": "#9AA6B2", "spec_s3": "#2257C4", "spec_s4": "#B4561A"}
for j, (d, rows) in enumerate(R.items()):
    cnt = np.array([[int(r[k]) for k in ("e_m2", "e_m1", "e_0", "e_p1", "e_p2")] for r in rows]).sum(0)
    n = cnt.sum()
    p = cnt / n
    mean = (p * vals).sum(); std = np.sqrt((p * (vals - mean) ** 2).sum()); mse = (p * vals ** 2).sum()
    per = {k: np.array([float(r[k]) for r in rows]) for k in ("MeanErr", "StdErr", "MSE", "PSNR")}
    print(f"\n=== {NAMES[d]} — {len(rows)} photos, {n/1e9:.2f} billion pixels ===")
    print("pixel error distribution: " + "  ".join(f"{v:+d}: {100*q:6.3f}%" for v, q in zip(vals, p)))
    print(f"all pixels pooled: mean error {mean:+.4f}, std {std:.4f}, MSE {mse:.4f}, PSNR {10*np.log10(255**2/mse):.2f} dB, "
          f"max |error| {max(int(r['MaxAbsErr']) for r in rows)}")
    for k, lab in (("MeanErr", "mean error"), ("StdErr", "error std"), ("MSE", "MSE"), ("PSNR", "PSNR (dB)")):
        a = per[k]
        print(f"  per photo {lab:11s}: mean {a.mean():8.4f}  std {a.std(ddof=1):7.4f}  min {a.min():8.4f}  "
              f"1st pct {np.percentile(a,1):8.4f}  median {np.median(a):8.4f}  99th pct {np.percentile(a,99):8.4f}  max {a.max():8.4f}")
    off = (j - 1) * 0.27
    ax[0].bar(vals + off, 100 * p, width=0.27, color=colors[d], label=NAMES[d])
    ax[1].hist(per["PSNR"], bins=np.linspace(44, 56, 61), color=colors[d], alpha=0.75, label=NAMES[d])
ax[0].set_xticks(vals); ax[0].set_xlabel("pixel error (reconstructed − original)"); ax[0].set_ylabel("% of all pixels")
ax[0].set_title("Error distribution, all photos pooled", fontsize=10); ax[0].legend(fontsize=7.5)
ax[1].set_xlabel("PSNR per photo (dB)"); ax[1].set_ylabel("photos"); ax[1].set_title("Spread across photos", fontsize=10)
ax[1].legend(fontsize=7.5)
fig.tight_layout(); fig.savefig("results/error_unsplash.png", dpi=110)
