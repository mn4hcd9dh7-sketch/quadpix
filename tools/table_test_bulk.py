"""Fixed-table robustness test on thousands of real photos (Unsplash Lite), in Python.

The compressed size is computed exactly like the MATLAB golden model (quadpix_symbols + ROM code lengths):
    fixed    = 8-byte header + ceil(sum of ROM code lengths / 8)
    perimage = 8 + 256 (two tables of 256 x 4-bit lengths) + ceil(optimal Huffman bits / 8)
    raw      = W*H + 8
Modes: step 1 (lossless), 3 and 4 (closed loop), predictor (DPCM) off and on.

Usage:
  python tools/table_test_bulk.py validate             # must reproduce results/table_robustness.csv exactly
  python tools/table_test_bulk.py run N [workers]      # sample N photos, download (cached), test -> results/table_unsplash.csv

Photos are cached in ~/datasets/unsplash_lite/img (outside OneDrive). Unsplash Lite license: download, store and
use internally (see ~/datasets/unsplash_lite/TERMS.md). Only the photo id and the numbers are written to the results.
"""
import csv
import heapq
import io
import math
import os
import random
import sys
import time
import urllib.request
from concurrent.futures import ProcessPoolExecutor, as_completed

import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DS = os.path.expanduser("~/datasets/unsplash_lite")
MODES = [(s, p) for s in (1, 3, 4) for p in (0, 1)]  # (step, pred), closed-loop quantizer

# ROM code lengths, read from the ROM files the RTL uses (matlab/accel/rom_<mode>_<V|C>.hex: 2 hex length, 4 hex code)
def _rom(name):
    return np.array([int(l[:2], 16) for l in open(os.path.join(ROOT, "matlab", "accel", name)).read().split()])


LEN = {p: (_rom(f"rom_{m}_V.hex"), _rom(f"rom_{m}_C.hex")) for p, m in ((0, "nopred"), (1, "dpcm"))}


def symbols(img, pred, step):
    """Port of quadpix_symbols.m: closed-loop predict/quantize -> RLE. Returns run values 0..255 and lengths 1..256."""
    x = img.astype(np.int64)
    h, w = x.shape
    if step == 1:
        s = np.mod(np.concatenate([x[:, :1], np.diff(x, axis=1)], axis=1), 256) if pred else x
    else:
        s = np.empty_like(x)
        p = np.zeros(h, np.int64)
        for c in range(w):                                  # one column at a time, all rows in parallel
            r = x[:, c] - p
            a = np.abs(r)
            m = ((a * 171 + 256) >> 9) if step == 3 else ((a + 1) >> 2)
            q = np.where(r < 0, -m, m)
            s[:, c] = q & 255
            if pred:
                p = np.clip(p + q * step, 0, 255)
    v = s.reshape(-1)
    last = np.concatenate([np.nonzero(np.diff(v) != 0)[0], [v.size - 1]])
    lens = np.diff(np.concatenate([[-1], last]))
    nchk = -(-lens // 256)
    vals = np.repeat(v[last], nchk)
    cnt = np.full(int(nchk.sum()), 256, dtype=np.int64)
    ends = np.cumsum(nchk) - 1
    cnt[ends] = lens - 256 * (nchk - 1)
    return vals, cnt


def huff_bits(counts):
    """Total bits of an optimal Huffman code for these symbol counts (independent of tie-breaking)."""
    c = [int(k) for k in counts if k > 0]
    if len(c) == 1:
        return c[0]
    heapq.heapify(c)
    tot = 0
    while len(c) > 1:
        a = heapq.heappop(c); b = heapq.heappop(c)
        tot += a + b
        heapq.heappush(c, a + b)
    return tot


def measure(img):
    h, w = img.shape
    out = []
    for step, pred in MODES:
        vals, cnt = symbols(img, pred, step)
        lv, lc = LEN[pred]
        fixed = 8 + math.ceil((int(lv[vals].sum()) + int(lc[cnt - 1].sum())) / 8)
        hv = np.bincount(vals, minlength=256); hc = np.bincount(cnt - 1, minlength=256)
        own = 8 + 256 + math.ceil((huff_bits(hv) + huff_bits(hc)) / 8)
        out.append(dict(W=w, H=h, Step=step, Pred=pred, Runs=int(vals.size), FixedBytes=fixed,
                        PerImageBytes=own, RawBytes=w * h + 8, LongestVcodeUsed=int(lv[np.unique(vals)].max())))
    return out


def validate():
    ref = list(csv.DictReader(open(os.path.join(ROOT, "results", "table_robustness.csv"))))
    cache, bad = {}, 0
    for r in ref:
        g = r["Group"]
        p = os.path.join(ROOT, "images_random", g, r["Image"]) if g in ("real", "synthetic") \
            else os.path.join(ROOT, "images", g[5:], r["Image"])
        if p not in cache:
            cache[p] = {(m["Step"], m["Pred"]): m for m in measure(np.asarray(Image.open(p).convert("L")))}
        m = cache[p][(int(r["Step"]), int(r["Pred"]))]
        for k in ("Runs", "FixedBytes", "PerImageBytes", "RawBytes", "LongestVcodeUsed"):
            if m[k] != int(float(r[k])):
                bad += 1
                print("MISMATCH", r["Image"], r["Step"], r["Pred"], k, m[k], r[k])
    print(f"validated {len(ref)} rows from MATLAB, {bad} mismatches")
    return bad == 0


def fetch(pid, url):
    """Download once (1920 px wide JPEG, quality 85) into the cache; returns the local path."""
    path = os.path.join(DS, "img", pid + ".jpg")
    if os.path.exists(path) and os.path.getsize(path) > 0:
        return path
    req = urllib.request.Request(url + ("&" if "?" in url else "?") + "w=1920&fm=jpg&q=85",
                                 headers={"User-Agent": "image-compression-study/1.0"})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                data = r.read()
            tmp = path + ".part"
            open(tmp, "wb").write(data)
            os.replace(tmp, path)
            return path
        except Exception:
            time.sleep(2 * (attempt + 1))
    return None


def job(pid, url):
    path = fetch(pid, url)
    if path is None:
        return pid, None
    try:
        img = np.asarray(Image.open(path).convert("L"))      # ITU-R 601 luma, as MATLAB rgb2gray
    except Exception:
        return pid, None
    return pid, measure(img)


def run(n, workers):
    os.makedirs(os.path.join(DS, "img"), exist_ok=True)
    rows = list(csv.DictReader(open(os.path.join(DS, "photos.tsv000"), encoding="utf-8"), delimiter="\t"))
    random.Random(11093).shuffle(rows)
    pick = rows[:n]
    out = os.path.join(ROOT, "results", "table_unsplash.csv")
    done = set()
    if os.path.exists(out):
        done = {r["PhotoId"] for r in csv.DictReader(open(out))}
    fields = ["PhotoId", "W", "H", "Step", "Pred", "Runs", "FixedBytes", "PerImageBytes", "RawBytes", "LongestVcodeUsed"]
    new = not os.path.exists(out)
    f = open(out, "a", newline="")
    wr = csv.DictWriter(f, fieldnames=fields)
    if new:
        wr.writeheader()
    todo = [(r["photo_id"], r["photo_image_url"]) for r in pick if r["photo_id"] not in done]
    print(f"{len(done)} already done, {len(todo)} to go", flush=True)
    ok = fail = 0
    t0 = time.time()
    with ProcessPoolExecutor(workers) as ex:
        futs = [ex.submit(job, pid, url) for pid, url in todo]
        for i, fu in enumerate(as_completed(futs), 1):
            pid, res = fu.result()
            if res is None:
                fail += 1
            else:
                ok += 1
                for m in res:
                    wr.writerow(dict(PhotoId=pid, **m))
            if i % 250 == 0:
                f.flush()
                print(f"{i}/{len(todo)}  ok {ok}  failed {fail}  {time.time()-t0:.0f}s", flush=True)
    f.close()
    print(f"finished: ok {ok}, failed {fail}, total photos in results {len(done)+ok}", flush=True)


if __name__ == "__main__":
    if sys.argv[1] == "validate":
        sys.exit(0 if validate() else 1)
    run(int(sys.argv[2]), int(sys.argv[3]) if len(sys.argv) > 3 else 8)
