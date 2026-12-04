"""Summarize results/table_robustness.csv and plot the fixed-table training histograms.

Usage: python tools/table_report.py
Writes results/table_train_hist.png and results/table_robustness.png, prints the summary tables.
"""
import csv
import collections

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

H = list(csv.DictReader(open("results/table_train_hist.csv")))
R = list(csv.DictReader(open("results/table_robustness.csv")))
for r in R:
    for k in ("W", "H", "Step", "Pred", "Runs", "FixedBytes", "PerImageBytes", "RawBytes", "LongestVcodeUsed"):
        r[k] = int(float(r[k]))

# ---------------- 1. the fixed histogram ----------------
sym = np.arange(256)
signed = np.where(sym < 128, sym, sym - 256)
fig, ax = plt.subplots(2, 2, figsize=(12, 6.5))
for j, (mode, title) in enumerate((("dpcm", "DPCM on: value = residual (x - left)"), ("nopred", "DPCM off: value = pixel itself"))):
    cnt = np.array([float(h[f"V_count_{mode}"]) for h in H])
    ln = np.array([int(h[f"V_len_{mode}"]) for h in H])
    p = cnt / cnt.sum()
    xs = signed if mode == "dpcm" else sym
    o = np.argsort(xs)
    ax[0, j].bar(xs[o], p[o], width=1.0, color="#2257C4")
    ax[0, j].set_yscale("log"); ax[0, j].set_ylim(1e-8, 1)
    ax[0, j].set_title(title, fontsize=10); ax[0, j].set_ylabel("share of all runs")
    ax[1, j].step(xs[o], ln[o], where="mid", color="#B4561A")
    ax[1, j].set_ylabel("code length (bits)"); ax[1, j].set_ylim(0, 17)
    ax[1, j].set_xlabel("value symbol" + (" (signed residual)" if mode == "dpcm" else " (quantized pixel)"))
    top = np.argsort(-p)[:3]
    print(f"[{mode}] top value symbols:", ", ".join(f"{xs[t]:+d}: {100*p[t]:.1f}% ({ln[t]} bits)" for t in top),
          f"| shortest {ln.min()} bits, longest {ln.max()} bits")
fig.suptitle("Fixed ROM value tables: training histogram (top) and code length (bottom)", fontsize=11)
fig.tight_layout(); fig.savefig("results/table_train_hist.png", dpi=110)

cC = np.array([float(h["C_count_dpcm"]) for h in H]); lC = np.array([int(h["C_len_dpcm"]) for h in H])
pc = cC / cC.sum()
print(f"[dpcm] run length 1: {100*pc[0]:.1f}% ({lC[0]} bits), 2: {100*pc[1]:.1f}% ({lC[1]} bits), 256: {100*pc[255]:.2f}% ({lC[255]} bits)")

# ---------------- 2. robustness ----------------
def group_of(g):
    if g == "real": return "unseen real (wallpapers, portrait, MRI, terrain, logo)"
    if g == "synthetic": return "unseen random synthetic"
    return "dataset test half"

by = collections.defaultdict(dict)   # (group, image, step) -> pred -> row
for r in R:
    by[(r["Group"], r["Image"], r["Step"])][r["Pred"]] = r

def table(step):
    agg = collections.defaultdict(lambda: np.zeros(7))
    lines = []
    for (g, img, s), d in by.items():
        if s != step: continue
        orig = d[0]["W"] * d[0]["H"]
        fixed = {p: min(d[p]["FixedBytes"], d[p]["RawBytes"]) for p in (0, 1)}
        own = {p: min(d[p]["PerImageBytes"], d[p]["RawBytes"]) for p in (0, 1)}
        bf, bo = min(fixed.values()), min(own.values())
        a = agg[group_of(g)]
        a += [orig, bf, bo, fixed[0], fixed[1], 1 if fixed[1] <= fixed[0] else 0, 1]
        lines.append((g, img, orig / bf, orig / bo, orig / fixed[0], orig / fixed[1], d[1]["LongestVcodeUsed"]))
    print(f"\n=== step {step} ({'lossless' if step == 1 else 'max error 2'}) — total ratio, best of DPCM on/off, raw fallback applied ===")
    print(f"{'group':58s} {'fixed':>7s} {'per-img':>8s} {'gap':>6s} | {'DPCM off':>8s} {'DPCM on':>8s} {'DPCM wins':>9s}")
    for k, a in sorted(agg.items()):
        print(f"{k:58s} {a[0]/a[1]:7.2f} {a[0]/a[2]:8.2f} {100*(a[1]/a[2]-1):5.0f}% | {a[0]/a[3]:8.2f} {a[0]/a[4]:8.2f} {int(a[5]):4d}/{int(a[6])}")
    return lines

L1 = table(1)
L4 = table(4)

print("\n=== lossless, per image (unseen sets only) ===")
print(f"{'image':28s} {'fixed':>7s} {'per-img':>8s} {'off':>7s} {'on':>7s} {'longest V code':>14s}")
for g, img, f, o, off, on, lv in sorted(L1):
    if g in ("real", "synthetic"):
        print(f"{g[:4]+'/'+img:28s} {f:7.2f} {o:8.2f} {off:7.2f} {on:7.2f} {lv:14d}")

# chart: per-image fixed vs own ratio, lossless, unseen sets
pts = [(f, o, g) for g, img, f, o, *_ in L1]
fig, ax = plt.subplots(figsize=(6.5, 5.5))
for g, c, lab in (("real", "#2257C4", "unseen real"), ("synthetic", "#B4561A", "unseen synthetic")):
    xy = np.array([(o, f) for f, o, gg in pts if gg == g])
    ax.scatter(xy[:, 0], xy[:, 1], s=28, c=c, label=lab, zorder=3)
xy = np.array([(o, f) for f, o, gg in pts if gg.startswith("test_")])
ax.scatter(xy[:, 0], xy[:, 1], s=14, c="#9AA6B2", label="dataset test half", zorder=2)
lim = [0.8, max(xy.max(), 400)]
ax.plot(lim, lim, "k--", lw=1, label="fixed = per-image")
ax.set_xscale("log"); ax.set_yscale("log"); ax.set_xlim(lim); ax.set_ylim(lim)
ax.set_xlabel("ratio with its own Huffman table"); ax.set_ylabel("ratio with the fixed ROM tables")
ax.set_title("Lossless: fixed tables vs a table per image", fontsize=11); ax.legend(fontsize=8)
fig.tight_layout(); fig.savefig("results/table_robustness.png", dpi=110)
