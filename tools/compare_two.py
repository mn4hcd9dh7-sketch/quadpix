"""MED -> Huffman  versus  Quantize/4 -> DPCM -> RLE -> Huffman, plus two error-reduction variants, on all 210 images.

A  MED (JPEG-LS) -> Huffman                                   lossless
B  Quantize /4 -> DPCM -> RLE -> Huffman (current design)       max error 2
C  Odd step 3, closed loop -> RLE -> Huffman                    max error 1
D  Auto per image: lossless if fine detail < 2 levels, else C   max error 1
R  Step 1 (lossless) DPCM -> RLE -> Huffman, reference          lossless

Sizes are exact Huffman sizes (per-image tables, 256-byte table per Huffman stage). Every chain is reconstructed
and its error measured. Hardware time = cycle model at 200 MHz: encoder 1 pixel/clock; decoder 1 code word/clock
(MED: 1 code word per pixel; RLE chains: 2 per run).
Usage: python compare_two.py <images_dir> <out_csv>
"""
import csv, glob, heapq, os, sys
import numpy as np
from PIL import Image
from scipy import ndimage

IMG, OUT = sys.argv[1], sys.argv[2]
FCLK = 200e6
G = np.exp(-(np.arange(-5, 6) ** 2) / (2 * 1.5 ** 2)); G /= G.sum()


def huff_bits(sym):
    f = np.bincount(np.asarray(sym).ravel(), minlength=256).astype(float); f = f[f > 0]
    if len(f) == 1: return f.sum()
    heap = [(w, [i]) for i, w in enumerate(f)]; heapq.heapify(heap); L = np.zeros(len(f))
    while len(heap) > 1:
        w1, a = heapq.heappop(heap); w2, b = heapq.heappop(heap)
        L[a + b] += 1; heapq.heappush(heap, (w1 + w2, a + b))
    return (f * L).sum()


def rle(sym):
    v = sym.ravel()
    last = np.r_[np.nonzero(np.diff(v))[0], v.size - 1]
    lens = np.diff(np.r_[-1, last]); n = -(-lens // 256)
    vals = np.repeat(v[last], n); cnt = np.full(n.sum(), 256); cnt[np.cumsum(n) - 1] = lens - 256 * (n - 1)
    return vals, cnt


def rle_huff(sym):
    vals, cnt = rle(sym)
    return (huff_bits(vals) + huff_bits(cnt - 1)) / 8 + 512 + 8, len(vals)


def med_residual(x):
    a = np.c_[np.zeros((x.shape[0], 1)), x[:, :-1]]
    b = np.r_[np.zeros((1, x.shape[1])), x[:-1]]
    c = np.r_[np.zeros((1, x.shape[1])), a[:-1]]
    p = a + b - c
    hi, lo = c >= np.maximum(a, b), c <= np.minimum(a, b)
    p[hi] = np.minimum(a, b)[hi]; p[lo] = np.maximum(a, b)[lo]
    return np.mod(x - p, 256).astype(int)


def open_loop(x, step):
    q = np.round(x / step); d = np.mod(np.c_[q[:, :1], np.diff(q, axis=1)], 256).astype(int)
    return d, np.minimum(q * step, 255)


def closed_loop(x, step):
    H, W = x.shape; rec = np.zeros((H, W)); q = np.zeros((H, W), int); pred = np.zeros(H)
    for j in range(W):
        qq = np.round((x[:, j] - pred) / step); rc = np.clip(pred + qq * step, 0, 255)
        q[:, j] = qq; rec[:, j] = rc; pred = rc
    return np.mod(q, 256), rec


def filt(a):
    return ndimage.correlate1d(ndimage.correlate1d(a, G, axis=0, mode="reflect"), G, axis=1, mode="reflect")[5:-5, 5:-5]


def ssim(a, b):
    C1, C2 = (0.01 * 255) ** 2, (0.03 * 255) ** 2
    ma, mb = filt(a), filt(b)
    va, vb, cab = filt(a * a) - ma ** 2, filt(b * b) - mb ** 2, filt(a * b) - ma * mb
    return float((((2 * ma * mb + C1) * (2 * cab + C2)) / ((ma ** 2 + mb ** 2 + C1) * (va + vb + C2))).mean())


def hp(a): return a - ndimage.uniform_filter(a, 3)


cats = ['textured', 'blobs', 'high_frequency', 'medical', 'qr_barcodes', 'natural', 'gradients_noise']
rows = []
for cat in cats:
    for f in sorted(glob.glob(os.path.join(IMG, cat, '*.png'))):
        x = np.asarray(Image.open(f)).astype(float); n = x.size
        mask = x > 10 if cat == 'medical' else np.ones_like(x, bool)
        hx = hp(x); amp = hx[mask].std()
        out = {}
        out['A'] = (huff_bits(med_residual(x)) / 8 + 256 + 8, n, x)          # one code word per pixel
        s, r = open_loop(x, 4);  b, runs = rle_huff(s); out['B'] = (b, runs, r)
        s, r = closed_loop(x, 3); b, runs = rle_huff(s); out['C'] = (b, runs, r)
        s, r = open_loop(x, 1);  b, runs = rle_huff(s); out['R'] = (b, runs, r)
        out['D'] = out['R'] if amp < 2 else out['C']
        for k in ['A', 'B', 'C', 'D', 'R']:
            b, words, rec = out[k]
            e = rec - x; mse = float((e ** 2).mean())
            hr = hp(rec)
            det = 100.0 if np.allclose(hr[mask], hx[mask]) else 100 * float(np.corrcoef(hx[mask], hr[mask])[0, 1])
            rows.append(dict(category=cat, image=os.path.basename(f), variant=k, orig=n, bytes=round(b),
                             ratio=n / b, bpp=8 * b / n, max_err=float(np.abs(e).max()), mse=mse,
                             psnr=float('inf') if mse == 0 else 10 * np.log10(255 ** 2 / mse),
                             ssim=1.0 if mse == 0 else ssim(x, rec), detail=det, detail_amp=amp,
                             hw_enc_ms=1000 * (n + 16) / FCLK,
                             hw_dec_ms=1000 * ((n if k == 'A' else max(n, 2 * words)) + 16) / FCLK,
                             lossless_chosen=int(k == 'D' and amp < 2)))
        print(cat, os.path.basename(f), flush=True)
with open(OUT, 'w', newline='') as fh:
    w = csv.DictWriter(fh, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
