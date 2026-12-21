"""QuadPix mid-project presentation (PowerPoint), in the layout of the semester-6 Project 1 mid-presentation:
logo band on top, 'SECTION n · ...' kicker, title, tinted cards, outline, 'current completed state',
end-to-end workflow with 'we are here', summary, references. Speaker notes on every slide.

Run from the project root:  ~/.venvs/vlsi/bin/python tools/mid_deck.py
Output: 'docs/presentations/QuadPix Mid-Project Presentation.pptx'. Assets: docs/deck_assets/.
Every number below comes from results/*.csv, rtl/ test logs or the cycle model (sources on each slide).
"""
from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE, MSO_CONNECTOR
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.chart.data import CategoryChartData
from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION, XL_LABEL_POSITION
from pptx.oxml.ns import qn
from lxml import etree
import os

A = "docs/deck_assets"
OUT = "docs/presentations/QuadPix Mid-Project Presentation.pptx"

NAVY = RGBColor(0x14, 0x30, 0x6B)
BLUE = RGBColor(0x24, 0x56, 0xC8)
INK = RGBColor(0x22, 0x27, 0x33)
MUTED = RGBColor(0x5B, 0x64, 0x75)
CARD = RGBColor(0xE8, 0xEE, 0xFB)
CARD_LINE = RGBColor(0xC9, 0xD6, 0xF3)
GREEN = RGBColor(0x1E, 0x8A, 0x4C)
GREEN_BG = RGBColor(0xDF, 0xF3, 0xE6)
ORANGE = RGBColor(0xC2, 0x5A, 0x1C)
ORANGE_BG = RGBColor(0xFC, 0xEB, 0xDD)
GREY_BG = RGBColor(0xF1, 0xF3, 0xF6)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
FONT = "Segoe UI"

prs = Presentation()
prs.slide_width, prs.slide_height = Inches(10), Inches(5.625)
BLANK = prs.slide_layouts[6]
page = [0]


# ---------------------------------------------------------------- helpers
def text(slide, x, y, w, h, s, size=12, color=INK, bold=False, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP,
         italic=False, font=FONT):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = Inches(0.04)
    tf.margin_top = tf.margin_bottom = Inches(0.02)
    tf.vertical_anchor = anchor
    lines = s if isinstance(s, list) else [s]
    for i, ln in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        runs = ln if isinstance(ln, list) else [(ln, {})] if isinstance(ln, str) else [ln]
        for r in runs:
            if isinstance(r, str):
                r = (r, {})
            run = p.add_run()
            run.text = r[0]
            f = run.font
            f.name = font
            f.size = Pt(r[1].get("size", size))
            f.bold = r[1].get("bold", bold)
            f.italic = r[1].get("italic", italic)
            f.color.rgb = r[1].get("color", color)
    return tb


def bullets(slide, x, y, w, h, items, size=12, color=INK, gap=4):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    for i, it in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.space_after = Pt(gap)
        runs = it if isinstance(it, list) else [it]
        first = True
        for r in runs:
            if isinstance(r, str):
                r = (r, {})
            run = p.add_run()
            run.text = ("•  " if first else "") + r[0]
            first = False
            run.font.name = FONT
            run.font.size = Pt(size)
            run.font.bold = r[1].get("bold", False)
            run.font.color.rgb = r[1].get("color", color)
    return tb


def box(slide, x, y, w, h, fill=CARD, line=None, shape=MSO_SHAPE.ROUNDED_RECTANGLE, dash=False, lw=1.0, radius=0.08):
    s = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    if shape == MSO_SHAPE.ROUNDED_RECTANGLE:
        s.adjustments[0] = radius
    if fill is None:
        s.fill.background()
    else:
        s.fill.solid()
        s.fill.fore_color.rgb = fill
    if line is None:
        s.line.fill.background()
    else:
        s.line.color.rgb = line
        s.line.width = Pt(lw)
        if dash:
            s.line.dash_style = 4  # dash
    s.shadow.inherit = False
    s.text_frame.text = ""
    return s


def card(slide, x, y, w, h, head, body, fill=CARD, head_color=NAVY, size=11, head_size=13, line=None):
    box(slide, x, y, w, h, fill=fill, line=line)
    text(slide, x + 0.12, y + 0.08, w - 0.24, 0.32, head, size=head_size, color=head_color, bold=True)
    text(slide, x + 0.12, y + 0.42, w - 0.24, h - 0.5, body, size=size, color=INK)


def arrow(slide, x1, y1, x2, y2, color=INK, w=1.5, dash=False):
    c = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    c.line.color.rgb = color
    c.line.width = Pt(w)
    if dash:
        c.line.dash_style = 4
    ln = c.line._get_or_add_ln()
    tail = etree.SubElement(ln, qn("a:tailEnd"))
    tail.set("type", "triangle")
    tail.set("w", "med")
    tail.set("len", "med")
    return c


def table(slide, x, y, w, rows, col_w, size=10.5, row_h=0.3, head_fill=BLUE, bold_rows=(), zebra=True,
          highlight=None):
    nr, nc = len(rows), len(rows[0])
    gt = slide.shapes.add_table(nr, nc, Inches(x), Inches(y), Inches(w), Inches(row_h * nr))
    t = gt.table
    tblPr = t._tbl.tblPr
    style = tblPr.find(qn("a:tableStyleId"))
    if style is None:
        style = etree.SubElement(tblPr, qn("a:tableStyleId"))
    style.text = "{5940675A-B579-460E-94D1-54222C63F5DA}"  # no style, table grid
    for j, cw in enumerate(col_w):
        t.columns[j].width = Inches(cw)
    for i in range(nr):
        t.rows[i].height = Inches(row_h)
        for j in range(nc):
            c = t.cell(i, j)
            c.margin_left = c.margin_right = Inches(0.06)
            c.margin_top = c.margin_bottom = Inches(0.02)
            c.vertical_anchor = MSO_ANCHOR.MIDDLE
            v = rows[i][j]
            c.text = ""
            p = c.text_frame.paragraphs[0]
            r = p.add_run()
            r.text = str(v)
            r.font.name = FONT
            r.font.size = Pt(size)
            c.fill.solid()
            if i == 0:
                c.fill.fore_color.rgb = head_fill
                r.font.color.rgb = WHITE
                r.font.bold = True
            else:
                c.fill.fore_color.rgb = (highlight if (highlight is not None and i in bold_rows) else
                                         (GREY_BG if zebra and i % 2 == 0 else WHITE))
                r.font.color.rgb = INK
                r.font.bold = i in bold_rows
    return t


def new_slide(kicker=None, title=None, notes=""):
    s = prs.slides.add_slide(BLANK)
    page[0] += 1
    # logo band (as in the semester-6 deck): faculty left, lab centre, Technion right
    s.shapes.add_picture(f"{A}/logo_faculty.png", Inches(0.15), Inches(0.1), height=Inches(0.42))
    s.shapes.add_picture(f"{A}/logo_technion.png", Inches(8.62), Inches(0.06), height=Inches(0.5))
    text(s, 3.5, 0.1, 3.0, 0.24, "VLSI LAB", size=13, color=NAVY, bold=True, align=PP_ALIGN.CENTER)
    text(s, 3.5, 0.33, 3.0, 0.2, "Project 11093 · QuadPix", size=8.5, color=MUTED, align=PP_ALIGN.CENTER)
    if kicker:
        text(s, 1.0, 0.62, 8.0, 0.2, kicker.upper(), size=7.5, color=BLUE, bold=True, align=PP_ALIGN.CENTER)
    if title:
        text(s, 0.4, 0.78, 9.2, 0.48, title, size=24, color=NAVY, align=PP_ALIGN.CENTER)
    if page[0] > 1:
        text(s, 9.35, 5.3, 0.5, 0.22, str(page[0]), size=9, color=MUTED, align=PP_ALIGN.RIGHT)
    s.notes_slide.notes_text_frame.text = notes
    return s


def source(s, t):
    text(s, 0.4, 5.28, 8.8, 0.22, t, size=8, color=MUTED, italic=True)


# ================================================================ 1 cover
s = new_slide(notes=(
    "Good morning. We are Huseen-Mohammad Agbaria and Faleh Falah, and this is project 11093 with Mohammad Boshnak. "
    "QuadPix is a hardware accelerator that compresses and decompresses grayscale images, either losslessly or with "
    "an error that we can guarantee. In the next 15 minutes: why, what we studied, the design, and where we stand: "
    "the encoder and the decoder RTL are now complete and verified against our MATLAB model."))
text(s, 0.6, 0.95, 8.8, 0.35, "Mid-Project Presentation", size=16, color=NAVY, bold=True, align=PP_ALIGN.CENTER)
text(s, 0.6, 1.35, 8.8, 0.95, ["QuadPix: A Hardware Image", "Compression Accelerator"], size=28, color=NAVY,
     bold=True, align=PP_ALIGN.CENTER)
text(s, 0.75, 2.75, 5.6, 2.2, [
    [("Students: ", {"bold": True}), "Huseen-Mohammad Agbaria, Faleh Falah"],
    [("Supervisor: ", {"bold": True}), "Mohammad Boshnak"],
    "",
    [("Semester: ", {"bold": True}), "Winter 2026-27"],
    [("Date: ", {"bold": True}), "December 2026"],
    "",
    [("Project: ", {"bold": True}), "11093 · VLSI Lab"],
], size=14, color=NAVY)
s.shapes.add_picture(f"{A}/cover_circle.png", Inches(6.85), Inches(2.45), height=Inches(2.6))
text(s, 6.6, 5.08, 3.1, 0.25, "Encoder + decoder in SystemVerilog · APB4 · AXI4-Stream", size=8, color=MUTED,
     align=PP_ALIGN.CENTER)

# ================================================================ 2 outline
s = new_slide(title="Outline", notes="These are the eight parts of the talk, in the same order as the project.")
items = ["Background & Motivation", "Project Goal", "Algorithm Survey", "Dataset & Compression Study",
         "Chosen Solution & System Architecture", "Microarchitecture & RTL", "Verification & Intermediate Results",
         "Work So Far & Future Work"]
for i, it in enumerate(items):
    col, row = i % 2, i // 2
    x, y = 0.9 + col * 4.4, 1.5 + row * 0.9
    text(s, x, y, 4.0, 0.22, f"{i + 1:02d}", size=9, color=MUTED)
    text(s, x, y + 0.24, 4.0, 0.32, it, size=14, color=INK)
    box(s, x, y, 3.9, 0.012, fill=CARD_LINE, shape=MSO_SHAPE.RECTANGLE)

# ================================================================ 3 motivation
s = new_slide("Section 1 · Background & Motivation", "Why compress images in hardware?", notes=(
    "One grayscale full-HD frame is two megabytes. At 60 frames per second that is 124 megabytes every second, "
    "on the memory bus and in storage. Software compression on a CPU is far too slow for that: our MATLAB encoder "
    "needs about 0.6 seconds per frame, the hardware 10.4 milliseconds. JPEG compresses well, but it decides by itself which detail to drop: in "
    "our test set one pixel came back 62 gray levels wrong. For medical images, text and measurements that is not "
    "acceptable. So we want a small block that compresses at the speed of the pixels, with an error limit we choose."))
for i, (big, head, body) in enumerate([
    ("2 MB", "per 1920 × 1080 frame", "8-bit grayscale; 124 MB/s at 60 frames per second, on the bus and in memory"),
    ("0.6 s", "per frame in software", "median of our MATLAB encoder on a PC; QuadPix needs 10.4 ms"),
    ("62", "gray levels: JPEG's worst pixel", "JPEG Q75 gives ×7.2, but cannot promise how wrong one pixel may be"),
]):
    x = 0.55 + i * 3.05
    text(s, x, 1.45, 2.8, 0.6, big, size=32, color=NAVY, align=PP_ALIGN.CENTER)
    text(s, x, 2.08, 2.8, 0.3, head, size=12, color=INK, bold=True, align=PP_ALIGN.CENTER)
    text(s, x, 2.4, 2.8, 0.7, body, size=10, color=MUTED, align=PP_ALIGN.CENTER)
text(s, 0.6, 3.3, 8.0, 0.3, "The core problem", size=14, color=BLUE)
bullets(s, 0.7, 3.65, 8.7, 1.5, [
    "Memory and bandwidth grow with resolution and frame rate; compression in software costs CPU time and power",
    "Lossy codecs (JPEG) have no per-pixel guarantee: bad for medical images, documents and machine vision",
    "Lossless codecs are exact but give less; we want both, chosen per image, at one pixel per clock",
], size=12)
source(s, "MATLAB study, 210 images 1920 × 1080; JPEG quality 75 (results/results_per_image.csv)")

# ================================================================ 4 goal
s = new_slide("Section 2 · Project Goal", "Project Goal", notes=(
    "Our goal in one sentence: a hardware encoder and decoder, lossless or with a guaranteed small error, fast "
    "enough for a full-HD stream. Input is 8-bit grayscale pixels over AXI4-Stream, output a compressed byte stream, "
    "and back. The hard parts: one pixel every clock at 200 MHz, codes of variable length, and an error limit that "
    "must hold on every single pixel. We judge it by being bit-exact with MATLAB, the compression ratio, and speed."))
box(s, 0.6, 1.4, 8.8, 0.62, fill=GREY_BG, line=CARD_LINE)
text(s, 0.75, 1.43, 8.5, 0.56, "Design a hardware encoder and decoder for 8-bit grayscale images, lossless or with "
     "a guaranteed maximum error of 1 or 2 gray levels, at one pixel per clock", size=13, color=INK, bold=True,
     align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
cards = [
    ("Input → Output", "Pixels over AXI4-Stream (4 per beat) → compressed byte stream, and back. Control over APB4"),
    ("Main Challenge", "1 pixel per clock at 200 MHz; variable-length codes; the error limit must hold on every pixel"),
    ("Our Focus", "Prediction + quantization + run length + fixed Huffman ROM; both engines run at the same time"),
    ("Evaluation Goal", "Bit-exact with the MATLAB model; compression ratio; ≥ 96 full-HD frames per second"),
]
cols = [BLUE, RGBColor(0x7A, 0x3F, 0xC8), GREEN, ORANGE]
for i, (h, b) in enumerate(cards):
    x = 0.45 + i * 2.32
    box(s, x, 2.35, 2.17, 2.15, fill=WHITE, line=CARD_LINE, lw=1.2, radius=0.1)
    c = s.shapes.add_shape(MSO_SHAPE.OVAL, Inches(x + 0.12), Inches(2.5), Inches(0.36), Inches(0.36))
    c.fill.solid(); c.fill.fore_color.rgb = cols[i]; c.line.fill.background()
    c.text_frame.text = str(i + 1)
    r = c.text_frame.paragraphs[0].runs[0]; r.font.size = Pt(12); r.font.bold = True; r.font.color.rgb = WHITE
    c.text_frame.paragraphs[0].alignment = PP_ALIGN.CENTER
    text(s, x + 0.55, 2.52, 1.6, 0.34, h, size=12, color=INK, bold=True)
    text(s, x + 0.12, 3.0, 1.95, 1.45, b, size=10.5, color=INK)

# ================================================================ 5 survey
s = new_slide("Section 3 · Algorithm Survey", "Which algorithms did we compare?", notes=(
    "We started from the project description, which named run-length coding, and measured the usual building blocks "
    "on our 210 images. Run length alone gives only 1.2, and it makes photos bigger. Huffman alone gives 1.9. The "
    "big step is prediction: subtract the neighbour first, then the values are small and repeat. The MED predictor "
    "from JPEG-LS is only slightly better than the left neighbour but needs a whole line buffer, so we kept the left "
    "neighbour. Allowing an error of 2 takes us to about 4. JPEG gives more, but with errors up to 62."))
rows = [["Method", "Ratio (210 images)", "Largest error", "Hardware cost"],
        ["Run length (RLE) only", "×1.22", "0", "tiny; photos grow (×0.55 on textures)"],
        ["Huffman only", "×1.89", "0", "code tables"],
        ["RLE + Huffman", "×2.40", "0", "code tables"],
        ["Left prediction (DPCM) + RLE + Huffman", "×2.78", "0", "one adder, one pixel of memory"],
        ["MED prediction (JPEG-LS) + Huffman", "×2.79", "0", "needs a full line buffer"],
        ["Quantize (step 4) + DPCM + RLE + Huffman", "×3.99", "2", "adds multiply-by-constant"],
        ["JPEG, quality 75", "×7.20", "62", "DCT, 8-line buffer, no error limit"]]
table(s, 0.5, 1.45, 9.0, rows, [3.35, 1.55, 1.1, 3.0], size=10.5, row_h=0.36, bold_rows=(4, 6),
      highlight=GREEN_BG)
text(s, 0.5, 4.48, 9.0, 0.6, [[("Chosen: ", {"bold": True, "color": GREEN}),
     "left prediction + optional quantization + run length + Huffman. Almost the best lossless ratio for the least "
     "hardware; no line or frame buffer."]], size=12)
source(s, "MATLAB study, totals over 210 images 1920 × 1080; Huffman tables made per image here (results/combos_per_image.csv)")

# ================================================================ 6 dataset
s = new_slide("Section 4 · Dataset & Compression Study", "Our test images", notes=(
    "We built a set of 210 grayscale images, 30 in each of seven types, all 1920 by 1080, from Wikimedia and from "
    "our own generators. The types span the whole range: photos and textures are hard, medical images are in the "
    "middle, and text, QR codes and simple shapes compress extremely well. To check that fixed tables also work on "
    "images we never saw, we added 10,000 photos from Unsplash. For the RTL we exported 56 small test cases with "
    "the exact expected byte stream."))
names = [("textured", "Textured"), ("natural", "Natural"), ("medical", "Medical"), ("gradients_noise", "Gradients, noise"),
         ("high_frequency", "Text, patterns"), ("qr_barcodes", "QR, barcodes"), ("blobs", "Simple shapes")]
for i, (k, n) in enumerate(names):
    x = 0.42 + (i % 4) * 2.32
    y = 1.4 + (i // 4) * 1.6
    s.shapes.add_picture(f"{A}/thumb_{k}.jpg", Inches(x), Inches(y), width=Inches(2.15))
    text(s, x, y + 1.22, 2.15, 0.25, n, size=10.5, color=INK, bold=True, align=PP_ALIGN.CENTER)
x = 0.42 + 3 * 2.32
box(s, x, 3.0, 2.15, 2.15, fill=CARD)
text(s, x + 0.1, 3.06, 1.95, 2.05, [
    [("210", {"bold": True, "size": 16, "color": NAVY})], "images, 7 types × 30, 1920 × 1080, 8-bit",
    [("10,000", {"bold": True, "size": 16, "color": NAVY})], "unseen Unsplash photos",
    [("56", {"bold": True, "size": 16, "color": NAVY})], "golden RTL test cases, 1×1 to 600×2",
], size=9.5)
source(s, "images/ (sources and licenses in SOURCES.txt per folder); Unsplash Lite; rtl/tb/vectors/")

# ================================================================ 7 codec chain
s = new_slide("Section 5 · Chosen Solution", "Four simple steps, one pass over the image", notes=(
    "This is the codec. Predict: subtract the pixel on the left. Quantize: in the near-lossless modes divide that "
    "difference by 3 or 4. Run length: equal values in a row become one pair, value and count. Huffman: frequent "
    "values get short codes from a fixed table in ROM. The orange loop is the key idea: the encoder predicts from "
    "the rebuilt pixel, exactly as the decoder will see it, so errors never add up along a row. The example is a "
    "real test vector: 12 pixels become 7 bytes lossless, or 5 bytes with an error of at most 1."))
steps = [("Predict", "x − left pixel"), ("Quantize", "÷ 1, 3 or 4"), ("Run length", "value × count"),
         ("Huffman", "short codes, ROM")]
for i, (h, b) in enumerate(steps):
    x = 0.55 + i * 2.3
    box(s, x, 1.45, 1.85, 0.8, fill=CARD, line=BLUE, lw=1.2)
    text(s, x, 1.5, 1.85, 0.32, h, size=14, color=NAVY, bold=True, align=PP_ALIGN.CENTER)
    text(s, x, 1.84, 1.85, 0.3, b, size=10.5, color=INK, align=PP_ALIGN.CENTER)
    if i < 3:
        arrow(s, x + 1.88, 1.85, x + 2.27, 1.85, color=NAVY)
# closed loop
lp = box(s, 0.95, 2.4, 3.5, 0.34, fill=ORANGE_BG, line=ORANGE)
text(s, 0.95, 2.42, 3.5, 0.3, "↺ predict from the rebuilt pixel (closed loop)", size=10, color=ORANGE, bold=True,
     align=PP_ALIGN.CENTER)
text(s, 4.9, 2.4, 4.6, 0.4, "Neighbours are alike → differences are small → runs of zeros → few bits",
     size=10.5, color=MUTED)
rows = [["Example (test ex6x2)", "Row 1", "Row 2"],
        ["Pixels", "100 100 100 102 102 102", "50 50 50 50 51 51"],
        ["After prediction", "100 0 0 2 0 0", "50 0 0 0 1 0"],
        ["After run length", "100×1  0×2  2×1  0×2", "50×1  0×3  1×1  0×1"]]
table(s, 0.55, 3.05, 6.0, rows, [1.7, 2.2, 2.1], size=10.5, row_h=0.32)
card(s, 6.85, 3.05, 2.6, 0.62, "12 → 7 bytes", "lossless", fill=GREEN_BG, head_color=GREEN, size=10)
card(s, 6.85, 3.75, 2.6, 0.62, "12 → 5 bytes", "error ≤ 1 (step 3)", fill=GREEN_BG, head_color=GREEN, size=10)
text(s, 0.55, 4.45, 9.0, 0.7, "Each row starts from 0, so rows are independent. No line buffer and no frame buffer: "
     "the whole state is one pixel and one run counter.", size=11, color=INK)
source(s, "rtl/tb/vectors ex6x2_s1_p1 and ex6x2_s3_p1; 8-byte stream header not counted")

# ================================================================ 8 ratio chart
s = new_slide("Section 4 · Dataset & Compression Study", "Compression: ×2.56 lossless, ×3.31 with error ≤ 1", notes=(
    "These are totals per type with the fixed tables that will be in the ROM, and with the rule that an image that "
    "would grow is stored raw. Over all 210 images: 2.56 lossless, 3.31 with an error of 1, 3.71 with an error of 2. "
    "Photos are hard for every lossless method. Medical images gain the most from a small error: 3.1 becomes 4.6. "
    "QR codes and simple shapes reach 84 to 123 and do not fit on this chart."))
cd = CategoryChartData()
cd.categories = ["Textured", "Natural", "Gradients, noise", "Medical", "Text, patterns"]
cd.add_series("Lossless", (1.14, 1.25, 2.11, 3.11, 4.29))
cd.add_series("Error ≤ 1", (1.47, 1.73, 2.61, 4.56, 4.31))
cd.add_series("Error ≤ 2", (1.65, 2.00, 2.87, 5.51, 4.36))
gf = s.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(0.4), Inches(1.35), Inches(6.1), Inches(3.85), cd)
ch = gf.chart
ch.has_legend = True
ch.legend.position = XL_LEGEND_POSITION.TOP
ch.legend.include_in_layout = False
ch.legend.font.size = Pt(10)
ch.legend.font.name = FONT
for ser, col in zip(ch.series, [NAVY, BLUE, ORANGE]):
    ser.format.fill.solid()
    ser.format.fill.fore_color.rgb = col
pl = ch.plots[0]
pl.gap_width = 60
pl.has_data_labels = True
pl.data_labels.font.size = Pt(8)
pl.data_labels.number_format = '"×"0.0'
pl.data_labels.number_format_is_linked = False
pl.data_labels.position = XL_LABEL_POSITION.OUTSIDE_END
ch.category_axis.tick_labels.font.size = Pt(9.5)
ch.value_axis.tick_labels.font.size = Pt(9)
ch.value_axis.has_major_gridlines = True
ch.value_axis.major_gridlines.format.line.color.rgb = RGBColor(0xE3, 0xE6, 0xEC)
ch.value_axis.maximum_scale = 6
rows = [["All 210 images", "Ratio"], ["Lossless", "×2.56"], ["Error ≤ 1 (step 3)", "×3.31"],
        ["Error ≤ 2 (step 4)", "×3.71"]]
table(s, 6.75, 1.5, 2.8, rows, [1.85, 0.95], size=11, row_h=0.36)
text(s, 6.75, 3.05, 2.85, 2.0, [
    "QR codes ×84 to ×87 and simple shapes ×108 to ×123: off the chart.",
    "",
    "An image that would grow is stored raw, so the ratio never falls below 1.",
], size=10, color=MUTED)
source(s, "Bit-exact MATLAB model, fixed ROM tables, predictor on/off chosen per image, raw fallback (results/accel_per_image.csv)")

# ================================================================ 9 quality + unseen
s = new_slide("Section 4 · Dataset & Compression Study", "The error limit holds, and fixed tables generalize", notes=(
    "Left: the quality. The limit holds on every pixel because it is built into the arithmetic; we checked every "
    "combination of pixel and prediction, 12,288 cases. Right: the Huffman tables are fixed in ROM and were trained on "
    "105 of our images. On 10,000 photos we never saw, fixed tables cost only 7 percent against a table made for "
    "each photo. Prediction helps on 99.7 percent of photos, and 1.5 percent would grow: the encoder flags these and "
    "software stores them raw."))
rows = [["Mode", "Largest error", "Mean sq. error", "PSNR", "Ratio"],
        ["Lossless", "0", "0", "identical", "×2.56"],
        ["Step 3", "1", "0.44", "51.7 dB", "×3.31"],
        ["Step 4", "2", "1.00", "48.1 dB", "×3.71"]]
text(s, 0.45, 1.4, 4.6, 0.3, "Quality on 210 images", size=13, color=BLUE)
table(s, 0.45, 1.75, 4.6, rows, [1.0, 1.0, 1.05, 0.85, 0.7], size=10.5, row_h=0.36)
text(s, 0.45, 3.35, 4.6, 1.8, [
    "Checked for all 12,288 (pixel, prediction) pairs in the RTL arithmetic: never above the limit.",
    "",
    "Faint detail of 1–2 levels (e.g. MRI shadows) is the weak spot: software should send such images lossless.",
], size=10.5)
text(s, 5.35, 1.4, 4.2, 0.3, "Fixed ROM tables on 10,000 unseen photos", size=13, color=BLUE)
for i, (big, b) in enumerate([("7%", "cost of fixed tables: ×1.79 vs ×1.91 with a table per photo"),
                              ("99.7%", "of photos where prediction helps: on by default"),
                              ("1.5%", "of photos would grow: flagged (EXPANDED), stored raw")]):
    y = 1.8 + i * 1.08
    box(s, 5.35, y, 4.2, 0.95, fill=CARD)
    text(s, 5.45, y + 0.12, 1.25, 0.7, big, size=24, color=NAVY, bold=True, anchor=MSO_ANCHOR.MIDDLE)
    text(s, 6.7, y + 0.1, 2.75, 0.8, b, size=10.5, anchor=MSO_ANCHOR.MIDDLE)
source(s, "results/accel_per_image.csv; tb_pkg_arith (12,288 cases); results/table_unsplash.csv (Unsplash Lite, lossless)")

# ================================================================ 10 system
s = new_slide("Section 5 · Chosen Solution and System Architecture", "QuadPix top level", notes=(
    "The top level, drawn from our RTL. The CPU configures it over APB: 13 registers, start, status and an "
    "interrupt. Data moves over four AXI4-Stream ports, four pixels per transfer, each with a 64-word FIFO. The "
    "encoder and decoder are separate and can run at the same time. There are two clocks today, APB and the stream "
    "clock; all crossings use synchronizers. Because every stream port has a FIFO, we can give the core its own "
    "third clock later by switching the FIFOs to asynchronous mode, which is a parameter."))
s.shapes.add_picture(f"{A}/schem_top.png", Inches(0.35), Inches(1.35), width=Inches(6.2))
bullets(s, 6.75, 1.4, 2.95, 3.9, [
    [("APB4 slave: ", {"bold": True}), "13 registers, START rules, interrupt"],
    [("4 × AXI4-Stream, ", {"bold": True}), "32-bit, 4 pixels per beat, TUSER/TLAST/TKEEP"],
    [("FIFO 64 × 32 ", {"bold": True}), "on every port; sync or async (parameter)"],
    [("Clock control: ", {"bold": True}), "on/off, speed throttle, clock gating, soft reset per engine"],
    [("CDC: ", {"bold": True}), "2-FF and toggle synchronizers"],
    [("Storage: ", {"bold": True}), "~39 kbit ROM, ~10 kbit FIFO; no line or frame buffer"],
], size=10.5, gap=6)
source(s, "docs/figs/schem_top.svg (tools/schematic_top.py), names as in rtl/quadpix_top.sv; storage = estimate before synthesis")


# ================================================================ 11/12 pipelines
def pipeline(s, y, stages, ctrl, ctrl_x):
    x = 0.35
    n = len(stages)
    w = (9.3 - 0.18 * (n - 1)) / n
    for i, (h, b, kind) in enumerate(stages):
        fill = {"fifo": GREEN_BG, "crit": ORANGE_BG}.get(kind, CARD)
        line = {"fifo": GREEN, "crit": ORANGE}.get(kind, BLUE)
        box(s, x, y, w, 0.78, fill=fill, line=line, lw=1.3)
        text(s, x, y + 0.06, w, 0.3, h, size=11.5, color=NAVY, bold=True, align=PP_ALIGN.CENTER)
        text(s, x, y + 0.36, w, 0.4, b, size=9, color=INK, align=PP_ALIGN.CENTER)
        if i < n - 1:
            arrow(s, x + w + 0.01, y + 0.39, x + w + 0.17, y + 0.39, color=NAVY, w=1.25)
        x += w + 0.18
    box(s, ctrl_x, y + 1.05, 3.1, 0.5, fill=GREY_BG, line=MUTED, dash=True)
    text(s, ctrl_x, y + 1.08, 3.1, 0.45, ctrl, size=9.5, color=INK, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)


s = new_slide("Section 6 · Microarchitecture & RTL", "Encoder: one pixel every clock", notes=(
    "Seven stages with valid and ready between them, so when memory is slow the whole pipeline waits and nothing "
    "is lost. E1 is the hard spot: the next pixel needs this pixel's rebuilt value, so it cannot be split. It "
    "subtracts, divides by 3, multiplies back and limits, all in 5 nanoseconds. We replaced the division by 3 with "
    "a multiply by 171 and a shift, exact for every input. In simulation the encoder takes 1,545 clocks for 1,536 "
    "pixels; for a full-HD frame that is 10.4 milliseconds at 200 MHz, independent of the image."))
pipeline(s, 1.45, [("FIFO", "64 × 38", "fifo"), ("E0 Unpack", "32 → 8 bit", ""), ("E1 Predict", "+ quantize", "crit"),
                   ("E2 Runs", "1 to 256", ""), ("E3 Huffman", "4 ROM tables", ""), ("E4 Join", "≤ 30 bits", ""),
                   ("E5 Pack", "64-bit, header", ""), ("FIFO", "64 × 37", "fifo")],
         "enc_ctrl: IDLE · SETUP · RUN · DONE · ERROR", 3.4)
for i, (big, h, b) in enumerate([
    ("10.4 ms", "per 1920 × 1080 frame", "96 frames/s at 200 MHz; the same for every image"),
    ("1,545", "clocks for 1,536 pixels", "measured in RTL simulation, with no stalls"),
    ("×171 ≫ 9", "instead of ÷ 3", "E1 is the critical path; exact for all inputs"),
]):
    x = 0.45 + i * 3.08
    box(s, x, 3.3, 2.9, 1.75, fill=CARD)
    text(s, x, 3.4, 2.9, 0.5, big, size=22, color=NAVY, bold=True, align=PP_ALIGN.CENTER)
    text(s, x + 0.1, 3.95, 2.7, 0.3, h, size=11, bold=True, align=PP_ALIGN.CENTER)
    text(s, x + 0.1, 4.3, 2.7, 0.7, b, size=10, color=MUTED, align=PP_ALIGN.CENTER)
source(s, "Orange = critical path. Frame time from the cycle model (pixels + 6 to 8 clocks); clocks from tb_quadpix_enc")

s = new_slide("Section 6 · Microarchitecture & RTL", "Decoder: reading codes of unknown length", notes=(
    "The decoder reads size and mode from the 8-byte stream header, so software only has to start it. Huffman "
    "codes have no separators: you must know the length of one code before you can find the next. So D1 compares "
    "all 15 possible lengths at once and shifts the window in the same clock: the second critical path. Each run "
    "needs two codes, value and count, so images with many short runs are slower: from about 1 pixel per clock on "
    "smooth images to 2 clocks per pixel on noise. The decoder must also stop exactly at the last pixel, otherwise "
    "the zero padding at the end of the stream looks like more data."))
pipeline(s, 1.45, [("FIFO", "64 × 37", "fifo"), ("D0 Window", "header, 64 bits", ""), ("D1 Huffman", "15 compares", "crit"),
                   ("D2 Runs", "repeat value", ""), ("D3 Rebuild", "add, limit", ""), ("D4 Pack", "8 → 32 bit", ""),
                   ("FIFO", "64 × 38", "fifo")],
         "dec_ctrl: IDLE · HEADER · DECODE · DONE · ERROR", 3.4)
for i, (big, h, b) in enumerate([
    ("12–14 ms", "per full-HD frame, average", "lossless 13.5 ms, step 4 12.4 ms at 200 MHz (model)"),
    ("2 clocks", "per run", "value + count; 1,536 pixels in 1,551 clocks on a smooth image"),
    ("6 codes", "decoder error codes (8–13)", "bad header, bad code, run overflow, stream cut short"),
]):
    x = 0.45 + i * 3.08
    box(s, x, 3.3, 2.9, 1.75, fill=CARD)
    text(s, x, 3.4, 2.9, 0.5, big, size=22, color=NAVY, bold=True, align=PP_ALIGN.CENTER)
    text(s, x + 0.1, 3.95, 2.7, 0.3, h, size=11, bold=True, align=PP_ALIGN.CENTER)
    text(s, x + 0.1, 4.3, 2.7, 0.7, b, size=10, color=MUTED, align=PP_ALIGN.CENTER)
source(s, "Frame time: cycle model over 210 images (results/accel_per_image.csv); clocks from tb_quadpix_dec")

# ================================================================ 13 spec vs RTL
s = new_slide("Section 6 · Microarchitecture & RTL", "Spec against RTL: problems found early, all fixed", notes=(
    "Before writing the remaining blocks we wrote a microarchitecture document and compared the spec, the RTL and "
    "a cycle-accurate model section by section. We found nine problems in the RTL, R1 to R9. Here are the most "
    "important. Each now has a test that fails on the old code and passes on the new one: 14 failing checks on the "
    "old commit, zero now."))
rows = [["Problem found", "How we found it", "Fix", "State"],
        ["At reduced speed, output words written several times", "simulation: 20 words in, 60 out",
         "write only on enabled clocks", "fixed"],
        ["Soft reset left old pixels in the input FIFO", "simulation: 5 words before, 5 after",
         "reset the FIFOs with the engine", "fixed"],
        ["START while the engine is off blocked later settings", "simulation: mode writes ignored",
         "reject START, report it", "fixed"],
        ["Decoder read the end padding as data", "model: 48 of 56 good streams failed",
         "stop after the last pixel", "fixed"],
        ["Tiny frames could finish before BUSY was seen", "simulation, 1 × 1 image",
         "BUSY at once; done/error as events", "fixed"]]
t = table(s, 0.4, 1.45, 9.2, rows, [3.0, 2.45, 2.85, 0.9], size=10, row_h=0.46)
for i in range(1, 6):
    r = t.cell(i, 3).text_frame.paragraphs[0].runs[0]
    r.font.color.rgb = GREEN
    r.font.bold = True
text(s, 0.4, 4.4, 9.2, 0.7, [[("9 of 9 RTL problems fixed ", {"bold": True, "color": GREEN}),
     "(tb_ctrl in 3 builds: fails 14 checks on the old code, 0 now). 15 text updates to the architecture spec "
     "are still open."]], size=11.5)
source(s, "Microarchitecture Specification QuadPix-UARCH-001 v0.3, §6; rtl/tb/tb_ctrl.sv")

# ================================================================ 14 verification
s = new_slide("Section 7 · Verification & Intermediate Results", "Verification: every block against the same golden model", notes=(
    "MATLAB is our reference. Every test compares the RTL with it byte by byte. The table shows all thirteen "
    "automatic checks; all pass. The strongest ones are the last two: complete images go through the whole chip, as "
    "a driver and a DMA would do it, and in the loopback test the encoder output goes straight into the decoder "
    "while both run at the same time. We also break the design on purpose to prove the tests notice: for example "
    "without the stop at the last pixel the decoder test reports 217 errors."))
rows = [["Test (make target)", "What it checks", "Result"],
        ["FIFO, sync + async", "4 × 4,000 words, 3 clock ratios", "pass"],
        ["Encoder stages E1–E5", "every stream byte, 56 cases, random stalls", "pass"],
        ["Encoder engine", "56 cases back to back; error codes 1–4; recovery", "pass"],
        ["Decoder stages D2–D3", "pixels and frame flags, 56 cases", "pass"],
        ["Decoder engine", "56 streams; 7 damaged streams → right error code", "pass"],
        ["Control path, 3 builds", "START/reset rules, interrupts, throttle, on/off", "pass"],
        ["Top level, encoder", "56 images via APB + DMA + interrupt, byte-exact", "pass"],
        ["Top level, decoder + loopback", "56 decodes; 56 encode → decode with both engines", "pass"]]
t = table(s, 0.4, 1.4, 6.4, rows, [2.1, 3.65, 0.65], size=9.5, row_h=0.37)
for i in range(1, len(rows)):
    r = t.cell(i, 2).text_frame.paragraphs[0].runs[0]
    r.font.color.rgb = GREEN
    r.font.bold = True
for i, (big, b) in enumerate([("13 / 13", "automatic checks pass (make)"),
                              ("56", "golden cases, every byte equal to MATLAB"),
                              ("3,000", "damaged streams in the model: none hangs")]):
    y = 1.4 + i * 1.03
    box(s, 7.0, y, 2.6, 0.9, fill=GREEN_BG if i == 0 else CARD)
    text(s, 7.05, y + 0.04, 2.5, 0.45, big, size=20, color=GREEN if i == 0 else NAVY, bold=True, align=PP_ALIGN.CENTER)
    text(s, 7.05, y + 0.5, 2.5, 0.38, b, size=9.5, align=PP_ALIGN.CENTER)
text(s, 7.0, 4.55, 2.6, 0.6, "Mutation checks: each test fails when we break the block on purpose",
     size=9, color=MUTED, align=PP_ALIGN.CENTER)
source(s, "Icarus Verilog (iverilog -g2012); rtl/Makefile; vectors from matlab/tests/export_test_vectors.m")

# ================================================================ 15 completed state
s = new_slide("Section 8 · Work So Far", "Current Completed State", notes=(
    "To sum up what is done. The study and the golden model are finished. The architecture and microarchitecture "
    "documents are written. Every RTL block of the encoder, the decoder and the control path is written and tested. "
    "And the main result of this stage: all 56 test images go through the complete chip exactly as MATLAB predicts, "
    "also with both engines running together. We also generate schematics of every module from the RTL."))
done = [("✓ Study & golden model", "7 algorithms, 210 images, 10,000 photos; bit-exact MATLAB codec, fixed ROM tables"),
        ("✓ Specifications", "architecture spec (34 pages), microarchitecture spec v0.3, integration guide"),
        ("✓ Encoder RTL", "E0–E5 + control: 1 pixel per clock, error codes, EXPANDED flag"),
        ("✓ Decoder RTL", "D0–D4 + control: header check, canonical Huffman, 6 error codes"),
        ("✓ Control path", "APB registers, interrupts, CDC, clock gating, throttle, soft resets: R1–R9 fixed"),
        ("✓ Verification", "13 automatic checks; schematics of all 25 modules from the RTL (Yosys)")]
for i, (h, b) in enumerate(done):
    x = 0.45 + (i % 2) * 4.6
    y = 1.4 + (i // 2) * 1.0
    card(s, x, y, 4.45, 0.9, h, b, size=10, head_size=12)
box(s, 0.45, 4.45, 9.05, 0.5, fill=GREEN_BG, line=GREEN)
text(s, 0.55, 4.47, 8.85, 0.46, [[("Milestones M1–M3 reached: ", {"bold": True, "color": GREEN}),
     "56 images encoded and decoded through quadpix_top, byte-exact, also with both engines at once"]],
     size=11.5, anchor=MSO_ANCHOR.MIDDLE)
source(s, "Git branch rtl-skeleton; docs/arch_spec.pdf, docs/uarch_spec.pdf, docs/schematics.pdf")

# ================================================================ 16 workflow
s = new_slide("Section 8 · Future Work", "End-to-End Workflow", notes=(
    "Our plan in five milestones. M1, the golden model and tables, M2 the encoder and M3 the decoder are done. We "
    "are now entering M4: system-level tests through the top level with damaged streams, soft resets and protocol "
    "assertions on all four ports, plus the full 210-image regression. M5 is synthesis: area, timing at 200 MHz "
    "and power. For that we need the decision between ASIC and FPGA."))
ms = [("M1", "Golden model", "MATLAB codec, tables, 56 vectors", "done"),
      ("M2", "Encoder RTL", "E0–E5, through the chip", "done"),
      ("M3", "Decoder RTL", "D0–D4, loopback", "done"),
      ("M4", "System tests", "damaged streams, assertions, 210 images", "next"),
      ("M5", "Synthesis", "area, 200 MHz timing, power", "")]
for i, (m, h, b, st) in enumerate(ms):
    x = 0.4 + i * 1.88
    fill, line = {"done": (GREEN_BG, GREEN), "next": (ORANGE_BG, ORANGE)}.get(st, (GREY_BG, MUTED))
    box(s, x, 1.7, 1.62, 1.35, fill=fill, line=line, lw=1.3, dash=(st == "next"))
    c = s.shapes.add_shape(MSO_SHAPE.OVAL, Inches(x + 0.56), Inches(1.8), Inches(0.5), Inches(0.38))
    c.fill.solid(); c.fill.fore_color.rgb = line; c.line.fill.background()
    c.text_frame.text = m
    c.text_frame.word_wrap = False
    c.text_frame.margin_left = c.text_frame.margin_right = 0
    r = c.text_frame.paragraphs[0].runs[0]; r.font.size = Pt(9); r.font.bold = True; r.font.color.rgb = WHITE
    c.text_frame.paragraphs[0].alignment = PP_ALIGN.CENTER
    text(s, x, 2.22, 1.62, 0.3, h, size=11, bold=True, align=PP_ALIGN.CENTER)
    text(s, x + 0.05, 2.52, 1.52, 0.5, b, size=8.5, color=MUTED, align=PP_ALIGN.CENTER)
    if st:
        tag = box(s, x + 0.95, 1.6, 0.62, 0.22, fill=line, radius=0.5)
        text(s, x + 0.95, 1.6, 0.62, 0.22, "✓ DONE" if st == "done" else "→ NEXT", size=7, color=WHITE, bold=True,
             align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    if i < 4:
        arrow(s, x + 1.64, 2.37, x + 1.86, 2.37, color=MUTED)
box(s, 5.95, 3.2, 1.9, 0.3, fill=RGBColor(0xFF, 0xF4, 0xC7), line=RGBColor(0xE0, 0xB0, 0x30))
text(s, 5.95, 3.2, 1.9, 0.3, "📍 We are here: entering M4", size=9, bold=True, align=PP_ALIGN.CENTER,
     anchor=MSO_ANCHOR.MIDDLE)
box(s, 0.4, 3.8, 9.2, 0.5, fill=CARD, line=CARD_LINE)
text(s, 0.5, 3.82, 9.0, 0.46, [[("Final: ", {"bold": True}), "report, presentation and demonstration "
     "(images in → compressed → images out, compared with MATLAB)"]], size=11, anchor=MSO_ANCHOR.MIDDLE)
text(s, 0.4, 4.5, 9.2, 0.6, [[("Key flow: ", {"bold": True}), "study algorithms → golden model → spec → RTL per block "
     "→ whole chip → system tests → synthesis → final deliverables."]], size=10.5, color=INK)

# ================================================================ 17 decisions / next
s = new_slide("Section 8 · Future Work", "Next steps and open decisions", notes=(
    "Next for us: the system-level tests of M4, the 210-image regression, and the 15 text updates to the "
    "architecture spec. Then synthesis. We need a few decisions from you; the first one blocks synthesis, the "
    "others have a proposal and need only a yes or no."))
text(s, 0.45, 1.4, 4.2, 0.3, "Next steps (M4–M5)", size=13, color=BLUE)
bullets(s, 0.5, 1.75, 4.3, 3.4, [
    "System tests through quadpix_top: damaged streams, soft reset mid-frame, throttle",
    "Protocol assertions on all ports: AXI data stable while waiting, APB phase order",
    "Regression on all 210 full-size images (exported vectors)",
    "Apply the 15 text updates to the architecture spec",
    "Synthesis: area, timing at 200 MHz, power; then the final report",
], size=11, gap=6)
rows = [["Decision", "Our proposal"],
        ["ASIC or FPGA?", "your guidance: blocks synthesis"],
        ["Add a CRC-32 to the stream?", "yes, optional (mode bit 3)"],
        ["After an error, drain the input to TLAST?", "yes, so the DMA finishes"],
        ["Step-4 rounding: ties toward zero?", "yes (keeps runs in flat areas)"],
        ["Register map final?", "yes, as in the spec"]]
text(s, 5.0, 1.4, 4.6, 0.3, "Decisions we need", size=13, color=BLUE)
table(s, 5.0, 1.75, 4.6, rows, [2.45, 2.15], size=9.5, row_h=0.42)
source(s, "Open issues: docs/arch_spec.pdf; CRC proposal: docs/integration_guide.pdf")

# ================================================================ 18 summary
s = new_slide(title="Summary", notes=(
    "In summary: we compress grayscale images in hardware with an error limit that we choose: 2.56 lossless, 3.31 "
    "with an error of at most one. The complete encoder and decoder are written and agree with MATLAB on every "
    "byte, through the whole chip. Next are system tests and synthesis. Thank you, we are happy to take questions."))
for i, (h, b) in enumerate([
    ("Problem", "Images use much memory and bandwidth; JPEG has no per-pixel error limit; software is too slow"),
    ("Approach", "Closed-loop prediction + quantization + run length + fixed Huffman ROM; APB4 + AXI4-Stream; 1 pixel/clock"),
    ("Current State", "Encoder and decoder RTL complete; 13/13 checks pass; 56 images exact through the chip, also in loopback"),
    ("Next", "System tests and assertions (M4), 210-image regression, synthesis at 200 MHz (M5)"),
]):
    x = 0.45 + (i % 2) * 4.6
    y = 1.35 + (i // 2) * 1.75
    card(s, x, y, 4.45, 1.55, h, b, size=11.5, head_size=14)
text(s, 0.45, 4.95, 9.0, 0.3, "Results: ×2.56 lossless · ×3.31 error ≤ 1 · ×3.71 error ≤ 2 · 10.4 ms per full-HD frame (encoder)",
     size=10, color=MUTED, italic=True)

# ================================================================ 19 references
s = new_slide("References", "References", notes="Main sources for the algorithms, protocols and data.")
refs = [
    "[1] D. A. Huffman, “A method for the construction of minimum-redundancy codes,” Proc. IRE, 1952.",
    "[2] M. J. Weinberger, G. Seroussi, G. Sapiro, “The LOCO-I lossless image compression algorithm: principles and "
    "standardization into JPEG-LS,” IEEE Trans. Image Processing, 2000.",
    "[3] G. K. Wallace, “The JPEG still picture compression standard,” IEEE Trans. Consumer Electronics, 1992.",
    "[4] Arm, AMBA APB Protocol Specification (APB4), IHI 0024.",
    "[5] Arm, AMBA 4 AXI4-Stream Protocol Specification, IHI 0051.",
    "[6] C. E. Cummings, “Clock domain crossing (CDC) design & verification techniques using SystemVerilog,” SNUG 2008.",
    "[7] Unsplash Lite dataset (10,000 photos used for the robustness test); Wikimedia Commons images (licenses per folder).",
]
for i, r in enumerate(refs):
    y = 1.4 + i * 0.52
    box(s, 0.5, y + 0.04, 0.08, 0.36, fill=BLUE, shape=MSO_SHAPE.RECTANGLE)
    text(s, 0.7, y, 8.8, 0.48, r, size=10.5, anchor=MSO_ANCHOR.MIDDLE)

prs.save(OUT)
print(f"wrote {OUT}: {len(prs.slides)} slides")
