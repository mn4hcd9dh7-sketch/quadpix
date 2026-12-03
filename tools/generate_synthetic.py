"""Synthetic test images for the VLSI compression study (1920x1080, 8-bit grayscale PNG).

Adds: blobs_11..30, high_frequency extras (chess, stripes, text), qr_barcodes (30), gradients_noise (30).
Every QR code / EAN / UPC barcode is checked to decode on the original image (OpenCV).
Usage:  python generate_synthetic.py <images_dir>
"""
import os, sys, textwrap
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import qrcode
import barcode

import cv2

OUT = sys.argv[1]
W, H = 1920, 1080
FONTS = "/mnt/c/Windows/Fonts/"
rng = np.random.default_rng(11093)
yy, xx = np.mgrid[0:H, 0:W].astype(np.float64)


def save(arr, cat, fn, log, desc):
    d = os.path.join(OUT, cat); os.makedirs(d, exist_ok=True)
    Image.fromarray(np.clip(np.rint(arr), 0, 255).astype(np.uint8), "L").save(os.path.join(d, fn))
    log.setdefault(cat, []).append(f"{fn}\t{desc}")
    print(cat, fn, flush=True)


def ellipse(cx, cy, a, b, ang=0.0, p=2.0, soft=1.0):
    c, s = np.cos(ang), np.sin(ang)
    u = (xx - cx) * c + (yy - cy) * s
    v = -(xx - cx) * s + (yy - cy) * c
    r = (np.abs(u / a) ** p + np.abs(v / b) ** p) ** (1.0 / p)
    return np.clip((1.0 - r) * min(a, b) / soft + 0.5, 0, 1)


log = {}

# ---------------- blobs 11..30: random but reproducible, half of them low contrast ----------------
for i in range(11, 31):
    bg = int(rng.integers(20, 236))
    low = i % 2 == 1                      # odd numbers: hard to tell apart
    d1 = int(rng.integers(3, 12)) if low else int(rng.integers(40, 120))
    d2 = int(rng.integers(3, 12)) if low else int(rng.integers(40, 120))
    l1 = bg + d1 * (1 if bg < 128 else -1)
    l2 = bg + d2 * (1 if rng.random() < 0.5 else -1)
    l2 = int(np.clip(l2, 0, 255))
    a1, a2 = rng.integers(60, 300, 2)
    b1, b2 = (a1 * rng.uniform(0.5, 1.0), a2 * rng.uniform(0.5, 1.0))
    gap = rng.uniform(0.6, 1.6)            # <1 = touching/overlapping
    cx = W / 2; cy = H / 2 + rng.uniform(-150, 150)
    off = (a1 + a2) / 2 * gap
    soft = float(rng.choice([1, 1, 1, 8, 25]))
    p = float(rng.choice([2, 2, 3, 4]))
    img = np.full((H, W), float(bg))
    for lev, x0, a, b in ((l1, cx - off, a1, b1), (l2, cx + off, a2, b2)):
        m = ellipse(x0, cy, a, b, rng.uniform(-0.8, 0.8), p, soft)
        img = img * (1 - m) + lev * m
    save(img, "blobs", f"blobs_{i:02d}.png", log,
         f"bg={bg}, blob1={l1}, blob2={l2}, {'LOW contrast' if low else 'high contrast'}, gap={gap:.2f}, edge_softness_px={soft:g}, shape_p={p:g}")

# ---------------- high frequency extras ----------------
for k, sq in enumerate([3, 5, 6, 12, 24, 32], 6):
    save(((xx // sq + yy // sq) % 2) * 255.0, "high_frequency", f"chess_{k:02d}_sq{sq}px.png", log, f"chessboard, square size {sq}px")
stripes = [("vertical", 1, (xx // 1) % 2), ("horizontal", 2, (yy // 2) % 2), ("diagonal", 2, ((xx + yy) // 2) % 2), ("vertical", 3, (xx // 3) % 2)]
for k, (kind, w, pat) in enumerate(stripes, 1):
    save(pat * 255.0, "high_frequency", f"stripes_{k:02d}_{kind}{w}px.png", log, f"{kind} black/white stripes, {w}px wide")

passages = [
    "It is a truth universally acknowledged, that a single man in possession of a good fortune, must be in want of a wife. "
    "However little known the feelings or views of such a man may be on his first entering a neighbourhood, this truth is so well "
    "fixed in the minds of the surrounding families, that he is considered the rightful property of some one or other of their daughters. ",
    "It was the best of times, it was the worst of times, it was the age of wisdom, it was the age of foolishness, it was the epoch of "
    "belief, it was the epoch of incredulity, it was the season of Light, it was the season of Darkness, it was the spring of hope, "
    "it was the winter of despair, we had everything before us, we had nothing before us. ",
    "Four score and seven years ago our fathers brought forth on this continent, a new nation, conceived in Liberty, and dedicated to "
    "the proposition that all men are created equal. Now we are engaged in a great civil war, testing whether that nation, or any "
    "nation so conceived and so dedicated, can long endure. ",
]
text_specs = [("calibri.ttf", 10, 0), ("consola.ttf", 12, 0), ("segoeui.ttf", 16, 0), ("arial.ttf", 18, 1), ("times.ttf", 12, 0),
              ("verdana.ttf", 24, 0), ("georgia.ttf", 28, 1), ("cour.ttf", 16, 1), ("calibri.ttf", 40, 0), ("times.ttf", 60, 0)]
for k, (font, size, inv) in enumerate(text_specs, 6):
    im = Image.new("L", (W, H), 0 if inv else 255); dr = ImageDraw.Draw(im)
    f = ImageFont.truetype(FONTS + font, size)
    avg = dr.textlength("abcdefghijklmnopqrstuvwxyz ", font=f) / 27.0
    lines = textwrap.wrap(passages[k % 3] * 60, max(10, int((W - 80) / avg)))
    y, lh = 40, int(size * 1.3)
    for ln in lines:
        if y + lh > H - 20: break
        dr.text((40, y), ln, font=f, fill=255 if inv else 0); y += lh
    fn = f"text_{k:02d}_{font.split('.')[0]}{size}pt{'_inv' if inv else ''}.png"
    save(np.asarray(im, float), "high_frequency", fn, log, f"text ({font}, {size}px, {'white on black' if inv else 'black on white'}); public-domain text")

# ---------------- QR codes and barcodes ----------------
qrd = cv2.QRCodeDetector()
bcd = cv2.barcode.BarcodeDetector()


def place(canvas, tile, x, y, dark, light):
    t = np.asarray(tile.convert("L"), float) / 255.0          # 0 = black module, 1 = white
    h, w = t.shape
    canvas[y:y + h, x:x + w] = dark + (light - dark) * t


def check_qr(img, expect):
    ok, decoded, _, _ = qrd.detectAndDecodeMulti(img.astype(np.uint8))
    return bool(ok) and all(e in decoded for e in expect)


def check_bar(img, expect):
    r = bcd.detectAndDecodeWithType(img.astype(np.uint8))
    got = r[1] if len(r) == 4 else r[0]
    got = list(got) if got is not None else []
    return all(any(e in g for g in got) for e in expect)


qr_specs = [  # (module px, ecc, data, dark, light, inverted, copies)
    (12, "H", "VLSI 11093", 0, 255, False, 1), (8, "M", "https://www.technion.ac.il", 0, 255, False, 1),
    (6, "L", "Digital Image Compression Accelerator", 0, 255, False, 1), (4, "Q", "RLE Huffman JPEG " * 4, 0, 255, False, 1),
    (3, "M", "Technion EE " * 10, 0, 255, False, 1), (3, "L", "x" * 60, 0, 255, False, 1),
    (10, "H", "low contrast", 90, 170, False, 1), (6, "M", "low contrast 2", 110, 150, False, 1),
    (8, "Q", "inverted", 0, 255, True, 1), (5, "M", "gray background", 60, 200, False, 1),
    (6, "M", "VLSI project QR", 0, 255, False, 1), (4, "L", "three codes", 0, 255, False, 3),
    (14, "H", "big", 30, 225, False, 1), (5, "H", "Error correction H " * 3, 0, 255, False, 1), (7, "L", "1920x1080 grayscale", 40, 210, False, 1),
]
for k, (box, ecc, data, dark, light, inv, copies) in enumerate(qr_specs, 1):
    canvas = np.full((H, W), float(light if not inv else dark))
    expect = []
    for c in range(copies):
        txt = data if copies == 1 else f"{data} #{c + 1}"
        q = qrcode.QRCode(error_correction=getattr(qrcode.constants, "ERROR_CORRECT_" + ecc), box_size=box, border=4)
        q.add_data(txt); q.make(fit=True)
        tile = q.make_image(fill_color="black", back_color="white").get_image()
        tw, th = tile.size
        x = int((c + 1) * W / (copies + 1) - tw / 2); y = int((H - th) / 2)
        place(canvas, tile, x, y, dark if not inv else light, light if not inv else dark)
        expect.append(txt)
    ok = check_qr(canvas, expect) if not inv else check_qr(255 - canvas, expect)
    save(canvas, "qr_barcodes", f"qr_{k:02d}_m{box}px_{ecc}.png", log,
         f"QR code(s), module {box}px, ECC {ecc}, {copies} code(s), dark={dark} light={light}{', inverted' if inv else ''}, data='{data[:40]}', decodes_on_original={ok}")

bar_specs = [  # (type, data, module px, dark, light, copies)
    ("ean13", "590123412345", 2, 20, 235, 1), ("ean13", "400638133393", 2, 0, 255, 1), ("ean13", "978020137962", 3, 0, 255, 1),
    ("ean13", "501234567890", 5, 0, 255, 1), ("upca", "03600029145", 2, 0, 255, 1), ("upca", "01234567890", 4, 0, 255, 1),
    ("ean8", "9638507", 3, 0, 255, 1), ("ean13", "871125300120", 3, 90, 170, 1), ("ean13", "761234567890", 4, 110, 150, 1),
    ("ean13", "123456789012", 2, 0, 255, 3), ("upca", "72527273070", 3, 40, 210, 1), ("ean8", "5512345", 4, 0, 255, 1),
    ("code128", "VLSI-11093", 3, 0, 255, 1), ("code128", "TECHNION EE 2026", 2, 0, 255, 1), ("code39", "RLE HUFFMAN", 2, 0, 255, 1),
]
for k, (typ, data, mod, dark, light, copies) in enumerate(bar_specs, 1):
    canvas = np.full((H, W), float(light))
    expect = []
    for c in range(copies):
        b = barcode.get(typ, data if copies == 1 else data[:-1] + str((int(data[-1]) + c) % 10))
        modules = "".join(b.build())                       # '1' = bar module, '0' = space module
        quiet, bar_h = 10 * mod, 200 if copies == 1 else 140
        tile = Image.new("L", (len(modules) * mod + 2 * quiet, bar_h + 50), 255)
        dr = ImageDraw.Draw(tile)
        for j, m in enumerate(modules):                    # pixel-exact bars: every module is `mod` px wide
            if m == "1": dr.rectangle([quiet + j * mod, 10, quiet + (j + 1) * mod - 1, 10 + bar_h], fill=0)
        dr.text((tile.width // 2, bar_h + 14), b.get_fullcode(), fill=0, anchor="mt", font=ImageFont.truetype(FONTS + "consola.ttf", 28))
        x = int((W - tile.width) / 2); y = int((c + 1) * H / (copies + 1) - tile.height / 2)
        place(canvas, tile, x, y, dark, light)
        expect.append(b.get_fullcode())
    ok = check_bar(canvas, expect) if typ in ("ean13", "upca", "ean8") else "n/a (OpenCV reads EAN/UPC only)"
    save(canvas, "qr_barcodes", f"bar_{k:02d}_{typ}_m{mod}px.png", log,
         f"{typ.upper()} barcode(s) '{data}', module {mod}px, {copies} code(s), dark={dark} light={light}, decodes_on_original={ok}")

# ---------------- smooth gradients and noise ----------------
def smooth_field(scale, seed):
    r = np.random.default_rng(seed)
    small = r.standard_normal((H // scale + 2, W // scale + 2))
    im = Image.fromarray(((small - small.min()) / (np.ptp(small) + 1e-9) * 255).astype(np.uint8)).resize((W, H), Image.BICUBIC)
    return np.asarray(im, float)


grads = [
    ("linear horizontal 0-255", xx / (W - 1) * 255), ("linear vertical 30-220", 30 + yy / (H - 1) * 190),
    ("linear diagonal", (xx + yy) / (W + H - 2) * 255), ("shallow horizontal 100-120 (banding test)", 100 + xx / (W - 1) * 20),
    ("shallow vertical 60-70", 60 + yy / (H - 1) * 10), ("radial bright center", 255 - np.hypot(xx - W / 2, yy - H / 2) / np.hypot(W / 2, H / 2) * 200),
    ("radial dark center", 20 + np.hypot(xx - W / 2, yy - H / 2) / np.hypot(W / 2, H / 2) * 200),
    ("vignette", 200 * (1 - 0.6 * ((xx - W / 2) ** 2 / (W / 2) ** 2 + (yy - H / 2) ** 2 / (H / 2) ** 2))),
    ("sky-like (vertical + soft clouds)", 90 + yy / H * 90 + 0.15 * (smooth_field(240, 1) - 128)),
    ("fog (very smooth random field)", smooth_field(270, 2) * 0.6 + 50), ("smooth random field, finer", smooth_field(120, 3) * 0.8 + 20),
    ("sinusoidal slow waves", 128 + 80 * np.sin(xx / 300) * np.cos(yy / 260)), ("two-tone soft ramp", 60 + 140 / (1 + np.exp(-(xx - W / 2) / 120))),
    ("conical (angle)", (np.arctan2(yy - H / 2, xx - W / 2) + np.pi) / (2 * np.pi) * 255), ("smooth hills", smooth_field(360, 4) * 0.9 + 10),
]
for k, (desc, g) in enumerate(grads, 1):
    save(g, "gradients_noise", f"grad_{k:02d}.png", log, desc)

base_flat = np.full((H, W), 128.0)
base_grad = 40 + xx / (W - 1) * 170
nr = np.random.default_rng(99)
noise = [
    ("gaussian sigma 5 on flat gray", base_flat + 5 * nr.standard_normal((H, W))),
    ("gaussian sigma 10 on flat gray", base_flat + 10 * nr.standard_normal((H, W))),
    ("gaussian sigma 20 on flat gray", base_flat + 20 * nr.standard_normal((H, W))),
    ("gaussian sigma 40 on flat gray", base_flat + 40 * nr.standard_normal((H, W))),
    ("gaussian sigma 10 on gradient", base_grad + 10 * nr.standard_normal((H, W))),
    ("gaussian sigma 25 on gradient", base_grad + 25 * nr.standard_normal((H, W))),
    ("uniform white noise 0-255", nr.uniform(0, 256, (H, W))),
    ("salt and pepper 1% on gray", np.where(nr.random((H, W)) < 0.01, nr.choice([0, 255], (H, W)), 128)),
    ("salt and pepper 10% on gray", np.where(nr.random((H, W)) < 0.10, nr.choice([0, 255], (H, W)), 128)),
    ("low light: dark gradient + Poisson noise", nr.poisson(np.clip(base_grad / 12, 0, None)) * 12.0),
    ("speckle (multiplicative) on gradient", base_grad * (1 + 0.25 * nr.standard_normal((H, W)))),
    ("film grain (blurred noise) on gray", base_flat + 30 * (smooth_field(2, 5) - 128) / 64),
    ("gaussian sigma 15 on two blobs", (lambda b: b + 15 * nr.standard_normal((H, W)))(
        128 * (1 - ellipse(600, 540, 230, 230)) + 200 * ellipse(600, 540, 230, 230) * (1 - ellipse(1320, 540, 230, 230)) + 60 * ellipse(1320, 540, 230, 230))),
    ("gaussian sigma 20 on chessboard 16px", ((xx // 16 + yy // 16) % 2) * 200 + 28 + 20 * nr.standard_normal((H, W))),
    ("random gray levels per 8x8 block", np.kron(nr.integers(0, 256, (H // 8, W // 8)), np.ones((8, 8)))),
]
for k, (desc, g) in enumerate(noise, 1):
    save(g, "gradients_noise", f"noise_{k:02d}.png", log, desc)

for cat, lines in log.items():
    p = os.path.join(OUT, cat, "SOURCES.txt")
    new = {l.split("\t")[0] for l in lines}
    old = open(p, encoding="utf-8").read().splitlines() if os.path.exists(p) else \
        ["Synthetic, generated with tools/generate_synthetic.py (numpy/Pillow/qrcode/python-barcode). 1920x1080 grayscale."]
    keep = [l for l in old if l.split("\t")[0] not in new]       # re-running replaces, never duplicates
    with open(p, "w", encoding="utf-8") as f:
        f.write("\n".join(keep + lines) + "\n")
