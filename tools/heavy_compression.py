"""Heavy JPEG compression experiment: at what quality do text, fine patterns, blobs and codes stop being usable?

For each example image and each JPEG quality it saves the decoded image (as PNG, so nothing is re-compressed),
a 1:1 display crop, and metrics: size, ratio, PSNR, SSIM, plus a task metric:
  blobs  -> contrast kept (% of the original blob-vs-background and blob-vs-blob difference)
  chess / stripes -> pattern contrast kept (% of the original standard deviation in the crop)
  qr / barcode -> does it still decode (OpenCV)
Usage: python heavy_compression.py <images_dir> <out_dir>
"""
import io, json, os, sys
import numpy as np
from PIL import Image
from scipy import ndimage
import cv2



QUALITIES = [50, 20, 10, 5, 2]

# (category, file, kind, crop box x, y, w, h)   crops are aligned to the 8x8 JPEG grid
EXAMPLES = [
    ("high_frequency", "text_06_calibri10pt.png", "text", 0, 0, 480, 272),
    ("high_frequency", "text_01_arial14pt.png", "text", 0, 0, 480, 272),
    ("high_frequency", "text_04_verdana48pt.png", "text", 0, 0, 480, 272),
    ("high_frequency", "chess_03_sq4px.png", "pattern", 0, 0, 480, 272),
    ("high_frequency", "chess_06_sq3px.png", "pattern", 0, 0, 480, 272),
    ("high_frequency", "stripes_01_vertical1px.png", "pattern", 0, 0, 480, 272),
    ("textured", "tex_03.png", "pattern", 720, 400, 480, 272),
    ("textured", "tex_01.png", "pattern", 720, 400, 480, 272),
    ("blobs", "blobs_05.png", "blobs", None, None, None, None),
    ("blobs", "blobs_11.png", "blobs", None, None, None, None),
    ("blobs", "blobs_04.png", "blobs", None, None, None, None),
    ("qr_barcodes", "qr_04_m4px_Q.png", "qr", 800, 384, 320, 312),
    ("qr_barcodes", "qr_05_m3px_M.png", "qr", 800, 384, 320, 312),
    ("qr_barcodes", "bar_02_ean13_m2px.png", "bar", 760, 384, 400, 312),
    ("medical", "med_05.png", "photo", 720, 400, 480, 272),
    ("medical", "med_13.png", "photo", 720, 360, 480, 272),
    ("medical", "med_29.png", "photo", 720, 400, 480, 272),
    ("natural", "nat_21.png", "photo", 560, 280, 480, 272),
    ("natural", "nat_25.png", "photo", 1072, 360, 480, 272),
]

G = np.exp(-(np.arange(-5, 6) ** 2) / (2 * 1.5 ** 2)); G /= G.sum()


def filt(x):
    return ndimage.correlate1d(ndimage.correlate1d(x, G, axis=0, mode="reflect"), G, axis=1, mode="reflect")[5:-5, 5:-5]


def ssim(a, b):
    a = a.astype(float); b = b.astype(float)
    C1, C2 = (0.01 * 255) ** 2, (0.03 * 255) ** 2
    ma, mb = filt(a), filt(b)
    va, vb, cab = filt(a * a) - ma ** 2, filt(b * b) - mb ** 2, filt(a * b) - ma * mb
    return float((((2 * ma * mb + C1) * (2 * cab + C2)) / ((ma ** 2 + mb ** 2 + C1) * (va + vb + C2))).mean())


def psnr(a, b):
    mse = np.mean((a.astype(float) - b.astype(float)) ** 2)
    return None if mse == 0 else float(10 * np.log10(255 ** 2 / mse)), float(mse)


qr = cv2.QRCodeDetector()
bc = cv2.barcode.BarcodeDetector()


def decodes(img, kind):
    if kind == "qr":
        txt, pts, _ = qr.detectAndDecode(img)
        return bool(txt)
    r = bc.detectAndDecodeWithType(img)
    got = r[1] if len(r) == 4 else r[0]
    return bool(got) and any(g for g in got)


def blob_contrast(orig, dec):
    # the three most common gray levels are background, blob 1 and blob 2 (edges are anti-aliased, interiors exact)
    lv = np.argsort(np.bincount(orig.ravel(), minlength=256))[::-1][:3]
    bg, l1, l2 = lv[0], lv[1], lv[2]
    m0, m1, m2 = orig == bg, orig == l1, orig == l2
    o = [float(l1) - bg, float(l2) - bg, float(l1) - float(l2)]
    d = [dec[m1].mean() - dec[m0].mean(), dec[m2].mean() - dec[m0].mean(), dec[m1].mean() - dec[m2].mean()]
    kept = min(abs(d[i]) / abs(o[i]) for i in range(3) if abs(o[i]) > 0.5)
    edge = (ndimage.binary_dilation(m1 | m2, iterations=2) & ~ndimage.binary_erosion(m1 | m2, iterations=2))
    go = np.hypot(*np.gradient(orig.astype(float)))[edge].mean()
    gd = np.hypot(*np.gradient(dec.astype(float)))[edge].mean()
    return float(100 * kept), float(100 * gd / go), o, [float(x) for x in d]


def main(IMG, OUT):
    os.makedirs(OUT, exist_ok=True)
    results = []
    for cat, fn, kind, x, y, w, h in EXAMPLES:
        orig = np.asarray(Image.open(os.path.join(IMG, cat, fn)).convert("L"))
        H, W = orig.shape
        stem = fn[:-4]
        if x is None:                                              # whole image, shown downscaled
            crop = lambda a: np.asarray(Image.fromarray(a).resize((640, 360), Image.BILINEAR))
            cropnote = "whole image, shown at 1/3 size"
        else:
            crop = lambda a, x=x, y=y, w=w, h=h: a[y:y + h, x:x + w]
            cropnote = f"1:1 crop at ({x},{y}), {w}x{h} px"
        Image.fromarray(crop(orig)).save(os.path.join(OUT, f"{stem}__orig.png"))
        entry = {"category": cat, "image": fn, "kind": kind, "crop": cropnote, "levels": []}
        if kind in ("qr", "bar"):
            entry["decodes_original"] = decodes(orig, kind)
        for q in QUALITIES:
            buf = io.BytesIO(); Image.fromarray(orig).save(buf, "JPEG", quality=q)
            size = buf.tell()
            dec = np.asarray(Image.open(io.BytesIO(buf.getvalue())).convert("L"))
            np.save(os.path.join(OUT, f"{stem}__q{q}.npy"), dec)   # full decoded image, used by the AI step
            Image.fromarray(crop(dec)).save(os.path.join(OUT, f"{stem}__q{q}.png"))
            p, mse = psnr(orig, dec)
            lv = {"q": q, "bytes": size, "ratio": round(W * H / size, 1), "psnr": None if p is None else round(p, 2),
                  "mse": round(mse, 2), "mae": round(float(np.abs(orig.astype(float) - dec).mean()), 3), "ssim": round(ssim(orig, dec), 4)}
            if kind == "blobs":
                kept, edge, o, d = blob_contrast(orig, dec)
                lv.update(contrast_kept=round(kept, 1), edge_kept=round(edge, 1))
            elif kind == "pattern":
                lv["pattern_kept"] = round(100 * float(crop(dec).std() / crop(orig).std()), 1)
            elif kind in ("qr", "bar"):
                lv["decodes"] = decodes(dec, kind)
            entry["levels"].append(lv)
            print(fn, q, lv, flush=True)
        results.append(entry)
    json.dump(results, open(os.path.join(OUT, "heavy_results.json"), "w"), indent=1)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
