"""Hand-laid schematic of quadpix_top (docs/figs/schem_top.svg). Signal and instance names follow rtl/quadpix_top.sv.
Run from the project root: python tools/schematic_top.py"""
import os, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.argv = [sys.argv[0], tempfile.mkdtemp()]
import spec_figs as F
F.OUT = os.path.join(ROOT, "docs", "figs")
O, M = F.ORANGE, F.MUTED

boxes = [
    # clock-domain bands (drawn first)
    (150, 20, 580, 320, [""], "gray"), (750, 20, 820, 320, [""], "white"), (150, 420, 1420, 360, [""], "white"),
    # control path
    (180, 70, 240, 240, ["u_regs : quadpix_apb_regs", "APB4 slave · 13 registers", "START rules · CFG_IGNORED", "IRQ_STATUS · irq"], "blue"),
    (470, 70, 230, 240, ["u_cdc : quadpix_cdc", "toggle_sync ×4  (pulses →)", "sync_2ff ×2  (EN →)", "sync_2ff ×9  (status ←)", "toggle_sync ×4  (events ←)"], "orange"),
    (790, 70, 260, 150, ["u_clk : quadpix_clk_ctrl", "throttle → ce = ce_thr & EN", "clock gate (QPX_GATE_CLOCKS)", "soft reset · START hold"], "blue"),
    (1100, 70, 230, 100, ["u_rs_p / u_rs_a / u_rs_c", "reset_sync ×3", "prst_n · arst_n · crst_n"], "gray"),
    (1100, 200, 230, 80, ["u_rs_ea / u_rs_da", "reset_sync ×2", "engine reset → aclk side"], "gray"),
    # encoder row
    (180, 485, 170, 90, ["u_fifo_enc_in", "stream_fifo 64 × 38"], "green"),
    (450, 470, 520, 120, ["u_enc : quadpix_enc", "E0 unpack → E1 predq → E2 rle → E3 huff → E4/E5 pack", "enc_ctrl: IDLE · SETUP · RUN · DONE · ERROR"], "blue"),
    (1070, 485, 170, 90, ["u_fifo_enc_out", "stream_fifo 64 × 37"], "green"),
    # decoder row
    (180, 655, 170, 90, ["u_fifo_dec_in", "stream_fifo 64 × 37"], "green"),
    (450, 640, 520, 120, ["u_dec : quadpix_dec", "D0 bitread → D1 huff → D2 runexp → D3 invpq → D4 pack", "dec_ctrl: IDLE · HEADER · DECODE · DONE · ERROR"], "blue"),
    (1070, 655, 170, 90, ["u_fifo_dec_out", "stream_fifo 64 × 38"], "green"),
]
arrows = [
    ([(20, 120), (180, 120)], "APB4 in"), ([(180, 160), (20, 160)], "APB4 out"), ([(180, 280), (20, 280)], "irq", O),
    ([(420, 120), (470, 120)], ""), ([(470, 270), (420, 270)], ""),
    ([(700, 140), (790, 140)], ""),
    ([(20, 530), (180, 530)], "s_enc_axis"), ([(350, 530), (450, 530)], "ei_*"), ([(970, 530), (1070, 530)], "eo_*"), ([(1240, 530), (1560, 530)], "m_enc_axis"),
    ([(20, 700), (180, 700)], "s_dec_axis"), ([(350, 700), (450, 700)], "di_*"), ([(970, 700), (1070, 700)], "do_*"), ([(1240, 700), (1560, 700)], "m_dec_axis"),
    # control into the engines
    ([(920, 220), (920, 470)], "", M, True), ([(1010, 220), (1010, 625), (930, 625), (930, 640)], "", M, True),
    # configuration (quasi-static)
    ([(300, 310), (300, 400), (520, 400), (520, 470)], "", M, True),
    # status up
    ([(640, 470), (640, 310)], "", M, True), ([(500, 640), (500, 610), (420, 610), (420, 360), (600, 360), (600, 310)], "", M, True),
]
texts = [
    (160, 40, "pclk domain", "start", 13, F.BLUE), (760, 40, "core clock cclk (= aclk today)", "start", 13, F.BLUE),
    (160, 442, "aclk at the pins, cclk in the engines: the FIFOs bridge the two (ASYNC = 1 for three clocks)", "start", 12, F.BLUE),
    (930, 380, "clk, ce, rst_n, start", "start", 11, M), (310, 392, "cfg (quasi-static)", "start", 11, M),
    (650, 380, "busy, done, err", "start", 11, M),
    (745, 132, "c_*", "end", 10, M),
    (425, 110, "ctl_*", "start", 10, M), (425, 262, "st_*, ev_*", "start", 10, M),
    (20, 800, "APB4 in: paddr, psel, penable, pwrite, pwdata, pstrb, pprot · APB4 out: prdata, pready, pslverr · every stream port: tdata[31:0], tkeep, tvalid, tready, tlast (+ tuser on pixel ports)", "start", 11, M),
    (20, 818, "Engine reset (enc_rst_n / dec_rst_n) clears both sides of that engine's FIFOs; engine writes into a FIFO are gated with ce. Results res_* go straight to u_regs (stable while DONE or ERR).", "start", 11, M),
]
F.blocks("schem_top", 1580, 830, boxes, arrows, texts)
print("wrote docs/figs/schem_top.svg")
