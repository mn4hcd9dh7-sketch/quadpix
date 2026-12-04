"""Summarize results/table_unsplash.csv (fixed ROM tables vs a table per image, DPCM on vs off).

Usage: python tools/unsplash_report.py   -> prints the summary, writes results/table_unsplash.png
"""
import collections
import csv

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

R = list(csv.DictReader(open("results/table_unsplash.csv")))
D = collections.defaultdict(dict)
for r in R:
    D[r["PhotoId"]][(int(r["Step"]), int(r["Pred"]))] = {k: int(r[k]) for k in ("W", "H", "FixedBytes", "PerImageBytes", "RawBytes")}
ids = [k for k, v in D.items() if len(v) == 4]
print(f"{len(ids)} photos")
sizes = np.array([D[i][(1, 0)]["W"] * D[i][(1, 0)]["H"] for i in ids])
print(f"pixels per photo: median {np.median(sizes)/1e6:.2f} M, min {sizes.min()/1e6:.2f} M, max {sizes.max()/1e6:.2f} M")

fig, axes = plt.subplots(1, 2, figsize=(12, 4.4))
for ax, step in zip(axes, (1, 4)):
    orig = sizes.sum()
    fx = {p: np.array([min(D[i][(step, p)]["FixedBytes"], D[i][(step, p)]["RawBytes"]) for i in ids]) for p in (0, 1)}
    ow = {p: np.array([min(D[i][(step, p)]["PerImageBytes"], D[i][(step, p)]["RawBytes"]) for i in ids]) for p in (0, 1)}
    fbest, obest = np.minimum(fx[0], fx[1]), np.minimum(ow[0], ow[1])
    gap = fbest / obest - 1                                   # how much bigger the fixed-table stream is
    name = "lossless" if step == 1 else "step 4 (max error 2)"
    print(f"\n=== {name} ===")
    print(f"total ratio  fixed tables: {orig/fbest.sum():.2f}   table per image: {orig/obest.sum():.2f}   (fixed stream {100*(fbest.sum()/obest.sum()-1):.1f}% bigger)")
    print(f"per photo, fixed stream bigger by: median {100*np.median(gap):.1f}%, 90th pct {100*np.percentile(gap,90):.1f}%, "
          f"99th pct {100*np.percentile(gap,99):.1f}%, worst {100*gap.max():.1f}%")
    print(f"fixed tables, DPCM off: x{orig/fx[0].sum():.2f}   DPCM on: x{orig/fx[1].sum():.2f}   "
          f"DPCM wins on {np.mean(fx[1] <= fx[0])*100:.1f}% of photos")
    print(f"always DPCM on costs {100*(fx[1].sum()/fbest.sum()-1):.2f}% vs best per photo")
    print(f"own table, DPCM off: x{orig/ow[0].sum():.2f}   DPCM on: x{orig/ow[1].sum():.2f}")
    g_on = fx[1] / ow[1] - 1; g_off = fx[0] / ow[0] - 1
    print(f"fixed-vs-own gap, median per photo: DPCM on {100*np.median(g_on):.1f}%, DPCM off {100*np.median(g_off):.1f}%")
    exp = np.array([D[i][(step, 1)]["FixedBytes"] > D[i][(step, 1)]["RawBytes"] for i in ids])
    print(f"photos that expand with DPCM on (need raw fallback): {exp.sum()} ({100*exp.mean():.2f}%)")
    cr = sizes / fbest
    print(f"per-photo ratio with fixed tables: 10th pct x{np.percentile(cr,10):.2f}, median x{np.median(cr):.2f}, 90th pct x{np.percentile(cr,90):.2f}")
    bpp = 8 * fbest / sizes
    print(f"per-photo bits/pixel (fixed): mean {bpp.mean():.3f}, std {bpp.std(ddof=1):.3f};  "
          f"ratio mean {cr.mean():.2f}, std {cr.std(ddof=1):.2f};  gap mean {100*gap.mean():.2f}%, std {100*gap.std(ddof=1):.2f}%")
    worst = np.argsort(-gap)[:5]
    print("largest gaps:", ", ".join(f"{ids[k]} ({100*gap[k]:.0f}%, x{cr[k]:.1f})" for k in worst))
    ax.hist(100 * gap, bins=np.linspace(0, 40, 41), color="#2257C4")
    ax.axvline(100 * np.median(gap), color="#B4561A", lw=2, label=f"median {100*np.median(gap):.1f}%")
    ax.set_title(f"{name}: {len(ids)} Unsplash photos", fontsize=10)
    ax.set_xlabel("fixed-table stream bigger than a per-image table by (%)"); ax.set_ylabel("photos"); ax.legend()
fig.tight_layout(); fig.savefig("results/table_unsplash.png", dpi=110)
