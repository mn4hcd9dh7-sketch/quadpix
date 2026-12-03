"""AI restoration of heavily compressed JPEGs with FBCNN (Jiang et al., ICCV 2021, grayscale model).

Reads the decoded JPEGs saved by heavy_compression.py (<heavy_dir>/<stem>__q<Q>.npy), restores them with FBCNN,
and writes <stem>__q<Q>_ai.png (display crop) plus heavy_results.json with the restored metrics added.
Weights are loaded with torch.load(weights_only=True): tensors only, no code is executed from the file.
Usage: python ai_restore.py <images_dir> <heavy_dir> <fbcnn_dir with network_fbcnn.py and fbcnn_gray.pth>
"""
import json, os, sys, time
import numpy as np
import torch
from PIL import Image

IMG, HEAVY, NET = sys.argv[1], sys.argv[2], sys.argv[3]
sys.path.insert(0, NET)
from network_fbcnn import FBCNN  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import heavy_compression as hc   # noqa: E402  (re-uses its metric functions; guarded below)

AI_QUALITIES = [10, 5, 2]
TILE, PAD = 512, 32

torch.set_num_threads(os.cpu_count())
model = FBCNN(in_nc=1, out_nc=1, nc=[64, 128, 256, 512], nb=4, act_mode="R")
model.load_state_dict(torch.load(os.path.join(NET, "fbcnn_gray.pth"), map_location="cpu", weights_only=True), strict=True)
model.eval()


def restore(region):
    """Tiled inference (512 px tiles, 32 px overlap discarded) so a full HD image fits in memory."""
    h, w = region.shape
    out = np.zeros((h, w), np.float32)
    x = torch.from_numpy(region.astype(np.float32) / 255.0)[None, None]
    with torch.no_grad():
        for y0 in range(0, h, TILE):
            for x0 in range(0, w, TILE):
                ya, xa = max(0, y0 - PAD), max(0, x0 - PAD)
                yb, xb = min(h, y0 + TILE + PAD), min(w, x0 + TILE + PAD)
                y, _ = model(x[..., ya:yb, xa:xb])
                y = y[0, 0].numpy()
                out[y0:min(h, y0 + TILE), x0:min(w, x0 + TILE)] = y[y0 - ya:y0 - ya + min(TILE, h - y0), x0 - xa:x0 - xa + min(TILE, w - x0)]
    return np.clip(np.rint(out * 255), 0, 255).astype(np.uint8)


results = json.load(open(os.path.join(HEAVY, "heavy_results.json")))
for e in results:
    stem = e["image"][:-4]
    orig = np.asarray(Image.open(os.path.join(IMG, e["category"], e["image"])).convert("L"))
    ex = next(x for x in hc.EXAMPLES if x[1] == e["image"])
    _, _, kind, cx, cy, cw, ch = ex
    whole = cx is None
    for lv in e["levels"]:
        if lv["q"] not in AI_QUALITIES:
            continue
        dec = np.load(os.path.join(HEAVY, f"{stem}__q{lv['q']}.npy"))
        t0 = time.time()
        if whole:
            rest = restore(dec); o, d = orig, rest
            disp = np.asarray(Image.fromarray(rest).resize((640, 360), Image.BILINEAR))
        else:                                   # restore the crop plus a margin aligned to the 8x8 grid
            m = 32
            ya, xa = max(0, cy - m), max(0, cx - m)
            yb, xb = min(orig.shape[0], cy + ch + m), min(orig.shape[1], cx + cw + m)
            r = restore(dec[ya:yb, xa:xb])
            d = r[cy - ya:cy - ya + ch, cx - xa:cx - xa + cw]
            o = orig[cy:cy + ch, cx:cx + cw]
            disp = d
        secs = time.time() - t0
        Image.fromarray(disp).save(os.path.join(HEAVY, f"{stem}__q{lv['q']}_ai.png"))
        p, mse = hc.psnr(o, d)
        oc = o if whole else o
        dc = dec if whole else dec[cy:cy + ch, cx:cx + cw]
        p0, mse0 = hc.psnr(oc, dc)
        ai = {"psnr": None if p is None else round(p, 2), "mse": round(mse, 2), "ssim": round(hc.ssim(o, d), 4),
              "jpeg_psnr_same_region": None if p0 is None else round(p0, 2), "jpeg_ssim_same_region": round(hc.ssim(oc, dc), 4),
              "seconds": round(secs, 1), "region": "whole image" if whole else e["crop"]}
        if kind == "blobs":
            kept, edge, _, _ = hc.blob_contrast(orig, d)
            ai.update(contrast_kept=round(kept, 1), edge_kept=round(edge, 1))
        elif kind in ("qr", "bar"):
            full = dec.copy()
            full[ya:yb, xa:xb] = r
            ai["decodes"] = hc.decodes(full, kind)
        lv["ai"] = ai
        print(e["image"], lv["q"], ai, flush=True)
json.dump(results, open(os.path.join(HEAVY, "heavy_results.json"), "w"), indent=1)
