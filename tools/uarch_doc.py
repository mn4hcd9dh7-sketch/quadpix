"""Builds docs/uarch_spec.html (QuadPix-UARCH-001 v0.2): figures, cycle traces from uarch_model.py, text.
Run from the project root:  python tools/uarch_doc.py   then print docs/uarch_spec.html to PDF. Do not edit the HTML by hand."""
import os, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
sys.argv = [sys.argv[0], tempfile.mkdtemp()]          # spec_figs draws its own figures on import: send those away
import spec_figs as F
import uarch_model as U
F.OUT = os.path.join(ROOT, "docs", "figs")

# ------------------------------------------------------------------ figures
Y = 60
F.blocks("ua_enc", 1000, 250,
  [(10, Y, 92, 64, ["input FIFO", "64 × 38"], "green"), (128, Y, 104, 64, ["E0 unpack", "beat reg, lane"], "blue"),
   (258, Y, 104, 64, ["E1 predq", "sym, p_reg"], "blue"), (388, Y, 104, 64, ["E2 rle", "run, pair reg"], "blue"),
   (518, Y, 104, 64, ["E3 huff", "4 ROMs"], "orange"), (648, Y, 92, 64, ["E4 concat", "bits[29:0], n"], "dash"),
   (766, Y, 104, 64, ["E5 pack", "acc[63:0], fill"], "dash"), (896, Y, 94, 64, ["output FIFO", "64 × 37"], "green"),
   (388, 180, 234, 44, ["enc_ctrl", "IDLE · SETUP · RUN · DONE · ERROR"], "gray", True)],
  [([(102, Y+24), (128, Y+24)], ""), ([(232, Y+24), (258, Y+24)], ""), ([(362, Y+24), (388, Y+24)], ""), ([(492, Y+24), (518, Y+24)], ""),
   ([(622, Y+24), (648, Y+24)], ""), ([(740, Y+24), (766, Y+24)], ""), ([(870, Y+24), (896, Y+24)], ""),
   ([(505, 180), (505, 152), (180, 152), (180, 126)], "", F.MUTED, True), ([(622, 202), (818, 202), (818, 126)], "", F.MUTED, True)],
  [(115, 46, "beat"), (245, 46, "px"), (375, 46, "sym"), (505, 46, "val, len"), (635, 46, "codes"), (753, 46, "bits"), (883, 46, "word"),
   (300, 168, "frame_start, W, npix, step, pred"), (730, 220, "header fields; done, out_bytes"), (500, 22, "solid = RTL written and tested · dashed = defined here, RTL still to write")])
F.blocks("ua_dec", 1000, 250,
  [(10, Y, 92, 64, ["input FIFO", "64 × 37"], "green"), (128, Y, 112, 64, ["D0 bitread", "win[63:0], avail"], "dash"),
   (272, Y, 112, 64, ["D1 huff", "phase, rem, pair"], "dash"), (410, Y, 104, 64, ["D2 runexp", "left, col, cnt"], "blue"),
   (540, Y, 104, 64, ["D3 invpq", "p_reg, px"], "blue"), (670, Y, 104, 64, ["D4 pack", "beat, lane"], "dash"),
   (896, Y, 94, 64, ["output FIFO", "64 × 38"], "green"), (388, 180, 234, 44, ["dec_ctrl", "IDLE · HEADER · DECODE · DONE · ERROR"], "gray", True)],
  [([(102, Y+24), (128, Y+24)], ""), ([(240, Y+18), (272, Y+18)], ""), ([(272, Y+48), (240, Y+48)], "", F.ORANGE), ([(384, Y+24), (410, Y+24)], ""),
   ([(514, Y+24), (540, Y+24)], ""), ([(644, Y+24), (670, Y+24)], ""), ([(774, Y+24), (896, Y+24)], ""),
   ([(184, 124), (184, 202), (388, 202)], "", F.MUTED, True), ([(505, 180), (505, 152), (328, 152), (328, 126)], "", F.MUTED, True)],
  [(115, 46, "word"), (256, 46, "peek[14:0]"), (256, 140, "take n bits", "middle", 11, F.ORANGE), (397, 46, "val, len"), (527, 46, "sym"), (657, 46, "px"), (835, 46, "beat"),
   (285, 218, "header: W, H, mode"), (418, 168, "go, npix, step, pred"), (500, 22, "solid = RTL written and tested · dashed = defined here, RTL still to write")])
F.blocks("ua_unpack", 860, 220,
  [(20, 50, 120, 60, ["input FIFO", "data, keep, last, user"], "green"), (200, 50, 150, 60, ["beat register", "b_valid, b_data,", "b_keep, b_last"], "blue"),
   (410, 50, 120, 60, ["byte mux", "b_data[8·lane +: 8]"], "white"), (590, 50, 120, 60, ["E1 predq"], "gray"),
   (410, 145, 120, 46, ["lane[1:0]"], "blue"), (590, 145, 150, 46, ["col[15:0], cnt[31:0]"], "blue"), (200, 145, 150, 46, ["checks", "SOF, TLAST position"], "orange")],
  [([(140, 80), (200, 80)], ""), ([(350, 80), (410, 80)], ""), ([(530, 80), (590, 80)], ""), ([(470, 145), (470, 110)], ""), ([(650, 145), (650, 110)], ""), ([(275, 110), (275, 145)], "")],
  [(560, 70, "px"), (720, 132, "first_col, last"), (380, 70, "32")])
F.blocks("ua_pack", 980, 270,
  [(20, 40, 130, 60, ["E3 output", "lenV codeV", "lenC codeC"], "orange"), (200, 40, 170, 60, ["E4 register", "bits = codeV << lenC | codeC", "n = lenV + lenC"], "blue"),
   (430, 40, 190, 60, ["barrel shifter", "bits << (64 − fill' − n)"], "white"), (680, 40, 130, 60, ["acc[63:0]", "fill[6:0]"], "blue"),
   (430, 170, 190, 60, ["header words", "hdr_cnt = 0, 1"], "gray"), (680, 170, 130, 60, ["word mux", "byte swap"], "white"), (870, 170, 94, 60, ["output FIFO"], "green")],
  [([(150, 70), (200, 70)], ""), ([(370, 70), (430, 70)], ""), ([(620, 70), (680, 70)], ""), ([(745, 100), (745, 170)], ""), ([(620, 200), (680, 200)], ""), ([(810, 200), (870, 200)], ""),
   ([(810, 70), (845, 70), (845, 18), (650, 18), (650, 60), (680, 60)], "", F.ORANGE)],
  [(748, 12, "acc << 32 when a word leaves", "middle", 11, F.ORANGE), (790, 140, "acc[63:32]"), (840, 190, "& ce", "middle", 11, F.ORANGE), (525, 122, "critical path 3: fill' → shifter → OR → acc")])
F.blocks("ua_predq", 880, 220,
  [(20, 60, 90, 56, ["x", "from E0"], "gray"), (160, 60, 110, 56, ["subtract", "r = x − p"], "white"), (320, 60, 190, 56, ["quantize", "s3: (|r|·171+256)>>9", "s4: (|r|+1)>>2"], "orange"),
   (560, 60, 130, 56, ["reconstruct", "clip(p + q·s)"], "white"), (740, 20, 120, 50, ["out_sym reg", "q mod 256"], "blue"), (740, 110, 120, 50, ["p_reg"], "blue"), (160, 160, 110, 44, ["mux 0 / p_reg"], "white")],
  [([(110, 88), (160, 88)], ""), ([(270, 88), (320, 88)], "r"), ([(510, 88), (560, 88)], "q"), ([(530, 88), (530, 40), (740, 40)], ""), ([(690, 100), (740, 130)], "x̂"),
   ([(800, 160), (800, 182), (270, 182)], "", F.ORANGE), ([(215, 160), (215, 116)], "p", F.ORANGE)],
  [(540, 200, "one-cycle loop = critical path 1; 0 is selected at first_col, predictor off, raw", "middle", 11, F.ORANGE)])
F.blocks("ua_bitread", 940, 270,
  [(20, 60, 110, 60, ["input FIFO"], "green"), (180, 60, 110, 60, ["byte swap", "first byte on top"], "white"), (340, 20, 170, 56, ["header registers", "8 bytes → W, H, mode"], "blue"),
   (340, 130, 170, 60, ["win[63:0]", "avail[6:0]"], "blue"), (570, 130, 170, 60, ["D1 length decode", "peek = win[63:49]"], "orange"), (570, 20, 170, 56, ["checks", "QP, version 2, mode, W, H"], "orange"), (800, 130, 120, 60, ["pair register", "val, len"], "blue")],
  [([(130, 90), (180, 90)], ""), ([(290, 80), (315, 80), (315, 48), (340, 48)], ""), ([(290, 100), (315, 100), (315, 160), (340, 160)], ""), ([(510, 160), (570, 160)], ""), ([(510, 48), (570, 48)], ""), ([(740, 160), (800, 160)], ""),
   ([(655, 190), (655, 230), (425, 230), (425, 190)], "", F.ORANGE)],
  [(540, 248, "win << n, avail − n, then refill: one-cycle loop = critical path 2", "middle", 11, F.ORANGE), (300, 135, "refill if", "end"), (300, 150, "avail ≤ 32", "end")])
F.blocks("ua_start", 980, 250,
  [(20, 30, 150, 56, ["apb_regs", "CTRL write-1 pulse"], "gray"), (230, 30, 130, 56, ["toggle_sync", "pclk → cclk"], "orange"), (420, 30, 150, 56, ["start_pend", "set even if ce = 0"], "blue"), (630, 30, 130, 56, ["SETUP", "npix = W · H"], "white"), (820, 30, 140, 56, ["frame_start", "one ce cycle"], "green"),
   (20, 150, 150, 56, ["DONE / ERR", "IRQ_STATUS bit"], "gray"), (230, 150, 130, 56, ["sync_2ff", "cclk → pclk"], "orange"), (420, 150, 150, 56, ["busy, done, err", "levels in enc/dec_ctrl"], "blue"), (820, 150, 140, 56, ["last word into", "the output FIFO"], "green")],
  [([(170, 58), (230, 58)], ""), ([(360, 58), (420, 58)], ""), ([(570, 58), (630, 58)], ""), ([(760, 58), (820, 58)], ""), ([(890, 86), (890, 150)], "frame"), ([(820, 178), (570, 178)], "done"), ([(420, 178), (360, 178)], ""), ([(230, 178), (170, 178)], "")])
F.fsm("ua_enc_fsm", 900, 300,
  {"IDLE": (90, 100, ["IDLE"], "gray"), "SET": (320, 100, ["SETUP", "npix, check W, H"], "blue"), "RUN": (560, 100, ["RUN", "busy = 1"], "blue"), "DONE": (815, 100, ["DONE", "done = 1"], "green"), "ERR": (560, 250, ["ERROR", "err = 1, code"], "orange")},
  [("IDLE", "SET", "start_pend", -12), ("SET", "RUN", "frame_start", -12), ("RUN", "DONE", "TLAST word into FIFO", -12), ("RUN", "ERR", "code 1, 2", 0, 0.5), ("SET", "ERR", "W or H = 0\n(code 3)", 0, 0.45),
   ("DONE", "SET", "start_pend", 62, 0.5)], bw=130)
F.fsm("ua_dec_fsm", 900, 300,
  {"IDLE": (90, 100, ["IDLE"], "gray"), "HDR": (320, 100, ["HEADER", "frame_start, 2 words"], "blue"), "RUN": (560, 100, ["DECODE", "go = 1, rem = npix"], "blue"), "DONE": (815, 100, ["DONE", "done = 1"], "green"), "ERR": (560, 250, ["ERROR", "first code wins"], "orange")},
  [("IDLE", "HDR", "start_pend", -12), ("HDR", "RUN", "hdr_valid", -12), ("RUN", "DONE", "TLAST beat into FIFO", -12), ("RUN", "ERR", "code 11–13", 0, 0.5), ("HDR", "ERR", "code 8–10, 13", 0, 0.45),
   ("DONE", "HDR", "start_pend", 62, 0.5)], bw=136)


# ------------------------------------------------------------------ cycle traces
def trace(name, enc=True):
    case = next(c for c in U.cases() if c[0] == name); n, w, h, s, p, nr, pix, stream, dec = case
    m = U.Enc(w, h, s, p) if enc else U.Dec(); ws = U.beats(pix, True) if enc else U.beats(stream); i = t = 0; rows = []
    f = lambda v: "·" if v is None else v
    while not m.done:
        if enc:
            st = [f"{(m.b[0] >> 8*m.lane) & 255}" if m.b else None, m.q and m.q[0], m.run and f"{m.run[0]} × {m.run[1]}", m.r and f"({m.r[0]}, {m.r[1]})",
                  m.c and f"{m.c[1]:0{m.c[0]}b} {m.c[3]:0{m.c[2]}b}", m.e4 and m.e4[1], m.fill]
        else:
            st = [len(m.h) if not m.go else None, m.avail, ("C" if m.c_phase else "V") if m.go and m.rem else None, m.rem if m.go else None, m.pair and f"({m.pair[0]}, {m.pair[1]})", m.left, m.x and m.x[0], m.d and m.d[0], m.n]
        r, o = m.step_clk(True, ws[i] if i < len(ws) else None, True)
        took = i < len(ws) and r; i += took
        rows.append([t, "beat" if took and enc else "word" if took else None] + st + [f"{o[0]:08x}" + (" L" if o[2] else "") if o else None]); t += 1
    hd = (["clk", "FIFO in", "E0 px", "E1 sym", "E2 run", "E2 pair", "E3 codes", "E4 bits", "E5 fill", "word out"] if enc else
          ["clk", "FIFO in", "hdr words", "avail", "phase", "rem", "D1 pair", "D2 left", "D2 sym", "D3 px", "D4 lanes", "beat out"])
    return "<table class='tr'><tr>" + "".join(f"<th>{x}</th>" for x in hd) + "</tr>" + "".join("<tr>" + "".join(f"<td>{f(x)}</td>" for x in r) + "</tr>" for r in rows) + "</table>"


body = open(os.path.join(HERE, "uarch_doc_body.html"), encoding="utf-8").read()
body = body.replace("{{ENC_TRACE}}", trace("ex6x2_s1_p0")).replace("{{DEC_TRACE}}", trace("ex6x2_s1_p0", False))
open(os.path.join(ROOT, "docs", "uarch_spec.html"), "w", encoding="utf-8").write(body)
print("wrote docs/uarch_spec.html")
