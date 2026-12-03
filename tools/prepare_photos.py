"""Turn downloaded Wikimedia Commons photos into 1920x1080 8-bit grayscale PNGs.

textured / natural : centre-crop to 16:9, resize to 1920x1080
medical            : scale to fit inside 1920x1080 (aspect kept), pad with black like a viewing station
Usage: python prepare_photos.py <download_dir with dl_list2.tsv and NNN_<cat>.img> <images_dir>
"""
import os, sys
from PIL import Image

DL, OUT = sys.argv[1], sys.argv[2]
W, H = 1920, 1080
Image.MAX_IMAGE_PIXELS = None
prefix = {"textured": ("tex", 11), "natural": ("nat", 1), "medical": ("med", 1)}
count = {k: v[1] for k, v in prefix.items()}
log = {}

rows = [l.rstrip("\n").split("\t") for l in open(os.path.join(DL, "dl_list2.tsv"), encoding="utf-8")]
for i, (cat, name, lic, url) in enumerate(rows, 1):
    src = os.path.join(DL, f"{i:03d}_{cat}.img")
    im = Image.open(src)
    im.load()
    im = im.convert("L")
    w, h = im.size
    if cat == "medical":
        s = min(W / w, H / h)
        nw, nh = round(w * s), round(h * s)
        canvas = Image.new("L", (W, H), 0)
        canvas.paste(im.resize((nw, nh), Image.LANCZOS), ((W - nw) // 2, (H - nh) // 2))
        im, note = canvas, f"scaled x{s:.2f} to fit, black padding"
    else:
        th = round(w * H / W)
        if th <= h:
            top = (h - th) // 2; im = im.crop((0, top, w, top + th))
        else:
            tw = round(h * W / H); left = (w - tw) // 2; im = im.crop((left, 0, left + tw, h))
        s = W / im.size[0]
        im, note = im.resize((W, H), Image.LANCZOS), f"centre-cropped to 16:9, scaled x{s:.2f}"
    p, _ = prefix[cat]
    fn = f"{p}_{count[cat]:02d}.png"; count[cat] += 1
    d = os.path.join(OUT, cat); os.makedirs(d, exist_ok=True)
    im.info.pop("icc_profile", None)                       # no colour-profile tag in a grayscale PNG
    im.save(os.path.join(d, fn), icc_profile=None)
    log.setdefault(cat, []).append(f"{fn}\tcommons.wikimedia.org File:{name}\t{lic}\t{note}")
    print(cat, fn, note, flush=True)

head = "Originals: Wikimedia Commons (free licenses; attribution required). Converted to 1920x1080 8-bit grayscale."
for cat, lines in log.items():
    p = os.path.join(OUT, cat, "SOURCES.txt")
    new = {l.split("\t")[0] for l in lines}
    old = open(p, encoding="utf-8").read().splitlines() if os.path.exists(p) else [head]
    keep = [l for l in old if l.split("\t")[0] not in new]
    with open(p, "w", encoding="utf-8") as f:
        f.write("\n".join(keep + lines) + "\n")
