"""Generate docs/integration_guide.html (QuadPix-INT-001): integration, flows and message formats.
Figures are inline SVG built by the helpers below. Run:  python3 tools/integration_doc.py
Print to PDF with Edge headless (same pipeline as arch_spec)."""
import os, zlib, html

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
E = lambda s: html.escape(str(s), quote=True)
BLUE, ORANGE, GREEN, INK, MUT, LINE = "#2560C9", "#C25A1C", "#1D7A55", "#16202B", "#55626F", "#C9D2DA"
SOFT = {"blue": "#E3ECFA", "orange": "#FBEEDD", "green": "#DDF2E8", "grey": "#EEF2F5", "red": "#FBE3E1"}
COL = {"apb": BLUE, "axis": GREEN, "irq": ORANGE, "int": MUT, "axi": INK, "err": "#C0392B"}

def svg(w, h, body):
    return (f'<svg viewBox="0 0 {w} {h}" width="{w}" xmlns="http://www.w3.org/2000/svg" font-family="Segoe UI, Arial, sans-serif" font-size="11">'
            f'<defs>' + "".join(f'<marker id="a-{k}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0L10,5L0,10z" fill="{c}"/></marker>' for k, c in COL.items()) +
            f'</defs>{body}</svg>')

def text(x, y, s, size=11, anchor="start", weight=400, fill=INK, extra=""):
    return f'<text x="{x}" y="{y}" font-size="{size}" text-anchor="{anchor}" font-weight="{weight}" fill="{fill}" {extra}>{E(s)}</text>'

def rect(x, y, w, h, fill="#fff", stroke=INK, rx=4, sw=1.2, dash=""):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"' + (f' stroke-dasharray="{dash}"' if dash else "") + "/>"

def line(x1, y1, x2, y2, kind="int", w=1.4, head=True, both=False, dash=""):
    c = COL[kind]
    return (f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{c}" stroke-width="{w}"' + (f' stroke-dasharray="{dash}"' if dash else "") +
            (f' marker-end="url(#a-{kind})"' if head else "") + (f' marker-start="url(#a-{kind})"' if both else "") + "/>")

# ------------------------------------------------------------------ bit-field diagram
def bitfield(fields, width=32, title=None):
    """fields: list of (hi, lo, label, kind) with kind in rw, ro, w1, w1c, res."""
    fill = {"rw": SOFT["blue"], "ro": SOFT["green"], "w1": SOFT["orange"], "w1c": SOFT["orange"], "res": "#F4F4F4"}
    W, x0, bw, y0, h = 700, 10, 680 / width, 22, 70
    out = []
    covered = set()
    for hi, lo, *_ in fields: covered |= set(range(lo, hi + 1))
    allf = list(fields)
    b = width - 1
    while b >= 0:  # fill gaps as reserved
        if b not in covered:
            lo = b
            while lo - 1 >= 0 and lo - 1 not in covered: lo -= 1
            allf.append((b, lo, "reserved", "res")); b = lo - 1
        else: b -= 1
    for hi, lo, lab, kind in allf:
        x = x0 + (width - 1 - hi) * bw; w = (hi - lo + 1) * bw
        out.append(rect(x, y0, w, h, fill[kind], LINE if kind == "res" else INK, 0, 1))
        out.append(text(x + 2, y0 - 6, hi, 8.5, "start", 400, MUT))
        if hi != lo: out.append(text(x + w - 2, y0 - 6, lo, 8.5, "end", 400, MUT))
        col = MUT if kind == "res" else INK
        if w >= len(lab) * 6.2 + 6:
            out.append(text(x + w / 2, y0 + h / 2 + 4, lab, 10, "middle", 600 if kind != "res" else 400, col))
        else:
            cx, cy = x + w / 2 + 3.5, y0 + h / 2
            out.append(f'<text x="{cx}" y="{cy}" font-size="9.5" text-anchor="middle" font-weight="600" fill="{col}" transform="rotate(-90 {cx} {cy})">{E(lab)}</text>')
    leg = [("RW", "rw"), ("RO", "ro"), ("W1 pulse / W1C", "w1"), ("reserved, write 0", "res")]
    lx = 10
    for n, k in leg:
        out.append(rect(lx, y0 + h + 10, 12, 10, fill[k], INK if k != "res" else LINE, 0, 1)); out.append(text(lx + 16, y0 + h + 19, n, 9, fill=MUT)); lx += 120
    return svg(W, y0 + h + 26, "".join(out))

# ------------------------------------------------------------------ sequence diagram
def sequence(lanes, steps, width=700):
    """lanes: names. steps: ('sec', title) | ('m', a, b, label, kind) | ('n', lane, text) | ('alt', text)."""
    n = len(lanes); xs = [60 + i * (width - 120) / (n - 1) for i in range(n)]
    idx = {l: i for i, l in enumerate(lanes)}
    y = 46; body = []
    for st in steps:
        if st[0] == "sec":
            y += 8
            body.append(rect(6, y - 12, width - 12, 18, "#EEF2F5", "#EEF2F5", 2, 0)); body.append(text(12, y + 1, st[1], 10, weight=700, fill=INK)); y += 20
        elif st[0] == "m":
            _, a, b, lab, kind = st; xa, xb = xs[idx[a]], xs[idx[b]]
            dash = "5 3" if kind in ("irq", "int") else ""
            body.append(line(xa, y, xb + (-4 if xb > xa else 4), y, kind, 1.6 if kind == "axis" else 1.3, dash=dash))
            body.append(text(min(xa, xb) + 8, y - 4, lab, 10, "start", 500, COL[kind] if kind != "int" else MUT, 'stroke="#fff" stroke-width="3" paint-order="stroke"'))
            y += 23
        elif st[0] == "n":
            _, ln, t = st; x = xs[idx[ln]]; w = max(110, len(t) * 5.6 + 14)
            x = min(max(x - w / 2, 4), width - w - 4)
            body.append(rect(x, y - 12, w, 18, "#FFFBEA", "#D9C27A", 2, 1)); body.append(text(x + w / 2, y + 1, t, 9.5, "middle", 400, INK)); y += 24
        elif st[0] == "alt":
            body.append(text(width / 2, y, st[1], 9.5, "middle", 600, COL["err"])); y += 20
    head = []
    for l, x in zip(lanes, xs):
        head.append(rect(x - 52, 6, 104, 24, SOFT["blue"] if "QuadPix" in l or l in ("Registers", "Encoder", "Decoder") else "#fff", INK, 4, 1.2))
        head.append(text(x, 22, l, 10.5, "middle", 700))
        head.append(f'<line x1="{x}" y1="30" x2="{x}" y2="{y}" stroke="{LINE}" stroke-width="1.2" stroke-dasharray="4 3"/>')
    return svg(width, y + 6, "".join(head) + "".join(body))

# ------------------------------------------------------------------ figures
def fig_system():
    b = []
    b.append(rect(10, 10, 160, 58, "#fff")); b.append(text(90, 34, "CPU", 12, "middle", 700)); b.append(text(90, 52, "driver software", 10, "middle", fill=MUT))
    b.append(rect(10, 110, 160, 58, "#fff")); b.append(text(90, 134, "DDR memory", 12, "middle", 700)); b.append(text(90, 152, "images · streams", 10, "middle", fill=MUT))
    b.append(rect(210, 10, 60, 158, "#EEF2F5")); b.append(f'<text x="240" y="89" font-size="11" text-anchor="middle" font-weight="700" transform="rotate(-90 240 89)">AXI4 interconnect</text>')
    b.append(line(170, 39, 206, 39, "axi", both=True)); b.append(line(170, 139, 206, 139, "axi", both=True))
    b.append(rect(310, 10, 110, 40, "#fff")); b.append(text(365, 34, "AXI→APB bridge", 10, "middle", 700))
    b.append(line(270, 30, 306, 30, "axi"))
    # DMA
    b.append(rect(310, 80, 110, 230, "#fff")); b.append(text(365, 98, "DMA", 12, "middle", 700)); b.append(text(365, 112, "4 channels", 9.5, "middle", fill=MUT))
    b.append(line(270, 150, 306, 150, "axi", both=True)); b.append(text(288, 144, "AXI4", 8.5, "middle", fill=MUT))
    chans = [("MM2S 0", 140, "in_enc", "pixels", 1), ("S2MM 0", 190, "out_enc", "stream bytes", -1), ("MM2S 1", 240, "in_dec", "stream bytes", 1), ("S2MM 1", 290, "out_dec", "pixels", -1)]
    # QuadPix
    b.append(rect(520, 10, 170, 300, SOFT["blue"], BLUE, 6, 1.6)); b.append(text(605, 30, "QuadPix", 13, "middle", 700, BLUE))
    b.append(rect(530, 40, 150, 50, "#fff")); b.append(text(605, 60, "APB4 slave", 10.5, "middle", 700)); b.append(text(605, 76, "13 registers · pclk", 9.5, "middle", fill=MUT))
    b.append(rect(530, 125, 150, 80, "#fff")); b.append(text(605, 160, "Encoder", 11, "middle", 700)); b.append(text(605, 176, "pixels → bytes", 9.5, "middle", fill=MUT))
    b.append(rect(530, 225, 150, 80, "#fff")); b.append(text(605, 260, "Decoder", 11, "middle", 700)); b.append(text(605, 276, "bytes → pixels", 9.5, "middle", fill=MUT))
    b.append(line(420, 30, 526, 60, "apb", 2)); b.append(text(470, 36, "APB4", 10, "middle", 700, BLUE))
    for ch, y, name, what, d in chans:
        b.append(text(318, y + 4, ch, 9, fill=MUT))
        if d > 0: b.append(line(420, y, 526, y, "axis", 2.2))
        else: b.append(line(526, y, 424, y, "axis", 2.2))
        b.append(text(473, y - 5, name, 10, "middle", 700, GREEN)); b.append(text(473, y + 12, what, 8.5, "middle", fill=MUT))
    b.append(f'<polyline points="530,80 490,80 490,66 290,66 290,4 90,4 90,6" fill="none" stroke="{ORANGE}" stroke-width="1.6" stroke-dasharray="5 3" marker-end="url(#a-irq)"/>')
    b.append(text(380, 62, "irq (level)", 9.5, "middle", 700, ORANGE))
    b.append(text(10, 200, "Legend", 10, weight=700))
    for i, (k, n) in enumerate([("axi", "AXI4 memory-mapped"), ("apb", "APB4 control"), ("axis", "AXI4-Stream 32-bit"), ("irq", "interrupt")]):
        b.append(line(10, 216 + i * 18, 44, 216 + i * 18, k, 2, dash="5 3" if k == "irq" else "")); b.append(text(52, 220 + i * 18, n, 9.5, fill=MUT))
    return svg(700, 318, "".join(b))

def fig_beat():
    b = []
    b.append(text(10, 14, "One 32-bit beat (TDATA). Byte k of a frame travels in lane k mod 4.", 10, weight=600))
    for i in range(4):
        x = 10 + i * 120
        b.append(rect(x, 24, 120, 42, SOFT["green"], INK, 0)); b.append(text(x + 60, 42, f"lane {3 - i}", 10, "middle", 700))
        b.append(text(x + 60, 58, f"tdata[{31 - 8 * i}:{24 - 8 * i}]", 9.5, "middle", fill=MUT))
        b.append(text(x + 60, 84, f"pixel {3 - i} / byte {3 - i}", 9.5, "middle"))
    for j, (n, d) in enumerate([("TVALID", "beat valid"), ("TREADY", "receiver accepts"), ("TLAST", "last beat of frame"), ("TUSER[0]", "first beat (pixel ch.)"), ("TKEEP[3:0]", "valid lanes (last beat)")]):
        y = 28 + j * 15
        b.append(text(510, y + 4, n, 9.5, weight=700, fill=GREEN)); b.append(text(580, y + 4, d, 9.5, fill=MUT))
    return svg(700, 100, "".join(b))

def fig_header():
    cells = [("0x51", "'Q'", "byte 0"), ("0x50", "'P'", "byte 1"), ("0x02", "version", "byte 2"), ("WIDTH", "15:8", "byte 3"), ("WIDTH", "7:0", "byte 4"),
             ("HEIGHT", "15:8", "byte 5"), ("HEIGHT", "7:0", "byte 6"), ("mode", "", "byte 7")]
    b = []
    for i, (a, s, n) in enumerate(cells):
        x = 10 + i * 66
        b.append(rect(x, 20, 66, 46, SOFT["blue"] if i < 3 else SOFT["orange"] if i < 7 else SOFT["green"], INK, 0))
        b.append(text(x + 33, 40, a, 10.5, "middle", 700)); b.append(text(x + 33, 56, s, 9, "middle", fill=MUT)); b.append(text(x + 33, 14, n, 9, "middle", fill=MUT))
    b.append(rect(538, 20, 152, 46, "#fff", INK, 0, 1.2, "4 3")); b.append(text(614, 40, "payload", 10.5, "middle", 700)); b.append(text(614, 56, "(V, C) code words …", 9, "middle", fill=MUT))
    # mode byte detail
    b.append(text(10, 92, "mode byte", 10, weight=700))
    for i, (lab, w) in enumerate([("reserved = 0", 5), ("CRC", 1), ("PRED_EN", 1), ("STEP", 2)]):
        pass
    x = 80
    for lab, bits, hi, fill in [("reserved (0)", 4, 7, "#F4F4F4"), ("CRC*", 1, 3, SOFT["orange"]), ("PRED", 1, 2, SOFT["blue"]), ("STEP", 2, 1, SOFT["blue"])]:
        w = bits * 50; b.append(rect(x, 80, w, 24, fill, INK, 0)); b.append(text(x + w / 2, 96, lab, 9.5, "middle", 600))
        b.append(text(x + 2, 116, str(hi), 8.5, fill=MUT)); x += w
    b.append(text(484, 96, "STEP: 0 lossless · 1 step 3 · 2 step 4 · 3 raw", 9.5, fill=MUT))
    b.append(text(484, 110, "* bit 3 only if the CRC proposal (§7.4) is accepted", 9, fill=ORANGE))
    return svg(700, 124, "".join(b))

def fig_payload():
    b = []
    parts = [("V[100]", 14, BLUE), ("C[0]", 1, ORANGE), ("V[0]", 2, BLUE), ("C[1]", 2, ORANGE), ("V[2]", 5, BLUE), ("C[0]", 1, ORANGE), ("…", 6, MUT)]
    x = 10
    b.append(text(10, 12, "Payload = for each run: value code word V[value], then length code word C[length − 1]; MSB first", 10, weight=600))
    for lab, nbits, c in parts:
        w = nbits * 18
        b.append(rect(x, 22, w, 30, "#fff", c, 0, 1.6)); b.append(text(x + w / 2, 41, lab, 9.5, "middle", 700, c)); b.append(text(x + w / 2, 64, f"{nbits} b" if lab != "…" else "", 8.5, "middle", fill=MUT)); x += w
    b.append(text(10, 84, "run (100, 1)", 9.5, fill=MUT)); b.append(text(10 + 15 * 18, 84, "run (0, 2)", 9.5, fill=MUT)); b.append(text(10 + 19 * 18, 84, "run (2, 1)", 9.5, fill=MUT))
    return svg(700, 92, "".join(b))

def fig_timeline():
    b = []
    lanes = [("APB", BLUE), ("in_enc", GREEN), ("out_enc", GREEN), ("in_dec", GREEN), ("out_dec", GREEN), ("irq", ORANGE)]
    for i, (n, c) in enumerate(lanes):
        y = 20 + i * 26; b.append(text(64, y + 13, n, 10, "end", 700, c)); b.append(f'<line x1="70" y1="{y + 20}" x2="690" y2="{y + 20}" stroke="{LINE}"/>')
    bars = [(0, 80, 140, "cfg enc", BLUE), (0, 160, 200, "cfg dec", BLUE), (1, 150, 520, "image A pixels", GREEN), (2, 165, 450, "stream A bytes", GREEN),
            (3, 210, 400, "stream B bytes", GREEN), (4, 225, 600, "image B pixels", GREEN), (5, 410, 425, "", ORANGE), (5, 530, 545, "", ORANGE), (5, 605, 620, "", ORANGE),
            (0, 430, 470, "clr", BLUE), (0, 550, 590, "rd", BLUE), (0, 625, 665, "clr", BLUE)]
    for ln, x1, x2, lab, c in bars:
        y = 20 + ln * 26; b.append(rect(x1, y + 3, x2 - x1, 15, c if lab == "" else "#fff", c, 2, 1.4))
        if lab: b.append(text((x1 + x2) / 2, y + 14, lab, 9, "middle", 600, c))
    b.append(text(70, 188, "time →   encoder (image A → stream A) and decoder (stream B → image B) run at the same time on separate channels", 9.5, fill=MUT))
    return svg(700, 196, "".join(b))

def fig_cdc():
    b = []
    b.append(rect(10, 10, 240, 230, SOFT["blue"], BLUE, 6)); b.append(text(130, 28, "pclk domain (APB registers)", 10.5, "middle", 700, BLUE))
    b.append(rect(450, 10, 240, 230, SOFT["green"], GREEN, 6)); b.append(text(570, 28, "aclk domain (engines, streams)", 10.5, "middle", 700, GREEN))
    rows = [("ENC_START, DEC_START", "toggle sync", "→"), ("ENC_SRST, DEC_SRST", "toggle sync", "→"), ("ENC_EN, DEC_EN", "2-FF sync", "→"),
            ("MODE, SIZE, CLK_DIV", "quasi-static, sampled at START", "→"), ("BUSY, DONE, ERR, GATED, EXPANDED", "2-FF sync", "←"), ("OUT_BYTES, CYCLES, codes, DEC_SIZE", "stable after DONE", "←")]
    for i, (sig, how, d) in enumerate(rows):
        y = 52 + i * 31
        b.append(text(20, y + 4, sig, 9.5, weight=600))
        b.append(rect(270, y - 10, 160, 20, "#fff", INK, 10, 1)); b.append(text(350, y + 4, how, 9, "middle"))
        if d == "→": b.append(line(250, y, 268, y, "int", 1.2, head=False)); b.append(line(430, y, 446, y, "int", 1.2))
        else: b.append(line(446, y, 432, y, "int", 1.2, head=False)); b.append(line(268, y, 254, y, "int", 1.2))
    b.append(text(350, 236, "no image data crosses", 9.5, "middle", 700, MUT))
    return svg(700, 248, "".join(b))

# ------------------------------------------------------------------ worked example (real ROM tables)
def example():
    def rom(f): return [(int(l[:2], 16), int(l[2:6], 16)) for l in open(os.path.join(ROOT, "matlab/accel", f)).read().split()]
    V, C = rom("rom_dpcm_V.hex"), rom("rom_dpcm_C.hex")
    img = [[100, 100, 100, 102, 102, 102], [50, 50, 50, 50, 51, 51]]
    H, W = len(img), len(img[0]); sym = []
    for r in img:
        p = 0
        for x in r: sym.append((x - p) % 256); p = x
    runs = []
    for s in sym:
        if runs and runs[-1][0] == s and runs[-1][1] < 256: runs[-1][1] += 1
        else: runs.append([s, 1])
    bits, rows = "", []
    for v, n in runs:
        lv, cv = V[v]; lc, cc = C[n - 1]; bv, bc = format(cv, f"0{lv}b"), format(cc, f"0{lc}b"); bits += bv + bc
        rows.append((v, n, bv, bc))
    pad = (-len(bits)) % 8; nb = len(bits); bits += "0" * pad
    pay = [int(bits[i:i + 8], 2) for i in range(0, len(bits), 8)]
    hdr = [0x51, 0x50, 2, W >> 8, W & 255, H >> 8, H & 255, 0x04]
    st = hdr + pay
    pix = [x for r in img for x in r]
    return dict(img=img, sym=sym, runs=rows, nbits=nb, pad=pad, stream=st, pix=pix, W=W, H=H, crc=zlib.crc32(bytes(st)))

def beats(data, user=False):
    out = []
    for i in range(0, len(data), 4):
        b = data[i:i + 4]; k = len(b)
        out.append(dict(n=i // 4, tdata="0x" + "".join(f"{x:02X}" for x in reversed(b + [0] * (4 - k))), keep="".join("1" if j < k else "0" for j in range(3, -1, -1)),
                        last=int(i + 4 >= len(data)), user=int(user and i == 0), content=" ".join(f"{x:02X}" for x in b)))
    return out

# ------------------------------------------------------------------ document
def build():
    ex = example()
    pin, sout = beats(ex["pix"], True), beats(ex["stream"])
    def btable(bs, user_col, what):
        h = "<table><tr><th class=c>Beat</th><th>TDATA</th><th>Bytes (lane 0 first)</th>" + ("<th class=c>TUSER</th>" if user_col else "") + "<th class=c>TKEEP</th><th class=c>TLAST</th><th>Contains</th></tr>"
        for b, w in zip(bs, what):
            h += f"<tr><td class=c>{b['n']}</td><td class=mono>{b['tdata']}</td><td class=mono>{b['content']}</td>" + (f"<td class=c>{b['user']}</td>" if user_col else "") + f"<td class='c mono'>{b['keep']}</td><td class=c>{b['last']}</td><td>{w}</td></tr>"
        return h + "</table>"

    enc_flow = sequence(["Driver (CPU)", "Registers", "Encoder", "DMA", "DDR"], [
        ("sec", "1  Configure over APB (engine idle)"),
        ("m", "Driver (CPU)", "Registers", "W IRQ_EN = 0x0000_0003   (ENC_DONE, ENC_ERR)", "apb"),
        ("m", "Driver (CPU)", "Registers", "W CTRL = 0x0000_0001   (ENC_EN: clock on)", "apb"),
        ("m", "Registers", "Encoder", "EN (2-FF sync) → clock gate opens", "int"),
        ("m", "Driver (CPU)", "Registers", "W ENC_MODE = 0x0000_0004   (lossless, PRED_EN)", "apb"),
        ("m", "Driver (CPU)", "Registers", "W ENC_SIZE = 0x0002_0006   (H = 2, W = 6)", "apb"),
        ("m", "Driver (CPU)", "DMA", "program MM2S0: src = image, len = W·H bytes", "axi"),
        ("m", "Driver (CPU)", "DMA", "program S2MM0: dst = buffer, max = W·H + 8 bytes", "axi"),
        ("m", "Driver (CPU)", "Registers", "W CTRL = 0x0000_0005   (ENC_EN + ENC_START)", "apb"),
        ("m", "Registers", "Encoder", "START (toggle sync); MODE and SIZE sampled", "int"),
        ("sec", "2  Stream over AXI4-Stream"),
        ("m", "DDR", "DMA", "read image (AXI4 bursts)", "axi"),
        ("m", "DMA", "Encoder", "in_enc: pixel beats, TUSER on first, TLAST on last", "axis"),
        ("m", "Encoder", "DMA", "out_enc: header (2 beats), then payload beats", "axis"),
        ("m", "Encoder", "DMA", "out_enc: last beat with TLAST, TKEEP", "axis"),
        ("m", "DMA", "DDR", "write stream bytes", "axi"),
        ("sec", "3  Finish"),
        ("m", "Encoder", "Registers", "DONE, OUT_BYTES (2-FF sync / stable)", "int"),
        ("m", "Registers", "Driver (CPU)", "irq ↑", "irq"),
        ("m", "Driver (CPU)", "Registers", "R STATUS → 0x0000_0002   (ENC_DONE)", "apb"),
        ("m", "Driver (CPU)", "Registers", "R ENC_OUT_BYTES → 15", "apb"),
        ("m", "Driver (CPU)", "Registers", "W IRQ_STATUS = 0x0000_0001   (clear) → irq ↓", "apb"),
        ("n", "Driver (CPU)", "if STATUS.ENC_EXPANDED: re-encode with STEP = 3 (raw), §5.5"),
    ])
    dec_flow = sequence(["Driver (CPU)", "Registers", "Decoder", "DMA", "DDR"], [
        ("sec", "1  Configure (no size or mode: they come from the header)"),
        ("m", "Driver (CPU)", "Registers", "W IRQ_EN = 0x0000_000C   (DEC_DONE, DEC_ERR)", "apb"),
        ("m", "Driver (CPU)", "DMA", "program MM2S1: src = stream, len = stream bytes", "axi"),
        ("m", "Driver (CPU)", "DMA", "program S2MM1: dst = image buffer, max = W·H", "axi"),
        ("m", "Driver (CPU)", "Registers", "W CTRL = 0x0000_000A   (DEC_EN + DEC_START)", "apb"),
        ("m", "Registers", "Decoder", "START (toggle sync)", "int"),
        ("sec", "2  Stream"),
        ("m", "DMA", "Decoder", "in_dec: header beats → magic, version, W, H, mode checked", "axis"),
        ("m", "DMA", "Decoder", "in_dec: payload beats, TLAST + TKEEP on last", "axis"),
        ("m", "Decoder", "DMA", "out_dec: pixel beats, TUSER first, TLAST last", "axis"),
        ("m", "DMA", "DDR", "write image", "axi"),
        ("sec", "3  Finish"),
        ("m", "Registers", "Driver (CPU)", "irq ↑", "irq"),
        ("m", "Driver (CPU)", "Registers", "R STATUS → 0x0000_0020   (DEC_DONE)", "apb"),
        ("m", "Driver (CPU)", "Registers", "R DEC_SIZE → 0x0002_0006,  R DEC_MODE → 0x04", "apb"),
        ("m", "Driver (CPU)", "Registers", "W IRQ_STATUS = 0x0000_0004   (clear)", "apb"),
    ])
    err_flow = sequence(["Driver (CPU)", "Registers", "Decoder", "DMA"], [
        ("sec", "Corrupted stream on in_dec"),
        ("m", "DMA", "Decoder", "in_dec beat 0: 0x00025052   (byte 0 = 'R', not 'Q')", "axis"),
        ("n", "Decoder", "header check fails → ERR, code 8 (BAD_MAGIC)"),
        ("m", "DMA", "Decoder", "remaining beats accepted and dropped until TLAST", "axis"),
        ("n", "Decoder", "PROPOSED: drain to TLAST so the DMA channel completes"),
        ("m", "Registers", "Driver (CPU)", "irq ↑   (IRQ_STATUS.DEC_ERR)", "irq"),
        ("m", "Driver (CPU)", "Registers", "R STATUS → 0x0080_0040   (DEC_ERR, code 8)", "apb"),
        ("m", "Driver (CPU)", "Registers", "W CTRL = 0x0000_0022   (DEC_EN + DEC_SRST)", "apb"),
        ("m", "Driver (CPU)", "Registers", "W IRQ_STATUS = 0x0000_0008   (clear)", "apb"),
        ("n", "Driver (CPU)", "report to software; fetch the stream again or skip it"),
    ])
    init_flow = sequence(["Driver (CPU)", "Registers", "Engines"], [
        ("sec", "Power-on"),
        ("m", "Registers", "Engines", "presetn / aresetn released (synchronous release)", "int"),
        ("m", "Driver (CPU)", "Registers", "R ID → 0x5150_0002   ('QP', v0.2)", "apb"),
        ("m", "Driver (CPU)", "Registers", "W IRQ_STATUS = 0x0000_001F   (clear stale bits)", "apb"),
        ("m", "Driver (CPU)", "Registers", "W CLK_DIV = 0   (full speed)", "apb"),
        ("m", "Driver (CPU)", "Registers", "W CTRL = 0x0000_0003   (both engines on)", "apb"),
        ("m", "Driver (CPU)", "Registers", "R STATUS → ENC_GATED = DEC_GATED = 0", "apb"),
    ], width=520)

    sym = " ".join(str(s) for s in ex["sym"])
    runs = "".join(f"<tr><td class=num>{v}</td><td class=num>{n}</td><td class=mono>{bv}</td><td class=mono>{bc}</td><td class=num>{len(bv) + len(bc)}</td></tr>" for v, n, bv, bc in ex["runs"])
    stream_hex = " ".join(f"{x:02X}" for x in ex["stream"])

    css = open(os.path.join(ROOT, "docs/arch_spec.html"), encoding="utf-8").read().split("<style>")[1].split("</style>")[0]
    css += """.flow figure{margin:6pt 0} .kv td:first-child{white-space:nowrap;font-weight:600}
    .bad{color:#C0392B;font-weight:700} .ok{color:#1D7A55;font-weight:700} code{font-family:Consolas,monospace;font-size:9pt}"""

    doc = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><title>QuadPix Integration Guide v0.1</title><style>{css}</style></head><body>
<section class="cover"><div>
<p class="eyebrow">VLSI Lab · Project 11093 · Technion</p>
<h1>QuadPix<br>Integration Guide</h1>
<p class="sub">How QuadPix connects to a system, what travels on each bus, and the step-by-step flows for encode, decode, errors and power-up. Companion to the Architecture Specification QuadPix-ARCH-001 v0.2.</p>
</div><div><table class="meta" style="width:auto;border:0">
<tr><td style="border:0"><b>Document</b></td><td style="border:0">QuadPix-INT-001</td></tr>
<tr><td style="border:0"><b>Version</b></td><td style="border:0">0.1 (draft)</td></tr>
<tr><td style="border:0"><b>Date</b></td><td style="border:0">4 December 2026</td></tr>
<tr><td style="border:0"><b>Authors</b></td><td style="border:0">Huseen-Mohammad Agbaria, Faleh Falah</td></tr>
<tr><td style="border:0"><b>Supervisor</b></td><td style="border:0">Mohammad Boshnak</td></tr></table>
<p class="legend">Status tags: <span class="st A">AGREED</span> <span class="st P">PROPOSED</span> <span class="st O">OPEN</span>, as in the architecture specification.</p></div></section>

<h2>1. The short version</h2>
<p>QuadPix talks to the rest of the chip over three kinds of connection. There are no command packets: software controls it by writing registers, and data flows as framed streams.</p>
<table><tr><th>Connection</th><th>Bus</th><th>Who drives it</th><th>What one “message” is</th><th>Section</th></tr>
<tr><td><b>Control</b></td><td>APB4, 32-bit, pclk</td><td>CPU (driver), through the AXI→APB bridge</td><td>One register read or write: address + data, 2 clock cycles</td><td>§3</td></tr>
<tr><td><b>Data</b></td><td>4 × AXI4-Stream, 32-bit, aclk: <b>in_enc, out_enc, in_dec, out_dec</b></td><td>DMA (4 channels) and QuadPix</td><td>A <i>frame</i>: a sequence of 32-bit beats from TUSER/first beat to TLAST</td><td>§4</td></tr>
<tr><td><b>Notification</b></td><td>irq, one wire, level</td><td>QuadPix</td><td>irq high = some enabled event happened; details in IRQ_STATUS</td><td>§3.4</td></tr></table>
<p>Inside the data connection, an encoded frame has its own format: an 8-byte header followed by the Huffman payload (§4.3). That format is what the encoder writes on out_enc and the decoder expects on in_dec.</p>

<h2>2. Integration</h2>
<figure>{fig_system()}</figure>
<p class="cap"><b>Figure 1.</b> System integration. The CPU configures QuadPix over APB4; a 4-channel DMA moves images and streams between DDR and the four stream channels; irq reports completion and errors.</p>
<h3>2.1 The four stream channels</h3>
<p>Each engine has its own input and output channel, so encode and decode run independently and at the same time <span class="st A">AGREED</span>. The names below are the ones used in this guide; the RTL port names are in the second column.</p>
<table><tr><th>Channel</th><th>RTL port</th><th>Direction</th><th>Carries</th><th>DMA channel</th><th>Frame marks</th></tr>
<tr><td><b>in_enc</b></td><td class=mono>s_enc_axis</td><td>DMA → QuadPix</td><td>Image pixels, raster order, 4 per beat</td><td>MM2S 0 (memory → stream)</td><td>TUSER first beat, TLAST last beat</td></tr>
<tr><td><b>out_enc</b></td><td class=mono>m_enc_axis</td><td>QuadPix → DMA</td><td>Encoded stream bytes (header + payload)</td><td>S2MM 0 (stream → memory)</td><td>TLAST + TKEEP on last beat</td></tr>
<tr><td><b>in_dec</b></td><td class=mono>s_dec_axis</td><td>DMA → QuadPix</td><td>Encoded stream bytes</td><td>MM2S 1</td><td>TLAST + TKEEP on last beat</td></tr>
<tr><td><b>out_dec</b></td><td class=mono>m_dec_axis</td><td>QuadPix → DMA</td><td>Decoded pixels</td><td>S2MM 1</td><td>TUSER first beat, TLAST last beat</td></tr></table>
<h3>2.2 Clocks, resets and what the integrator must provide</h3>
<table class="kv"><tr><th>Item</th><th>Requirement</th></tr>
<tr><td>pclk, presetn</td><td>APB clock and active-low reset, synchronous release. Same clock as the APB bridge.</td></tr>
<tr><td>aclk, aresetn</td><td>Stream and engine clock (target 200 MHz <span class="st O">OPEN</span>). The DMA stream side must run on aclk.</td></tr>
<tr><td>Address window</td><td>4 KB on the APB bus (registers 0x000–0x030; the rest returns PSLVERR).</td></tr>
<tr><td>Interrupt</td><td>One level-sensitive, active-high input on the interrupt controller.</td></tr>
<tr><td>DMA</td><td>Two memory→stream and two stream→memory channels, 32-bit, that honour TLAST (S2MM stops at TLAST and reports the byte count).</td></tr>
<tr><td>Buffers</td><td>Encode output buffer of W·H + 8 bytes (+4 with CRC, §7.4); decode output buffer of W·H bytes.</td></tr></table>
<h3>2.3 Encoder and decoder together</h3>
<figure>{fig_timeline()}</figure>
<p class="cap"><b>Figure 2.</b> Both engines busy at once: separate channels, separate DONE interrupts, one shared APB port.</p>

<h2>3. Control messages (APB4)</h2>
<h3>3.1 One APB message</h3>
<p>Every control message is a single APB transfer. It always has the same shape: one SETUP cycle and one ACCESS cycle. QuadPix ties PREADY high, so it never adds wait states.</p>
<table><tr><th>Field</th><th>Width</th><th>Write message</th><th>Read message</th></tr>
<tr><td class=mono>PADDR</td><td>12</td><td>register offset (Table 2)</td><td>register offset</td></tr>
<tr><td class=mono>PWRITE</td><td>1</td><td>1</td><td>0</td></tr>
<tr><td class=mono>PWDATA</td><td>32</td><td>new value</td><td>—</td></tr>
<tr><td class=mono>PSTRB</td><td>4</td><td>bytes to write (normally 1111)</td><td>0000</td></tr>
<tr><td class=mono>PRDATA</td><td>32</td><td>—</td><td>register value, from QuadPix</td></tr>
<tr><td class=mono>PSLVERR</td><td>1</td><td>1 if address unmapped or register read-only</td><td>1 if address unmapped</td></tr></table>
<p>In the flows below a message is written as <code>W REG = value</code> or <code>R REG → value</code>.</p>
<h3>3.2 Register map</h3>
<table><tr><th>Offset</th><th>Register</th><th>Access</th><th>Use</th></tr>
<tr><td class=mono>0x000</td><td>ID</td><td>RO</td><td>0x5150_0002: 'QP', version 0.2</td></tr>
<tr><td class=mono>0x004</td><td>CTRL</td><td>RW</td><td>engine on/off, START and soft-reset pulses</td></tr>
<tr><td class=mono>0x008</td><td>ENC_MODE</td><td>RW*</td><td>compression step and predictor</td></tr>
<tr><td class=mono>0x00C</td><td>ENC_SIZE</td><td>RW*</td><td>image width and height</td></tr>
<tr><td class=mono>0x010</td><td>CLK_DIV</td><td>RW*</td><td>speed throttle N</td></tr>
<tr><td class=mono>0x014</td><td>STATUS</td><td>RO</td><td>busy, done, error and codes</td></tr>
<tr><td class=mono>0x018</td><td>ENC_OUT_BYTES</td><td>RO</td><td>size of the last encoded stream</td></tr>
<tr><td class=mono>0x01C</td><td>DEC_SIZE</td><td>RO</td><td>W, H from the last decoded header</td></tr>
<tr><td class=mono>0x020</td><td>DEC_MODE</td><td>RO</td><td>mode byte from the last decoded header</td></tr>
<tr><td class=mono>0x024</td><td>IRQ_EN</td><td>RW</td><td>which events raise irq</td></tr>
<tr><td class=mono>0x028</td><td>IRQ_STATUS</td><td>W1C</td><td>which events happened; write 1 to clear</td></tr>
<tr><td class=mono>0x02C / 0x030</td><td>ENC_CYCLES / DEC_CYCLES</td><td>RO</td><td>cycle counts of the last run <span class="st O">OPEN</span></td></tr></table>
<p class="legend">RW* = writable only while that engine is idle; a write while busy is ignored and sets STATUS.CFG_IGNORED <span class="st A">AGREED</span>.</p>
<h3>3.3 The fields of each control message</h3>
<p class="legend">Diagrams show the low bits only where the upper bits are all reserved (read 0, write 0).</p><h4>CTRL (0x004), bits [7:0]</h4><figure>{bitfield(width=8, fields=[(5, 5, "DEC_SRST", "w1"), (4, 4, "ENC_SRST", "w1"), (3, 3, "DEC_START", "w1"), (2, 2, "ENC_START", "w1"), (1, 1, "DEC_EN", "rw"), (0, 0, "ENC_EN", "rw")])}</figure>
<h4>ENC_MODE (0x008), bits [7:0]</h4><figure>{bitfield(width=8, fields=[(3, 3, "CRC_EN*", "rw"), (2, 2, "PRED_EN", "rw"), (1, 0, "STEP", "rw")])}</figure>
<p class="legend">STEP: 0 lossless, 1 step 3 (max error 1), 2 step 4 (max error 2), 3 raw. PRED_EN resets to 1. *CRC_EN only if §7.4 is accepted.</p>
<h4>ENC_SIZE (0x00C)</h4><figure>{bitfield([(31, 16, "HEIGHT (1–65535)", "rw"), (15, 0, "WIDTH (1–65535)", "rw")])}</figure>
<h4>STATUS (0x014), bits [23:0]</h4><figure>{bitfield(width=24, fields=[(23, 20, "DEC_ERR_CODE", "ro"), (19, 16, "ENC_ERR_CODE", "ro"), (9, 9, "CFG_IGNORED", "ro"), (8, 8, "ENC_EXPANDED", "ro"), (7, 7, "DEC_GATED", "ro"), (6, 6, "DEC_ERR", "ro"), (5, 5, "DEC_DONE", "ro"), (4, 4, "DEC_BUSY", "ro"), (3, 3, "ENC_GATED", "ro"), (2, 2, "ENC_ERR", "ro"), (1, 1, "ENC_DONE", "ro"), (0, 0, "ENC_BUSY", "ro")])}</figure>
<h4>IRQ_EN (0x024) and IRQ_STATUS (0x028), bits [7:0]</h4><figure>{bitfield(width=8, fields=[(4, 4, "CFG_IGNORED", "w1c"), (3, 3, "DEC_ERR", "w1c"), (2, 2, "DEC_DONE", "w1c"), (1, 1, "ENC_ERR", "w1c"), (0, 0, "ENC_DONE", "w1c")])}</figure>
<h3>3.4 The interrupt message</h3>
<p><code>irq = OR(IRQ_STATUS &amp; IRQ_EN)</code>. An event sets its IRQ_STATUS bit (sticky); irq stays high until software writes 1 to that bit. The interrupt carries no data: the handler reads STATUS to learn what happened.</p>
<table><tr><th>Error code</th><th>Name</th><th>Meaning</th></tr>
<tr><td class=num>1</td><td>ENC_SIZE_MISMATCH</td><td>in_enc TLAST came before or after W·H pixels</td></tr>
<tr><td class=num>2</td><td>ENC_NO_SOF</td><td>first in_enc beat had TUSER = 0</td></tr>
<tr><td class=num>3</td><td>ENC_BAD_CONFIG</td><td>W or H = 0, or reserved mode bits set</td></tr>
<tr><td class=num>8</td><td>DEC_BAD_MAGIC</td><td>header does not start with 'QP'</td></tr>
<tr><td class=num>9</td><td>DEC_BAD_VERSION</td><td>version byte is not 2</td></tr>
<tr><td class=num>10</td><td>DEC_BAD_MODE</td><td>reserved bits set in the mode byte</td></tr>
<tr><td class=num>11</td><td>DEC_BAD_CODE</td><td>no valid code word within 15 bits</td></tr>
<tr><td class=num>12</td><td>DEC_RUN_OVERFLOW</td><td>runs add up to more than W·H</td></tr>
<tr><td class=num>13</td><td>DEC_TRUNCATED</td><td>in_dec TLAST before all pixels were decoded</td></tr>
<tr><td class=num>14</td><td>DEC_BAD_CRC</td><td>stream CRC does not match (only with §7.4) <span class="st P">PROPOSED</span></td></tr></table>

<h2>4. Data messages (AXI4-Stream)</h2>
<h3>4.1 One beat</h3>
<figure>{fig_beat()}</figure>
<p class="cap"><b>Figure 3.</b> A beat is the unit of transfer: it moves on a clock edge where TVALID and TREADY are both 1. Byte or pixel 0 of each group of four is in tdata[7:0].</p>
<h3>4.2 One frame per channel</h3>
<table><tr><th>Channel</th><th>Frame</th><th>First beat</th><th>Last beat</th><th>Length</th></tr>
<tr><td>in_enc</td><td>one image</td><td>TUSER = 1 (checked: ENC_NO_SOF)</td><td>TLAST = 1 (checked: ENC_SIZE_MISMATCH); TKEEP if W·H is not a multiple of 4</td><td>⌈W·H / 4⌉ beats</td></tr>
<tr><td>out_enc</td><td>one encoded stream</td><td>header bytes 0–3</td><td>TLAST = 1, TKEEP marks 1–4 valid bytes</td><td>ENC_OUT_BYTES bytes</td></tr>
<tr><td>in_dec</td><td>one encoded stream</td><td>header bytes 0–3</td><td>TLAST = 1 (checked: DEC_TRUNCATED)</td><td>as stored</td></tr>
<tr><td>out_dec</td><td>one image</td><td>TUSER = 1</td><td>TLAST = 1, TKEEP if needed</td><td>⌈W·H / 4⌉ beats</td></tr></table>
<p>Pixels are packed continuously across rows, so a row may start in the middle of a beat. Only the last beat of a frame can be partial <span class="st O">OPEN: TKEEP on the pixel channels</span>.</p>
<h3>4.3 The encoded stream format (version 2)</h3>
<figure>{fig_header()}</figure>
<p class="cap"><b>Figure 4.</b> Every encoded frame begins with this 8-byte header, written by the encoder and checked by the decoder <span class="st P">PROPOSED</span>. Width and height are big-endian.</p>
<figure>{fig_payload()}</figure>
<p class="cap"><b>Figure 5.</b> The payload: for each run of equal symbols, one value code word and one length code word from the fixed Huffman ROMs (at most 15 bits each), MSB first, zero-padded to a whole byte at the end. In raw mode the payload is the pixel bytes.</p>

<h2>5. Flows</h2>
<h3>5.1 Power-up</h3>
<figure>{init_flow}</figure>
<p class="cap"><b>Figure 6.</b> Power-up: check the ID, clear stale interrupts, set the speed, turn the engines on.</p>
<h3>5.2 Encode one image</h3>
<figure>{enc_flow}</figure>
<p class="cap"><b>Figure 7.</b> Encode flow. Blue = APB messages, green = stream frames, black = DMA/memory traffic, orange = interrupt, grey dashed = internal signals.</p>
<h3>5.3 Decode one stream</h3>
<figure>{dec_flow}</figure>
<p class="cap"><b>Figure 8.</b> Decode flow. The decoder learns W, H and mode from the header, so software only starts it.</p>
<h3>5.4 Error and recovery</h3>
<figure>{err_flow}</figure>
<p class="cap"><b>Figure 9.</b> A corrupted stream: the decoder stops, reports code 8, and is cleared with a soft reset.</p>
<h3>5.5 Other flows</h3>
<table><tr><th>Flow</th><th>Messages</th></tr>
<tr><td>Image expands</td><td>Encode finishes with STATUS.ENC_EXPANDED = 1 (stream &gt; W·H + 8 bytes) → <code>W ENC_MODE = 0x3</code> (raw) → encode again. Output = header + W·H pixel bytes.</td></tr>
<tr><td>Change mode</td><td>Wait for ENC_BUSY = 0 → <code>W ENC_MODE</code> / <code>W ENC_SIZE</code>. If written while busy: ignored, STATUS.CFG_IGNORED = 1, irq if enabled.</td></tr>
<tr><td>Slow down</td><td>Engines idle → <code>W CLK_DIV = N</code>; engines then advance on 1 of every N+1 aclk cycles and hold TREADY low on the others.</td></tr>
<tr><td>Turn an engine off</td><td>Engine idle → <code>W CTRL</code> with ENC_EN (or DEC_EN) = 0 → <code>R STATUS</code> until ENC_GATED = 1.</td></tr>
<tr><td>Abort</td><td><code>W CTRL</code> with ENC_SRST or DEC_SRST = 1; the engine returns to idle; the DMA channel must be stopped by software.</td></tr></table>

<h2>6. Worked example: every message for one small image</h2>
<p>A 6 × 2 image, encoded lossless with the predictor on, using the real Huffman ROM tables (<code>rom_dpcm_V.hex</code>, <code>rom_dpcm_C.hex</code>). All numbers below are computed by <code>tools/integration_doc.py</code>.</p>
<table><tr><th>Row 0</th><td class=mono>{" ".join(str(x) for x in ex["img"][0])}</td></tr><tr><th>Row 1</th><td class=mono>{" ".join(str(x) for x in ex["img"][1])}</td></tr>
<tr><th>DPCM symbols</th><td class=mono>{sym}</td></tr></table>
<h3>6.1 Control</h3>
<p class=mono>W IRQ_EN = 0x0000_0003 · W CTRL = 0x0000_0001 · W ENC_MODE = 0x0000_0004 · W ENC_SIZE = 0x0002_0006 · W CTRL = 0x0000_0005</p>
<h3>6.2 in_enc frame (pixels)</h3>
{btable(pin, True, ["pixels 0–3", "pixels 4–7", "pixels 8–11"])}
<h3>6.3 Runs and code words</h3>
<table><tr><th class=num>Value</th><th class=num>Length</th><th>V[value]</th><th>C[length − 1]</th><th class=num>Bits</th></tr>{runs}</table>
<p>{ex["nbits"]} payload bits + {ex["pad"]} pad bit = {len(ex["stream"]) - 8} bytes. Stream = <span class=mono>{stream_hex}</span> ({len(ex["stream"])} bytes).</p>
<h3>6.4 out_enc frame (stream bytes)</h3>
{btable(sout, False, ["'Q' 'P' version, W[15:8]", "W[7:0], H, mode", "payload", "payload, last 3 bytes"])}
<h3>6.5 Finish</h3>
<p class=mono>irq ↑ · R STATUS → 0x0000_0002 · R ENC_OUT_BYTES → {len(ex["stream"])} · W IRQ_STATUS = 0x0000_0001</p>
<p>Decoding sends the same four beats on in_dec and returns the three pixel beats of §6.2 on out_dec. With 8 bytes of header, an image this small does not shrink (15 bytes against 12); the header cost disappears on real images (×2.56 lossless on the 210-image set with the new closed-loop tables).</p>

<h2 class="pb">7. Clock domain crossing and the parity idea</h2>
<h3>7.1 What crosses</h3>
<figure>{fig_cdc()}</figure>
<p class="cap"><b>Figure 10.</b> Every signal that crosses between pclk and aclk and how it crosses. Only control crosses; pixels and stream bytes never leave aclk.</p>
<h3>7.2 Why parity does not fix CDC</h3>
<p>A parity bit detects that some bits of a word were flipped. CDC failures are not flipped bits travelling on a wire. They are timing failures at the receiving flip-flops, and parity cannot repair them:</p>
<table><tr><th>CDC failure</th><th>What happens</th><th>Can parity help?</th><th>Real fix</th></tr>
<tr><td>Metastability</td><td>A flip-flop samples during a change and its output hangs between 0 and 1 for a while</td><td class=bad>No: the parity bit is a crossing signal too and can go metastable itself</td><td>2-FF synchronizer: give it a clock period to settle</td></tr>
<tr><td>Bits of a bus arrive in different cycles</td><td>The receiver sees a mix of old and new bits for one cycle</td><td class=bad>No: see the example below; some wrong values pass the check</td><td>Don't sync a bus bit by bit: Gray code, handshake, or quasi-static + sample at START</td></tr>
<tr><td>Missed pulse</td><td>A one-cycle pulse falls between two edges of the other clock</td><td class=bad>No: there is nothing left to check</td><td>Toggle synchronizer</td></tr></table>
<p><b>Example.</b> A 4-bit counter goes from 7 to 8 with an even-parity bit. Both values have the same parity bit, so if b3 and b1 arrive one cycle before b2 and b0:</p>
<table><tr><th>Cycle</th><th>Bits seen b3..b0</th><th>Parity bit</th><th>Value</th><th>Parity check</th></tr>
<tr><td>n</td><td class=mono>0111</td><td class=mono>1</td><td>7</td><td class=ok>pass (correct)</td></tr>
<tr><td>n+1</td><td class=mono>1101</td><td class=mono>1</td><td>13, never sent</td><td class=bad>pass (wrong value accepted)</td></tr>
<tr><td>n+2</td><td class=mono>1000</td><td class=mono>1</td><td>8</td><td class=ok>pass (correct)</td></tr></table>
<p>Even when parity does catch a bad mix, the receiver can only throw the word away and ask again. That request-and-retry loop is a handshake, which is the correct CDC fix in the first place.</p>
<p><b>QuadPix already avoids all three failures by construction</b> (Figure 10). Single-bit levels use 2-FF synchronizers. START and SRST use toggle synchronizers. Multi-bit configuration changes only while the engine is idle and is sampled when START arrives, so it has been stable for many cycles <span class="st A">AGREED</span>. Results are read only after DONE. A CDC lint run (structural check) should confirm this in RTL.</p>
<h3>7.3 Removing CDC altogether</h3>
<p>If pclk and aclk are the same clock (open issue 1), the CDC block, its 3-cycle latencies and all of §7.1 disappear. This is the simplest choice for the first RTL and FPGA prototype <span class="st O">OPEN</span>.</p>
<h3>7.4 Where a check code does help: the streams <span class="st P">PROPOSED</span></h3>
<p>Your parity idea is useful for a different problem. A compressed stream that is damaged in memory, in the DMA or in storage decodes into a wrong image without any error. Most bit flips change the code word boundaries and end in DEC_BAD_CODE or DEC_RUN_OVERFLOW. Some flips only change a value code into another valid one, and those pass silently. A check code catches them:</p>
<ul>
<li><b>CRC-32 trailer.</b> When ENC_MODE.CRC_EN = 1, the encoder sets mode bit 3 and appends 4 bytes after the padded payload: CRC-32 (IEEE 802.3) over header + payload. The decoder recomputes it and reports DEC_BAD_CRC (code 14) on a mismatch. Cost: one 32-bit CRC register with an 8-bit-per-cycle update in each engine, plus 4 bytes per frame.</li>
<li><b>Why CRC and not parity:</b> one parity bit misses every even number of flipped bits; CRC-32 catches all burst errors up to 32 bits and almost all others.</li>
<li><b>Example:</b> for the stream of §6 the trailer would be <span class=mono>0x{ex["crc"]:08X}</span>.</li>
<li>This is the “header CRC” already listed as open issue 5 in the specification; this proposal extends it to the whole stream.</li>
</ul>
<p class="legend">For safety-critical systems, AMBA APB5 and AXI5 also define optional parity signals on each bus to detect wire faults. They are out of scope for QuadPix.</p>

<h2>8. Decisions to confirm with the supervisor</h2>
<table><tr><th>#</th><th>Question</th><th>Proposal</th></tr>
<tr><td>1</td><td>Channel names</td><td>Document the four streams as in_enc / out_enc / in_dec / out_dec (RTL keeps s_/m_ names)</td></tr>
<tr><td>2</td><td>One clock or two</td><td>One clock for the first RTL; keep the CDC design of §7.1 for the two-clock version</td></tr>
<tr><td>3</td><td>Stream CRC</td><td>Add CRC-32 trailer, mode bit 3, error code 14 (§7.4)</td></tr>
<tr><td>4</td><td>Decoder after an error</td><td>Drain in_dec to TLAST so the DMA channel completes (§5.4)</td></tr>
<tr><td>5</td><td>TKEEP on pixel channels</td><td>Add it, so W·H need not be a multiple of 4</td></tr></table>
<div class="box info"><b>Inconsistencies found while writing this guide.</b> (1) <code>quadpix_pkg.sv</code> sets ID_VALUE to 0x5150_0001; the specification says 0x5150_0002. (2) The MATLAB golden model <code>quadpix_encode.m</code> still writes header version 1 (mode byte = pred + 2·log2(step)); the RTL and this guide use version 2 (open issue 8).</div>
</body></html>"""
    import re
    doc = re.sub(r'</figure>\s*(<p class="cap">.*?</p>)', r"\1</figure>", doc, flags=re.S)
    out = os.path.join(ROOT, "docs/integration_guide.html")
    open(out, "w", encoding="utf-8").write(doc)
    print("wrote", out, "stream", " ".join(f"{x:02X}" for x in ex["stream"]), "crc", hex(ex["crc"]))

if __name__ == "__main__":
    build()
