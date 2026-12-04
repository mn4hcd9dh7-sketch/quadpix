"""Build a test set the fixed Huffman tables have never seen.

images_random/real/       grayscale copies of local images (Windows wallpapers, matplotlib sample data)
images_random/synthetic/  random images generated with a fixed seed (reproducible)

Usage: python tools/make_random_tests.py [outdir]
The real images are third-party files (Microsoft wallpapers etc.), so images_random/ is git-ignored.
"""
import glob
import gzip
import os
import random
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
import matplotlib
import qrcode

OUT = sys.argv[1] if len(sys.argv) > 1 else "images_random"
W, H = 1920, 1080
rng = np.random.default_rng(11093)
random.seed(11093)


def save(img, group, name, src):
    d = os.path.join(OUT, group)
    os.makedirs(d, exist_ok=True)
    Image.fromarray(np.asarray(img, dtype=np.uint8)).save(os.path.join(d, name + ".png"))
    with open(os.path.join(d, "SOURCES.txt"), "a", encoding="utf-8") as f:
        f.write(f"{name}.png\t{src}\n")


def gray(path):
    im = Image.open(path)
    im = im.convert("L") if im.mode != "L" else im
    if max(im.size) > 3840:                      # keep it at most 4K wide
        im.thumbnail((3840, 3840))
    return np.asarray(im)


for g in ("real", "synthetic"):
    p = os.path.join(OUT, g, "SOURCES.txt")
    if os.path.exists(p):
        os.remove(p)

# ---------------- real images ----------------
walls = sorted(set(glob.glob("/mnt/c/Windows/Web/**/*.jpg", recursive=True)))
for k, p in enumerate(walls):
    save(gray(p), "real", f"wall_{k:02d}", p.replace("/mnt/c/", "C:/"))

sd = os.path.join(os.path.dirname(matplotlib.__file__), "mpl-data", "sample_data")
save(gray(os.path.join(sd, "grace_hopper.jpg")), "real", "mpl_portrait", "matplotlib sample_data/grace_hopper.jpg")
save(gray(os.path.join(sd, "Minduka_Present_Blue_Pack.png")), "real", "mpl_graphic", "matplotlib sample_data/Minduka_Present_Blue_Pack.png")
save(gray(os.path.join(sd, "logo2.png")), "real", "mpl_logo", "matplotlib sample_data/logo2.png")
with gzip.open(os.path.join(sd, "s1045.ima.gz")) as f:            # 256x256 16-bit MRI slice
    mri = np.frombuffer(f.read(), np.uint16).reshape(256, 256).astype(float)
save(np.round(255 * mri / mri.max()), "real", "mpl_mri", "matplotlib sample_data/s1045.ima.gz (16-bit MRI scaled to 8 bit)")
dem = np.load(os.path.join(sd, "jacksboro_fault_dem.npz"))["elevation"].astype(float)
save(np.round(255 * (dem - dem.min()) / np.ptp(dem)), "real", "mpl_terrain", "matplotlib sample_data/jacksboro_fault_dem.npz (elevation)")

# ---------------- random synthetic images ----------------
def smooth_field(sigma):
    im = Image.fromarray(rng.integers(0, 256, (H // 8, W // 8), dtype=np.uint8)).resize((W, H), Image.BICUBIC)
    a = np.asarray(im.filter(ImageFilter.GaussianBlur(sigma)), dtype=float)
    return np.interp(a, (a.min(), a.max()), (20, 235))

save(rng.integers(0, 256, (H, W)), "synthetic", "noise_uniform", "uniform random 0..255 (worst case)")
save(smooth_field(6), "synthetic", "smooth_field", "blurred random field")
save(np.clip(smooth_field(6) + rng.normal(0, 4, (H, W)), 0, 255).round(), "synthetic", "smooth_plus_noise4", "blurred field + Gaussian noise sigma 4 (photo-like)")
x = np.linspace(0, 255, W)[None, :] * np.ones((H, 1))
save(np.clip(x + rng.normal(0, 2, (H, W)), 0, 255).round(), "synthetic", "gradient_noise2", "horizontal gradient + noise sigma 2")

im = Image.new("L", (W, H), int(rng.integers(0, 256)))
d = ImageDraw.Draw(im)
for _ in range(60):
    x0, y0 = int(rng.integers(0, W)), int(rng.integers(0, H))
    box = [x0, y0, x0 + int(rng.integers(20, 500)), y0 + int(rng.integers(20, 400))]
    (d.rectangle if rng.random() < 0.5 else d.ellipse)(box, fill=int(rng.integers(0, 256)))
save(im, "synthetic", "random_shapes", "60 random flat rectangles/ellipses")

im = Image.new("L", (W, H), 250)
d = ImageDraw.Draw(im)
try:
    font = ImageFont.load_default(size=28)
except TypeError:
    font = ImageFont.load_default()
letters = "abcdefghijklmnopqrstuvwxyz      .,"
for row in range(30):
    line = "".join(random.choice(letters) for _ in range(110))
    d.text((40, 20 + row * 35), line, fill=20, font=font)
save(im, "synthetic", "random_text", "30 lines of random letters, black on white")

qr = qrcode.QRCode(border=4, box_size=10)
qr.add_data("".join(random.choice("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789") for _ in range(300)))
q = np.asarray(qr.make_image(fill_color="black", back_color="white").convert("L"))
canvas = np.full((H, W), 255, np.uint8)
s = min(H, q.shape[0])
canvas[(H - s) // 2:(H - s) // 2 + s, (W - s) // 2:(W - s) // 2 + s] = np.asarray(Image.fromarray(q).resize((s, s), Image.NEAREST))
save(canvas, "synthetic", "random_qr", "QR code of 300 random characters")

cb = ((np.arange(H)[:, None] // 37 + np.arange(W)[None, :] // 53) % 2) * rng.integers(60, 200)
save(cb + 30, "synthetic", "checker_odd", "checkerboard with 53x37 cells")

print("wrote", len(glob.glob(os.path.join(OUT, "*", "*.png"))), "images to", OUT)
