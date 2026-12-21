"""Figure generator for the QuadPix architecture specification (docs/figs/*.svg).

Four small renderers: timing diagrams (wave), state machines (fsm), flowcharts (flow) and block diagrams (blocks).
Run:  python tools/spec_figs.py docs/figs
"""
import math, os, sys
from xml.sax.saxutils import escape

OUT = sys.argv[1] if len(sys.argv) > 1 else "docs/figs"
os.makedirs(OUT, exist_ok=True)

INK, MUTED, LINE = "#16202B", "#55626F", "#C9D2DA"
BLUE, BLUE_S = "#2560C9", "#E3ECFA"
ORANGE, ORANGE_S = "#C25A1C", "#FBEEDD"
GREEN, GREEN_S = "#1D7A55", "#DDF2E8"
GRAY_S = "#EEF2F5"
FONT = "Segoe UI, Arial, sans-serif"


def head(w, h):
    return [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" font-family="{FONT}" font-size="12">',
            '<defs><marker id="ar" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto"><path d="M0,0 L8,4 L0,8 z" fill="#16202B"/></marker>'
            '<pattern id="hx" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><line x1="0" y1="0" x2="0" y2="6" stroke="#9AA6B2" stroke-width="2"/></pattern></defs>',
            f'<rect x="0" y="0" width="{w}" height="{h}" fill="#FFFFFF"/>']


def save(name, parts):
    parts.append("</svg>")
    open(os.path.join(OUT, name + ".svg"), "w", encoding="utf-8").write("\n".join(parts))


def T(x, y, s, anchor="middle", size=12, weight="400", fill=INK):
    return f'<text x="{x:.1f}" y="{y:.1f}" text-anchor="{anchor}" font-size="{size}" font-weight="{weight}" fill="{fill}">{escape(str(s))}</text>'


def multiline(x, y, lines, size=12, weight="400", fill=INK, lh=None):
    lh = lh or size * 1.25
    y0 = y - (len(lines) - 1) * lh / 2 + size * 0.35
    return "".join(T(x, y0 + i * lh, l, "middle", size, weight if i == 0 else "400", fill) for i, l in enumerate(lines))


STYLE = {"blue": (BLUE_S, BLUE), "orange": (ORANGE_S, ORANGE), "green": (GREEN_S, GREEN), "gray": (GRAY_S, INK),
         "white": ("#FFFFFF", BLUE), "ink": ("#FFFFFF", INK), "dash": ("#FFFFFF", BLUE)}


# ------------------------------------------------------------------ timing diagrams
def wave(name, sigs, ncyc, shade=(), labels=(), cw=56, lw=120, title_cycles=True):
    """sigs: (label, kind, data). kind 'clk' | 'bit' (string, '.'=repeat, 'x'=unknown) | 'bus' (list, None=repeat, 'x')
    | 'hclk' / 'hbit' (half-cycle resolution strings). shade: [(cycle, color, text)]. labels: [(cycle_float, row, text)]"""
    rh, top = 34, 34
    w, h = lw + ncyc * cw + 20, top + len(sigs) * rh + 22 + (16 if labels else 0)
    p = head(w, h)
    for c, col, txt in shade:
        p.append(f'<rect x="{lw + c * cw}" y="{top - 6}" width="{cw}" height="{len(sigs) * rh + 6}" fill="{col}" opacity="0.55"/>')
        if txt: p.append(T(lw + c * cw + cw / 2, top - 10, txt, size=10, fill=MUTED))
    for i in range(ncyc + 1):
        x = lw + i * cw
        p.append(f'<line x1="{x}" y1="{top - 4}" x2="{x}" y2="{top + len(sigs) * rh}" stroke="{LINE}" stroke-dasharray="2 3"/>')
        if title_cycles and i < ncyc and not shade: p.append(T(x + cw / 2, top - 10, f"T{i}", size=10, fill=MUTED))
    for r, (lab, kind, data) in enumerate(sigs):
        y0 = top + r * rh
        hi, lo = y0 + 7, y0 + 25
        p.append(T(lw - 10, y0 + 20, lab, "end", 12, "600"))
        if kind in ("clk", "hclk", "bit", "hbit"):
            if kind == "clk": data, step = "10" * ncyc, cw / 2
            elif kind == "hclk": step = cw / 2
            elif kind == "hbit": step = cw / 2
            else: step = cw
            prev, pts = None, []
            for k, ch in enumerate(data):
                if ch == ".": ch = prev
                x0, x1 = lw + k * step, lw + (k + 1) * step
                if ch == "x":
                    p.append(f'<rect x="{x0}" y="{hi}" width="{step}" height="{lo - hi}" fill="url(#hx)" opacity="0.6"/>')
                    prev = ch; continue
                yv = hi if ch == "1" else lo
                if pts and prev in ("0", "1") and prev != ch: pts.append((x0, hi if prev == "1" else lo))
                if prev == "x" or not pts: pts.append((x0, yv))
                pts.append((x0, yv)); pts.append((x1, yv)); prev = ch
            # split into a polyline (ignoring x gaps for simplicity)
            if pts: p.append('<polyline fill="none" stroke="%s" stroke-width="1.8" points="%s"/>' % (INK, " ".join(f"{a:.1f},{b:.1f}" for a, b in pts)))
        else:
            segs, cur, start = [], None, 0
            vals = []
            for k, v in enumerate(data):
                vals.append(vals[-1] if v is None and vals else v)
            for k, v in enumerate(vals + ["__end"]):
                if k == 0: cur, start = v, 0; continue
                if v != cur: segs.append((start, k, cur)); cur, start = v, k
            for a, b, v in segs:
                x0, x1, s = lw + a * cw, lw + b * cw, 5
                fill = "url(#hx)" if v == "x" else ("#FFFFFF" if v in ("", None) else BLUE_S)
                p.append(f'<polygon points="{x0},{(hi + lo) / 2} {x0 + s},{hi} {x1 - s},{hi} {x1},{(hi + lo) / 2} {x1 - s},{lo} {x0 + s},{lo}" fill="{fill}" stroke="{INK}" stroke-width="1.2"/>')
                if v not in ("x", "", None): p.append(T((x0 + x1) / 2, (hi + lo) / 2 + 4, v, size=11))
    for cf, row, txt in labels:
        p.append(T(lw + cf * cw, top + len(sigs) * rh + 16, txt, size=10.5, fill=ORANGE, weight="600"))
    save(name, p)


# ------------------------------------------------------------------ state machines
def fsm(name, w, h, states, edges, bw=124, bh=44):
    """states: id -> (x, y, lines, style); edges: (a, b, label, bend, label_t) bend = perpendicular offset; a == b -> self loop"""
    p = head(w, h)

    def border(cx, cy, tx, ty):
        dx, dy = tx - cx, ty - cy
        if dx == 0 and dy == 0: return cx, cy
        sx = (bw / 2) / abs(dx) if dx else 1e9
        sy = (bh / 2) / abs(dy) if dy else 1e9
        s = min(sx, sy)
        return cx + dx * s, cy + dy * s

    for e in edges:
        a, b, lab = e[0], e[1], e[2]
        bend = e[3] if len(e) > 3 else 0
        lt = e[4] if len(e) > 4 else 0.5
        ax, ay = states[a][0], states[a][1]
        if a == b:
            side = bend or "top"
            if side == "top":
                x0, y0 = ax - 22, ay - bh / 2
                p.append(f'<path d="M{x0},{y0} C{x0 - 10},{y0 - 46} {x0 + 54},{y0 - 46} {x0 + 44},{y0}" fill="none" stroke="{INK}" marker-end="url(#ar)"/>')
                p.append(T(ax, y0 - 40, lab, size=10.5, fill=MUTED))
            else:
                x0, y0 = ax - 22, ay + bh / 2
                p.append(f'<path d="M{x0},{y0} C{x0 - 10},{y0 + 46} {x0 + 54},{y0 + 46} {x0 + 44},{y0}" fill="none" stroke="{INK}" marker-end="url(#ar)"/>')
                p.append(T(ax, y0 + 46, lab, size=10.5, fill=MUTED))
            continue
        bx, by = states[b][0], states[b][1]
        mx, my = (ax + bx) / 2, (ay + by) / 2
        L = math.hypot(bx - ax, by - ay) or 1
        nx, ny = -(by - ay) / L, (bx - ax) / L
        cx, cy = mx + nx * bend * 2, my + ny * bend * 2
        sx, sy = border(ax, ay, cx, cy)
        ex, ey = border(bx, by, cx, cy)
        p.append(f'<path d="M{sx:.1f},{sy:.1f} Q{cx:.1f},{cy:.1f} {ex:.1f},{ey:.1f}" fill="none" stroke="{INK}" stroke-width="1.3" marker-end="url(#ar)"/>')
        t = lt
        lx = (1 - t) ** 2 * sx + 2 * (1 - t) * t * cx + t * t * ex
        ly = (1 - t) ** 2 * sy + 2 * (1 - t) * t * cy + t * t * ey
        if lab:
            lines = lab.split("\n")
            wbox = max(len(l) for l in lines) * 6.2 + 8
            hbox = 14 * len(lines) + 2
            p.append(f'<rect x="{lx - wbox / 2:.1f}" y="{ly - hbox / 2:.1f}" width="{wbox:.1f}" height="{hbox}" fill="#FFFFFF" opacity="0.92"/>')
            p.append(multiline(lx, ly, lines, size=10.5, fill=MUTED, lh=13))
    for sid, (x, y, lines, st) in states.items():
        fill, stroke = STYLE[st]
        p.append(f'<rect x="{x - bw / 2}" y="{y - bh / 2}" width="{bw}" height="{bh}" rx="{bh / 2}" fill="{fill}" stroke="{stroke}" stroke-width="1.6"/>')
        p.append(multiline(x, y, lines, size=12, weight="700"))
    save(name, p)


# ------------------------------------------------------------------ flowcharts
def flow(name, w, h, nodes, edges, nw=200, nh=44):
    """nodes: id -> (kind, x, y, lines[, w]) kind: term | sw | hw | dec | note
    edges: (a, b, label, from_side, to_side[, via_x or via_y])"""
    p = head(w, h)
    geo = {}
    for nid, n in nodes.items():
        kind, x, y, lines = n[:4]
        ww = n[4] if len(n) > 4 else nw
        hh = nh if kind != "dec" else nh + 18
        geo[nid] = (x, y, ww, hh, kind)

    def port(nid, side):
        x, y, ww, hh, k = geo[nid]
        return {"t": (x, y - hh / 2), "b": (x, y + hh / 2), "l": (x - ww / 2, y), "r": (x + ww / 2, y)}[side]

    for e in edges:
        a, b, lab, fs, ts = e[:5]
        sx, sy = port(a, fs); ex, ey = port(b, ts)
        pts = [(sx, sy)]
        if len(e) > 5:
            via = e[5]
            if fs in "lr": pts += [(via, sy), (via, ey)] if ts in "lr" else [(via, sy), (via, ey - 18), (ex, ey - 18)]
            else: pts += [(sx, via), (ex, via)]
        elif fs in "tb" and ts in "tb":
            if abs(sx - ex) > 1: my = (sy + ey) / 2; pts += [(sx, my), (ex, my)]
        elif fs in "lr" and ts in "tb":
            pts.append((ex, sy))
        elif fs in "tb" and ts in "lr":
            pts.append((sx, ey))
        elif fs in "lr" and ts in "lr":
            mx = (sx + ex) / 2; pts += [(mx, sy), (mx, ey)]
        pts.append((ex, ey))
        p.append('<polyline fill="none" stroke="%s" stroke-width="1.3" marker-end="url(#ar)" points="%s"/>' % (INK, " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)))
        if lab:
            lx, ly = pts[0][0], pts[0][1]
            dx = 8 if fs in "tbr" else -8
            anchor = "start" if fs != "l" else "end"
            p.append(T(lx + dx, ly + (14 if fs == "b" else -5), lab, anchor, 10.5, "600", ORANGE))
    for nid, n in nodes.items():
        kind, x, y, lines = n[:4]
        _, _, ww, hh, _ = geo[nid]
        if kind == "dec":
            p.append(f'<polygon points="{x},{y - hh / 2} {x + ww / 2},{y} {x},{y + hh / 2} {x - ww / 2},{y}" fill="{ORANGE_S}" stroke="{ORANGE}" stroke-width="1.5"/>')
        elif kind == "term":
            p.append(f'<rect x="{x - ww / 2}" y="{y - hh / 2}" width="{ww}" height="{hh}" rx="{hh / 2}" fill="{GRAY_S}" stroke="{INK}" stroke-width="1.5"/>')
        elif kind == "note":
            p.append(f'<rect x="{x - ww / 2}" y="{y - hh / 2}" width="{ww}" height="{hh}" rx="4" fill="#FFFFFF" stroke="{LINE}" stroke-dasharray="4 3"/>')
        else:
            fill, stroke = (BLUE_S, BLUE) if kind == "sw" else (GREEN_S, GREEN)
            p.append(f'<rect x="{x - ww / 2}" y="{y - hh / 2}" width="{ww}" height="{hh}" rx="4" fill="{fill}" stroke="{stroke}" stroke-width="1.5"/>')
        p.append(multiline(x, y, lines, size=11.5, weight="600" if kind != "note" else "400", lh=14))
    save(name, p)


# ------------------------------------------------------------------ block diagrams
def blocks(name, w, h, boxes, arrows, texts=()):
    """boxes: (x, y, w, h, lines, style[, dashed]); arrows: (points, label[, color, dashed]); texts: (x, y, s, anchor, size, color)"""
    p = head(w, h)
    for b in boxes:
        x, y, ww, hh, lines, st = b[:6]
        fill, stroke = STYLE[st]
        dash = ' stroke-dasharray="5 3"' if (len(b) > 6 and b[6]) or st == "dash" else ""
        p.append(f'<rect x="{x}" y="{y}" width="{ww}" height="{hh}" rx="5" fill="{fill}" stroke="{stroke}" stroke-width="1.5"{dash}/>')
        p.append(multiline(x + ww / 2, y + hh / 2, lines, size=11.5, weight="700", lh=14))
    for a in arrows:
        pts, lab = a[0], a[1]
        col = a[2] if len(a) > 2 else INK
        dash = ' stroke-dasharray="4 3"' if len(a) > 3 and a[3] else ""
        p.append(f'<polyline fill="none" stroke="{col}" stroke-width="1.4"{dash} marker-end="url(#ar)" points="' + " ".join(f"{x},{y}" for x, y in pts) + '"/>')
        if lab:
            (x0, y0), (x1, y1) = pts[0], pts[1]
            p.append(T((x0 + x1) / 2, (y0 + y1) / 2 - 6, lab, size=10.5, fill=MUTED))
    for t in texts:
        x, y, s = t[:3]
        anchor = t[3] if len(t) > 3 else "middle"; size = t[4] if len(t) > 4 else 11; col = t[5] if len(t) > 5 else MUTED
        p.append(T(x, y, s, anchor, size, fill=col))
    save(name, p)


# ================================================================== PROTOCOL FIGURES
# APB4
fsm("apb_fsm", 640, 250,
    {"IDLE": (90, 130, ["IDLE"], "gray"), "SETUP": (320, 130, ["SETUP", "PSEL=1, PENABLE=0"], "blue"),
     "ACCESS": (550, 130, ["ACCESS", "PSEL=1, PENABLE=1"], "green")},
    [("IDLE", "SETUP", "transfer", -14), ("SETUP", "ACCESS", "always", -14),
     ("ACCESS", "ACCESS", "PREADY=0 (wait)", "top"),
     ("ACCESS", "SETUP", "PREADY=1\n& next transfer", -16), ("ACCESS", "IDLE", "PREADY=1, no transfer", 48, 0.5),
     ("IDLE", "IDLE", "no transfer", "bottom")], bw=170)
wave("apb_write", [("PCLK", "clk", None), ("PADDR", "bus", ["x", "0x004", None, "x", None]),
                   ("PWRITE", "bit", "x11xx"), ("PSEL", "bit", "0110x"), ("PENABLE", "bit", "0010x"),
                   ("PWDATA", "bus", ["x", "data", None, "x", None]), ("PSTRB", "bus", ["x", "1111", None, "x", None]),
                   ("PREADY", "bit", "xx1xx"), ("PSLVERR", "bit", "xx0xx")], 5,
     shade=[(1, BLUE_S, "SETUP"), (2, GREEN_S, "ACCESS")], labels=[(2.5, 0, "register written at the end of ACCESS")])
wave("apb_read", [("PCLK", "clk", None), ("PADDR", "bus", ["x", "0x014", None, None, "x", None]),
                  ("PWRITE", "bit", "x000xx"), ("PSEL", "bit", "01110x"), ("PENABLE", "bit", "00110x"),
                  ("PREADY", "bit", "xx01xx"), ("PRDATA", "bus", ["x", None, None, "STATUS", "x", None]),
                  ("PSLVERR", "bit", "xxx0xx")], 6,
     shade=[(1, BLUE_S, "SETUP"), (2, ORANGE_S, "ACCESS+wait"), (3, GREEN_S, "ACCESS")], labels=[(3.5, 0, "PRDATA valid")])
wave("apb_err", [("PCLK", "clk", None), ("PADDR", "bus", ["x", "0x0F0", None, "x"]),
                 ("PSEL", "bit", "0110"), ("PENABLE", "bit", "0010"), ("PREADY", "bit", "xx1x"),
                 ("PSLVERR", "bit", "xx1x")], 4, shade=[(1, BLUE_S, "SETUP"), (2, ORANGE_S, "ACCESS")], labels=[(2.2, 0, "unmapped address → PSLVERR")], cw=64)

# AXI4-Stream
wave("axis_handshake", [("ACLK", "clk", None), ("TVALID", "bit", "0111110110"),
                        ("TREADY", "bit", "0011011111"), ("TDATA", "bus", ["x", "D0", None, "D1", "D2", None, "x", "D3", "D4", "x"])], 10,
     shade=[(2, GREEN_S, "xfer"), (3, GREEN_S, "xfer"), (5, GREEN_S, "xfer"), (7, GREEN_S, "xfer"), (8, GREEN_S, "xfer"),
            (1, ORANGE_S, "wait"), (4, ORANGE_S, "stall")])
wave("axis_frame", [("ACLK", "clk", None), ("TVALID", "bit", "011111110"), ("TREADY", "bit", "111111111"),
                    ("TDATA", "bus", ["x", "hdr 0-3", "hdr 4-7", "W2", "W3", "…", "Wn-1", "Wn", "x"]),
                    ("TUSER", "bit", "x1000000x"), ("TLAST", "bit", "x0000001x"),
                    ("TKEEP", "bus", ["x", "1111", None, None, None, None, None, "0011", "x"])], 9,
     labels=[(1.5, 0, "first beat"), (7.5, 0, "last beat: 2 valid bytes")])
blocks("axis_packing", 640, 130,
       [(40, 40, 140, 44, ["byte 3 / pixel 3", "tdata[31:24]"], "blue"), (180, 40, 140, 44, ["byte 2 / pixel 2", "tdata[23:16]"], "blue"),
        (320, 40, 140, 44, ["byte 1 / pixel 1", "tdata[15:8]"], "blue"), (460, 40, 140, 44, ["byte 0 / pixel 0", "tdata[7:0]"], "orange")],
       [], [(320, 25, "one 32-bit beat (first byte / pixel in the lowest lane)", "middle", 11.5, INK),
            (320, 110, "TKEEP[k] = 1 when byte lane k carries valid data (only the last compressed beat can be partial)")])

# Interrupt
wave("irq_wave", [("PCLK", "clk", None), ("event (DONE)", "bit", "00100000"), ("IRQ_EN.ENC_DONE", "bit", "11111111"),
                  ("IRQ_STATUS.ENC_DONE", "bit", "00011100"), ("irq", "bit", "00011100"),
                  ("APB write W1C", "bit", "00000100")], 8, lw=200,
     shade=[(3, ORANGE_S, "irq set"), (5, GREEN_S, "W1C")], labels=[(5.5, 0, "software writes 1: bit and irq cleared")])

# valid/ready pipeline + FIFO + ROM
blocks("vr_pipeline", 720, 170,
       [(30, 50, 150, 60, ["stage N-1"], "white"), (285, 50, 150, 60, ["stage N", "data + valid regs"], "white"), (540, 50, 150, 60, ["stage N+1"], "white")],
       [([(180, 70), (285, 70)], "valid, data →"), ([(435, 70), (540, 70)], "valid, data →"),
        ([(540, 95), (435, 95)], "← ready", ORANGE), ([(285, 95), (180, 95)], "← ready", ORANGE)],
       [(360, 140, "a stage loads new data when it is empty or its output is being accepted:  load = ce & (~valid_q | ready_out)"),
        (360, 158, "ready_out of a stage = ce & (~valid_q | ready_in)   — a stall propagates backwards in one cycle per stage")])
blocks("fifo", 640, 190,
       [(220, 40, 200, 110, ["memory", "64 × 32 bit"], "blue"), (40, 55, 130, 36, ["write side"], "ink"), (470, 55, 130, 36, ["read side"], "ink"),
        (40, 110, 130, 36, ["wr_ptr (6 bit)"], "gray"), (470, 110, 130, 36, ["rd_ptr (6 bit)"], "gray")],
       [([(170, 73), (220, 73)], "push, din"), ([(420, 73), (470, 73)], "dout, pop"),
        ([(170, 128), (220, 128)], ""), ([(420, 128), (470, 128)], "")],
       [(320, 25, "count = pushes − pops (7 bit):  full = (count == 64),  empty = (count == 0)", "middle", 11.5, INK),
        (320, 175, "push when ~full, pop when ~empty; one clock; depth FIFO_DEPTH = 64 (decision 6); ASYNC_AXI = 1: two clocks, §8.7.4")])
wave("rom_read", [("CLK", "clk", None), ("addr", "bus", ["a0", "a1", "a2", "a3", "x"]), ("data", "bus", ["x", "R[a0]", "R[a1]", "R[a2]", "R[a3]"])], 5,
     labels=[(1.5, 0, "1-cycle read latency")])

# CDC
blocks("cdc_2ff", 700, 170,
       [(30, 50, 110, 50, ["FF", "pclk"], "blue"), (250, 50, 110, 50, ["FF1", "cclk"], "orange"), (420, 50, 110, 50, ["FF2", "cclk"], "orange")],
       [([(140, 75), (250, 75)], "level"), ([(360, 75), (420, 75)], ""), ([(530, 75), (650, 75)], "synchronized")],
       [(195, 125, "clock-domain boundary"), (390, 152, "FF1 may go metastable; FF2 gives it a full cycle to settle"), (650, 60, "→ cclk logic", "end")])
blocks("cdc_toggle", 760, 170,
       [(20, 55, 120, 50, ["toggle FF", "pclk"], "blue"), (220, 55, 100, 50, ["FF1"], "orange"), (350, 55, 100, 50, ["FF2"], "orange"),
        (480, 55, 100, 50, ["FF3"], "orange"), (620, 55, 110, 50, ["XOR"], "green")],
       [([(140, 80), (220, 80)], "tog"), ([(320, 80), (350, 80)], ""), ([(450, 80), (480, 80)], ""),
        ([(580, 80), (620, 80)], ""), ([(400, 105), (400, 125), (675, 125), (675, 105)], ""), ([(730, 80), (755, 80)], "")],
       [(80, 40, "START pulse flips tog"), (450, 40, "cclk domain"), (675, 150, "pulse_out = FF2 ^ FF3 (one cclk cycle)")])
wave("cdc_toggle_wave", [("cclk", "clk", None), ("tog (from pclk)", "bit", "00111111"), ("FF1", "bit", "00011111"),
                         ("FF2", "bit", "00001111"), ("FF3", "bit", "00000111"), ("pulse_out", "bit", "00001000")], 8,
     labels=[(4.5, 0, "one-cycle START in cclk")])

# clock gating and throttle
blocks("icg", 640, 150,
       [(60, 45, 150, 60, ["latch", "transparent while CLK = 0"], "blue"), (330, 45, 120, 60, ["AND"], "green")],
       [([(20, 75), (60, 75)], "EN"), ([(210, 75), (330, 75)], "EN_latched"), ([(390, 20), (390, 45)], ""),
        ([(450, 75), (560, 75)], "GCLK")],
       [(390, 15, "CLK"), (320, 135, "the latch holds EN while CLK is high, so GCLK never glitches"), (600, 80, "→ engine", "middle")])
wave("icg_wave", [("CLK", "hclk", "1010101010101010"), ("EN", "hbit", "1111110000000111"), ("EN_latched", "hbit", "1111111000000011"),
                  ("GCLK", "hbit", "1010101000000010")], 8, labels=[(3.5, 0, "EN falls: clock stops after this cycle"), (7.2, 0, "on again")])
wave("throttle_wave", [("cclk", "clk", None), ("cnt (N=2)", "bus", ["0", "1", "2", "0", "1", "2", "0", "1", "2"]),
                       ("ce", "bit", "100100100"), ("s_axis_tready", "bit", "100100100"), ("pixel advances", "bit", "100100100")], 9,
     labels=[(4.5, 0, "engine runs at f_cclk / (N+1) = 1/3 speed, same clock")])

# ================================================================== COMPONENT FIGURES
blocks("apb_regs", 760, 260,
       [(20, 90, 120, 60, ["APB4", "slave FSM"], "ink"), (190, 30, 150, 50, ["address", "decode"], "blue"),
        (190, 105, 150, 50, ["write enable", "+ busy check"], "orange"), (190, 180, 150, 50, ["read mux"], "blue"),
        (400, 60, 170, 130, ["register bank", "CTRL, ENC_MODE,", "ENC_SIZE, CLK_DIV,", "IRQ_EN, IRQ_STATUS"], "white"),
        (620, 60, 120, 60, ["IRQ logic", "OR(STATUS & EN)"], "green"), (620, 150, 120, 50, ["to CDC", "→ cclk"], "gray")],
       [([(140, 110), (190, 55)], ""), ([(140, 120), (190, 130)], ""), ([(140, 140), (190, 205)], ""),
        ([(340, 130), (400, 130)], "wr"), ([(400, 170), (340, 205)], "rd"), ([(570, 90), (620, 90)], ""), ([(570, 175), (620, 175)], ""),
        ([(680, 60), (680, 30), (740, 30)], "")],
       [(740, 22, "irq", "end", 11, ORANGE), (265, 250, "status / counters / header fields from cclk (synchronized) feed the read mux")])
blocks("enc_predq", 780, 270,
       [(20, 40, 90, 44, ["x (pixel)"], "gray"), (170, 40, 110, 44, ["subtract", "r = x − p"], "blue"),
        (330, 30, 170, 64, ["quantize", "÷1 pass · ÷4 (|r|+1)>>2", "÷3 (|r|·171+256)>>9"], "orange"),
        (560, 40, 120, 44, ["q mod 256", "→ RLE"], "gray"), (330, 150, 170, 54, ["reconstruct", "x̂ = clip(p + q·s)"], "orange"),
        (170, 150, 110, 54, ["pred reg", "p ← x̂"], "blue"), (20, 150, 90, 54, ["mux", "0 / p"], "white")],
       [([(110, 62), (170, 62)], ""), ([(280, 62), (330, 62)], "r"), ([(500, 62), (560, 62)], "q"),
        ([(415, 94), (415, 150)], ""), ([(330, 177), (280, 177)], "x̂"), ([(170, 177), (110, 177)], ""),
        ([(65, 150), (65, 120), (225, 120), (225, 84)], "p")],
       [(390, 240, "one-cycle loop: subtract → quantize → reconstruct → pred reg (critical path 1)", "middle", 11.5, ORANGE),
        (65, 225, "p = 0 at first column", "middle", 10.5), (65, 239, "or predictor off", "middle", 10.5)])
flow("enc_rle", 720, 520,
     {"in": ("term", 330, 30, ["new symbol s (valid)"]), "first": ("dec", 330, 110, ["first pixel?"], 170),
      "same": ("dec", 330, 205, ["s == run_val", "and run_len < 256?"], 200),
      "inc": ("hw", 580, 205, ["run_len += 1"], 150), "emit": ("hw", 330, 300, ["emit (run_val, run_len)"], 220),
      "start": ("hw", 330, 375, ["run_val = s, run_len = 1"], 220), "last": ("dec", 580, 375, ["last pixel?"], 150),
      "flush": ("hw", 580, 470, ["emit final run, then done"], 200)},
     [("in", "first", "", "b", "t"), ("first", "start", "yes", "l", "l", 120), ("first", "same", "no", "b", "t"),
      ("same", "inc", "yes", "r", "l"), ("same", "emit", "no", "b", "t"), ("emit", "start", "", "b", "t"),
      ("inc", "last", "", "b", "t"), ("start", "last", "", "r", "l"), ("last", "flush", "yes", "b", "t")])
blocks("enc_pack", 780, 230,
       [(20, 30, 140, 50, ["header words", "QP·v2·W·H·mode"], "gray"), (20, 110, 140, 50, ["code bits", "≤ 30 bits / pair"], "gray"),
        (220, 60, 110, 70, ["mux", "header first"], "white"), (390, 40, 200, 110, ["accumulator", "acc[63:0], fill[6:0]", "acc |= bits << (64 − fill − n)"], "blue"),
        (650, 70, 110, 50, ["FIFO", "push word"], "green")],
       [([(160, 55), (220, 80)], ""), ([(160, 135), (220, 110)], ""), ([(330, 95), (390, 95)], ""),
        ([(590, 95), (650, 95)], "acc[63:32]")],
       [(490, 175, "when fill ≥ 32: push acc[63:32], shift acc left by 32, fill −= 32"),
        (490, 195, "at end of frame: pad with zeros to a byte, push last word with TKEEP, assert TLAST")])
fsm("enc_fsm", 900, 300,
    {"IDLE": (90, 90, ["IDLE"], "gray"), "HDR": (280, 90, ["HEADER", "2 words"], "blue"), "STR": (470, 90, ["STREAM"], "blue"),
     "FL": (660, 90, ["FLUSH", "pad + TLAST"], "blue"), "DONE": (820, 200, ["DONE", "IRQ"], "green"), "ERR": (470, 230, ["ERROR", "code + IRQ"], "orange")},
    [("IDLE", "HDR", "START\n& config ok", -10), ("HDR", "STR", "header sent", -10), ("STR", "FL", "last pixel\n(TLAST)", -10),
     ("FL", "DONE", "last word sent", -10), ("STR", "ERR", "size mismatch\nno SOF", 0, 0.45), ("IDLE", "ERR", "bad config", 20, 0.55),
     ("DONE", "IDLE", "next START /\nsoft reset", 60, 0.5), ("ERR", "IDLE", "soft reset", 0, 0.5), ("STR", "STR", "pixels (1 / clock)", "top")])
blocks("dec_bitread", 760, 210,
       [(20, 60, 130, 60, ["input FIFO", "32-bit words"], "green"), (210, 40, 230, 100, ["bit window", "win[63:0], avail[6:0]", "refill 32 bits when avail < 32"], "blue"),
        (500, 30, 230, 50, ["header parser", "first 8 bytes → W, H, mode"], "orange"), (500, 105, 230, 50, ["Huffman decoder", "top 15 bits"], "orange")],
       [([(150, 90), (210, 90)], "pop"), ([(440, 55), (500, 55)], ""), ([(440, 125), (500, 125)], ""),
        ([(615, 155), (615, 180), (325, 180), (325, 140)], "consume used bits")],
       [(325, 200, "window shifts left by the decoded code length each cycle")])
blocks("dec_huff", 800, 260,
       [(20, 90, 120, 60, ["top 15 bits", "of window"], "gray"), (190, 20, 180, 200, ["15 comparators", "code_l ≥ first[l]", "code_l < first[l]+count[l]", "for l = 1…15"], "blue"),
        (420, 90, 130, 60, ["priority", "encoder"], "orange"), (590, 30, 180, 50, ["index = base[l] +", "code_l − first[l]"], "white"),
        (590, 110, 180, 50, ["symbol ROM", "256 entries"], "orange"), (590, 190, 180, 44, ["used = l → window"], "gray")],
       [([(140, 120), (190, 120)], ""), ([(370, 120), (420, 120)], "match[15]"), ([(550, 110), (590, 60)], "l"),
        ([(680, 80), (680, 110)], ""), ([(550, 130), (590, 212)], "")],
       [(680, 175, "symbol → run value or length", "middle", 10.5), (400, 250, "one code word per cycle; tables alternate V (value) and C (length)  —  critical path 2")])
fsm("dec_fsm", 900, 300,
    {"IDLE": (90, 90, ["IDLE"], "gray"), "HDR": (280, 90, ["HEADER", "parse 8 bytes"], "blue"), "DV": (470, 90, ["DECODE", "value word"], "blue"),
     "DC": (660, 90, ["DECODE", "length word"], "blue"), "DONE": (820, 220, ["DONE", "IRQ"], "green"), "ERR": (470, 230, ["ERROR", "code + IRQ"], "orange")},
    [("IDLE", "HDR", "START", -10), ("HDR", "DV", "header ok", -10), ("DV", "DC", "value", -12), ("DC", "DV", "run < remaining", -12),
     ("DC", "DONE", "pixels = W×H", -10), ("HDR", "ERR", "bad magic /\nversion / mode", 0, 0.5), ("DV", "ERR", "bad code /\ntruncated", 0, 0.5),
     ("DONE", "IDLE", "next START", 60, 0.5), ("ERR", "IDLE", "soft reset", 0, 0.5)])
blocks("clk_ctrl", 760, 200,
       [(20, 30, 150, 50, ["ENC_EN (sync)"], "gray"), (20, 110, 150, 50, ["DEC_EN (sync)"], "gray"), (230, 30, 130, 50, ["clock gate", "encoder"], "green"),
        (230, 110, 130, 50, ["clock gate", "decoder"], "green"), (430, 70, 150, 60, ["throttle counter", "cnt == 0 → ce"], "blue"),
        (630, 30, 110, 50, ["encoder"], "white"), (630, 110, 110, 50, ["decoder"], "white")],
       [([(170, 55), (230, 55)], ""), ([(170, 135), (230, 135)], ""), ([(360, 55), (630, 55)], "gclk_enc"), ([(360, 135), (630, 135)], "gclk_dec"),
        ([(580, 100), (605, 100), (605, 70), (630, 70)], "ce"), ([(605, 100), (605, 150), (630, 150)], "")],
       [(505, 185, "CLK_DIV.N sets the counter limit; GATED status = NOT EN (synchronized back to pclk)")])

# ================================================================== FEATURE FLOWCHARTS
flow("feat_encode", 760, 640,
     {"s": ("term", 380, 30, ["encode a frame"]), "b": ("dec", 380, 105, ["STATUS.ENC_BUSY = 0?"], 210),
      "cfg": ("sw", 380, 190, ["write ENC_MODE, ENC_SIZE,", "IRQ_EN; set CTRL.ENC_EN"], 280),
      "dma": ("sw", 380, 260, ["start DMA: image → s_enc_axis,", "m_enc_axis → output buffer"], 280),
      "go": ("sw", 380, 330, ["write CTRL.ENC_START"], 280), "hw": ("hw", 380, 400, ["hardware: header, then 1 pixel/clock", "through quantize → DPCM → RLE → Huffman"], 320),
      "irq": ("dec", 380, 480, ["IRQ: ENC_DONE", "or ENC_ERR?"], 200), "ok": ("sw", 580, 560, ["read ENC_OUT_BYTES,", "clear IRQ_STATUS"], 230),
      "err": ("sw", 180, 560, ["read ENC_ERR_CODE,", "soft reset (ENC_SRST)"], 230), "w": ("note", 640, 105, ["wait / poll"], 110)},
     [("s", "b", "", "b", "t"), ("b", "cfg", "yes", "b", "t"), ("b", "w", "no", "r", "l"), ("cfg", "dma", "", "b", "t"), ("dma", "go", "", "b", "t"),
      ("go", "hw", "", "b", "t"), ("hw", "irq", "", "b", "t"), ("irq", "ok", "DONE", "r", "t"), ("irq", "err", "ERR", "l", "t")])
flow("feat_decode", 760, 560,
     {"s": ("term", 380, 30, ["decode a stream"]), "b": ("dec", 380, 105, ["STATUS.DEC_BUSY = 0?"], 210),
      "cfg": ("sw", 380, 190, ["write IRQ_EN; set CTRL.DEC_EN", "(no size or mode: read from header)"], 300),
      "dma": ("sw", 380, 260, ["start DMA: stream → s_dec_axis,", "m_dec_axis → image buffer"], 300),
      "go": ("sw", 380, 330, ["write CTRL.DEC_START"], 300), "hw": ("hw", 380, 400, ["hardware: parse header, check it,", "decode runs, rebuild pixels"], 300),
      "irq": ("dec", 380, 480, ["DEC_DONE or", "DEC_ERR?"], 200), "ok": ("sw", 610, 480, ["read DEC_SIZE, DEC_MODE"], 200),
      "err": ("sw", 150, 480, ["read DEC_ERR_CODE,", "DEC_SRST"], 200), "w": ("note", 640, 105, ["wait / poll"], 110)},
     [("s", "b", "", "b", "t"), ("b", "cfg", "yes", "b", "t"), ("b", "w", "no", "r", "l"), ("cfg", "dma", "", "b", "t"), ("dma", "go", "", "b", "t"),
      ("go", "hw", "", "b", "t"), ("hw", "irq", "", "b", "t"), ("irq", "ok", "DONE", "r", "l"), ("irq", "err", "ERR", "l", "r")])
flow("feat_mode", 720, 400,
     {"s": ("term", 360, 30, ["APB write to ENC_MODE /", "ENC_SIZE / CLK_DIV"], 260), "b": ("dec", 360, 120, ["engine busy?"], 180),
      "ign": ("hw", 160, 215, ["ignore the write,", "set STATUS.CFG_IGNORED"], 230), "irq": ("hw", 160, 300, ["IRQ if IRQ_EN.CFG_IGNORED"], 230),
      "wr": ("hw", 560, 215, ["update the register"], 200), "use": ("hw", 560, 300, ["value sampled at the", "next START"], 200)},
     [("s", "b", "", "b", "t"), ("b", "ign", "yes", "l", "t"), ("b", "wr", "no", "r", "t"), ("ign", "irq", "", "b", "t"), ("wr", "use", "", "b", "t")])
flow("feat_irq", 720, 440,
     {"s": ("term", 360, 30, ["event: DONE / ERR /", "CFG_IGNORED"], 230), "st": ("hw", 360, 110, ["set IRQ_STATUS bit", "(sticky)"], 230),
      "en": ("dec", 360, 195, ["IRQ_EN bit set?"], 190), "hi": ("hw", 560, 195, ["irq = 1"], 140), "isr": ("sw", 560, 285, ["ISR: read STATUS,", "IRQ_STATUS"], 200),
      "clr": ("sw", 560, 370, ["write 1 to clear", "→ irq = 0"], 200), "poll": ("sw", 160, 285, ["polling: read", "STATUS.DONE / ERR"], 200)},
     [("s", "st", "", "b", "t"), ("st", "en", "", "b", "t"), ("en", "hi", "yes", "r", "l"), ("en", "poll", "no", "l", "t"), ("hi", "isr", "", "b", "t"), ("isr", "clr", "", "b", "t")])
flow("feat_onoff", 720, 420,
     {"s": ("term", 360, 30, ["turn an engine off"]), "b": ("dec", 360, 110, ["engine busy?"], 180), "w": ("note", 580, 110, ["wait for DONE"], 140),
      "c": ("sw", 360, 200, ["clear CTRL.ENC_EN (or DEC_EN)"], 260), "g": ("hw", 360, 280, ["clock gate closes after", "the current cycle"], 260),
      "s2": ("hw", 360, 360, ["STATUS.GATED = 1; registers", "keep their values"], 260)},
     [("s", "b", "", "b", "t"), ("b", "w", "yes", "r", "l"), ("b", "c", "no", "b", "t"), ("c", "g", "", "b", "t"), ("g", "s2", "", "b", "t")])
flow("feat_freq", 720, 360,
     {"s": ("term", 360, 30, ["change speed"]), "b": ("dec", 360, 110, ["both engines idle?"], 200), "w": ("note", 590, 110, ["ignored + CFG_IGNORED"], 180),
      "c": ("sw", 360, 200, ["write CLK_DIV.N"], 220), "e": ("hw", 360, 285, ["engines advance on 1 of N+1 cycles;", "stream TREADY follows ce"], 300)},
     [("s", "b", "", "b", "t"), ("b", "w", "no", "r", "l"), ("b", "c", "yes", "b", "t"), ("c", "e", "", "b", "t")])
flow("feat_error", 760, 440,
     {"s": ("term", 380, 30, ["error detected"]), "st": ("hw", 380, 110, ["engine stops: ERROR state,", "TREADY = 0, no more output"], 280),
      "c": ("hw", 380, 195, ["STATUS.ERR = 1, ERR_CODE = n,", "IRQ_STATUS.ERR = 1 → irq"], 280),
      "r": ("sw", 380, 280, ["software reads the code"], 280), "rs": ("sw", 380, 360, ["soft reset the engine (SRST);", "flush the DMA; retry or report"], 280)},
     [("s", "st", "", "b", "t"), ("st", "c", "", "b", "t"), ("c", "r", "", "b", "t"), ("r", "rs", "", "b", "t")])
flow("feat_expand", 760, 420,
     {"s": ("term", 380, 30, ["encode finished (DONE)"]), "x": ("dec", 380, 115, ["STATUS.ENC_EXPANDED?"], 220),
      "ok": ("sw", 600, 205, ["keep the stream"], 180), "raw": ("sw", 380, 205, ["set ENC_MODE.STEP = raw"], 230),
      "re": ("sw", 380, 285, ["encode the same image again"], 230), "out": ("hw", 380, 365, ["stream = header + pixels", "(size W×H + 8)"], 230)},
     [("s", "x", "", "b", "t"), ("x", "ok", "no", "r", "t"), ("x", "raw", "yes", "b", "t"), ("raw", "re", "", "b", "t"), ("re", "out", "", "b", "t")])
print("figures written to", OUT)
