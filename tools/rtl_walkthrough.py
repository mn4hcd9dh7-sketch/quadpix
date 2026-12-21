"""QuadPix RTL walkthrough: one web page that explains every RTL module, with the real code.

Run from the project root:  python3 tools/rtl_walkthrough.py   ->  docs/rtl_walkthrough.html
The code excerpts are cut from rtl/ at build time (by marker text), so they always match the
repository; the script stops with an error if a marker is no longer found.
"""
import html, json, os, re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RTL = os.path.join(ROOT, "rtl")
OUT = os.path.join(ROOT, "docs", "rtl_walkthrough.html")


def src(path):
    return open(os.path.join(RTL, path), encoding="utf-8").read()


# ------------------------------------------------------------------ SystemVerilog highlighter
KW = set("""module endmodule input output logic wire assign always_ff always_comb always_latch posedge negedge
if else begin end case unique endcase default for genvar generate endgenerate parameter localparam
function endfunction automatic typedef enum package endpackage import initial int bit string signed
return break while repeat integer""".split())
TOK = re.compile(r"(//[^\n]*)|(\"(?:[^\"\\]|\\.)*\")|(`\w+)|(\d*'[sS]?[bodhBODH][0-9a-fA-F_xXzZ]+|\b\d+\b)|(\$\w+)|(\b[A-Za-z_]\w*\b)")


def hl(code):
    out, pos = [], 0
    for m in TOK.finditer(code):
        out.append(html.escape(code[pos:m.start()]))
        t = html.escape(m.group(0))
        if m.group(1):
            out.append(f'<i class="c">{t}</i>')
        elif m.group(2):
            out.append(f'<i class="s">{t}</i>')
        elif m.group(3) or m.group(5):
            out.append(f'<i class="d">{t}</i>')
        elif m.group(4):
            out.append(f'<i class="n">{t}</i>')
        elif m.group(6) in KW:
            out.append(f'<b class="k">{t}</b>')
        else:
            out.append(t)
        pos = m.end()
    out.append(html.escape(code[pos:]))
    return "".join(out)


def cut(path, marker, n):
    """n lines of rtl/<path> starting at the line that contains marker."""
    lines = src(path).split("\n")
    for i, ln in enumerate(lines):
        if marker in ln:
            seg = lines[i:i + n]
            ind = min((len(l) - len(l.lstrip()) for l in seg if l.strip()), default=0)
            return i + 1, "\n".join(l[ind:] for l in seg)
    raise SystemExit(f"marker not found in {path}: {marker!r}")


def snippet(path, marker, n, note):
    start, code = cut(path, marker, n)
    return (f'<figure class="snip"><figcaption><span>{html.escape(path)} · line {start}</span>'
            f'<button class="copy" type="button">Copy</button></figcaption>'
            f'<pre><code>{hl(code)}</code></pre><p class="note">{note}</p></figure>')


# ------------------------------------------------------------------ content
# Each module: id, file, group, title, role, then sections. Text is HTML (written here, not loaded).
MODS = []


def mod(id, path, group, title, role, *, inside, steps, why=None, snips=(), tested, ports=None):
    MODS.append(dict(id=id, path=path, group=group, title=title, role=role, inside=inside, steps=steps,
                     why=why or [], snips=snips, tested=tested, ports=ports or []))


# ---------------- package
mod("pkg", "quadpix_pkg.sv", "Shared", "quadpix_pkg", "Every constant and the one piece of arithmetic that the encoder and decoder must agree on.",
    inside=["Datapath sizes: 8-bit pixels, 32-bit stream words (4 pixels per beat), codes up to 15 bits, runs up to 256, FIFOs 64 deep, and <code>ASYNC_AXI</code> (1 = streams and core on separate clocks, the default; 0 = one clock).",
            "The stream header: magic bytes <code>'Q' 'P'</code> (0x51 0x50), version 2, 8 bytes long.",
            "<code>step_e</code>: the mode in 2 bits: 0 lossless, 1 step 3 (error ≤ 1), 2 step 4 (error ≤ 2), 3 raw (stored).",
            "The APB register map (13 registers, byte offsets 0x000 to 0x030), the bit positions inside CTRL, STATUS and IRQ, and the ID value 0x5150_0003.",
            "<code>err_e</code>: error codes 1–3 for the encoder, 8–13 for the decoder.",
            "Two functions, <code>quantize()</code> and <code>reconstruct()</code>, used by both E1 (encoder) and D3 (decoder). Because both sides call the same function, they cannot drift apart."],
    steps=["<b>quantize(r, step)</b> takes the prediction error r (−255…255) and returns q = round(r / step). It works on |r| and puts the sign back at the end.",
           "Step 3 has no division: round(a/3) = (a·171 + 256) ≫ 9. 171/512 is 0.334, close enough to 1/3 that the result is exact for every a from 0 to 255 (checked for all 511 values of r).",
           "Step 4: (a + 1) ≫ 2. A tie (a = 2, 6, 10 …) rounds toward zero. The first version used (a + 2) ≫ 2 and made flat areas flip +1/−1 forever, which broke every run.",
           "<b>reconstruct(p, q, step)</b> = clip(p + q·step, 0, 255): the pixel the decoder will rebuild. The encoder computes the same value to predict the next pixel (closed loop)."],
    why=["The functions assign to their own name instead of using <code>return</code>, and quantize() avoids size casts: Yosys (used for the schematics) could not read those forms. Behaviour is identical.",
         "Lossless mode does not use reconstruct() in the decoder: the stream carries only sym = r mod 256 (8 bits), and r from −255 to 255 does not fit in a signed byte. The decoder adds mod 256 instead, which undoes the wrap exactly (see dec_invpq)."],
    snips=[("quadpix_pkg.sv", "function automatic logic signed [8:0] quantize", 16,
            "<code>p3</code> is 18 bits so 255·171 + 256 = 43,861 fits. <code>mag[7:0]</code> is at most 255 (lossless), 85 (step 3) or 64 (step 4)."),
           ("quadpix_pkg.sv", "function automatic logic [7:0] reconstruct", 12,
            "12-bit signed sum, then clip. Step 4 multiplies by shifting left by 2.")],
    tested="tb_pkg_arith dumps all 12,288 (p, q, step) combinations; a Python script compares them with the MATLAB rule. The 56-case encoder and decoder tests then use it on real images.")

# ---------------- top
mod("top", "quadpix_top.sv", "Top level", "quadpix_top", "The chip: ports, clocks and resets, the control path, four stream FIFOs and the two engines.",
    ports=[("APB4 slave (pclk)", "paddr[11:0], psel, penable, pwrite, pwdata, pstrb, pprot → prdata, pready, pslverr, irq"),
           ("s_enc_axis (aclk)", "pixels in: tdata[31:0], tkeep, tvalid/tready, tlast, tuser (start of frame)"),
           ("m_enc_axis (aclk)", "compressed bytes out: tdata, tkeep, tvalid/tready, tlast"),
           ("s_dec_axis (aclk)", "compressed bytes in"),
           ("m_dec_axis (aclk)", "pixels out, with tuser on the first beat"),
           ("Clocks, test", "pclk, presetn, aclk, aresetn, cclk, test_en (scan; tie to 0)")],
    inside=["<b>Three clocks</b>: pclk for APB and the registers, aclk for the four stream ports, cclk for the core (control and both engines). aresetn resets both aclk and cclk logic; there is no third reset pin.",
            "<b>Reset synchronizers</b> <code>u_rs_p/a/c</code>: one per clock, so every flop leaves reset on its own clock edge.",
            "<b>u_regs</b> (APB register file), <b>u_cdc</b> (all pclk ↔ core crossings), <b>u_clk</b> (on/off, throttle, soft resets).",
            "<b>Four stream FIFOs</b>, 64 entries. Each entry holds a whole beat: {tuser, tlast, tkeep, tdata}, 38 bits on pixel ports, 37 on byte ports (no tuser).",
            "<b>u_enc</b> and <b>u_dec</b>, each with its own clock, clock enable and reset from u_clk."],
    steps=["Software writes the mode and size over APB, then START. u_regs sends a one-cycle pulse; u_cdc carries it to the core clock; u_clk delivers it to the engine.",
           "A DMA pushes beats into <code>s_enc_axis</code>; the input FIFO holds them until the engine takes them (only on clocks where its ce = 1).",
           "The engine writes compressed words into its output FIFO; the DMA reads them from <code>m_enc_axis</code>.",
           "When the frame ends, the engine raises DONE. u_cdc turns the rising edge into an event in pclk; u_regs sets IRQ_STATUS and, if enabled, irq."],
    why=["<b>The FIFOs are the only place where data crosses between aclk and cclk</b> (<code>ASYNC = 1</code>: Gray pointers through 2-FF synchronizers). The first RTL had cclk = aclk; going to three clocks was only a new port and a parameter, because the core never used aclk by name. <code>ASYNC = 0</code> still builds, with cclk tied to aclk.",
         "<b>An engine reset clears both sides of both of its FIFOs</b> (u_rs_ea / u_rs_da bring the engine reset to the aclk side: asserted at once, released on aclk two edges later, so the side that wakes first sees the other pointer still at 0). Before this fix a soft reset left old pixels in the input FIFO (RTL problem R2/R3).",
         "The FIFO nets are declared <code>wire</code>, not <code>logic</code>, only so that a testbench can <code>force</code> them (Icarus refuses to force a variable that a port drives)."],
    snips=[("quadpix_top.sv", "logic prst_n, arst_n, crst_n;", 4, "One reset pin per side, one reset_sync per clock: each releases its reset two edges after the pin, on its own clock."),
           ("quadpix_top.sv", "stream_fifo #(.WIDTH(38), .DEPTH(FIFO_DEPTH), .ASYNC(ASYNC)) u_fifo_enc_in", 5,
            "Write side on aclk (the port), read side on cclk (the engine): this is the clock crossing. Both sides are reset by the encoder reset.")],
    tested="tb_top_smoke (APB access), tb_ctrl (control path, 3 builds, one with a separate 161 MHz core clock), tb_top_enc (56 images encoded through the chip, aclk 135 MHz, cclk 200 MHz), tb_top_dec (56 decodes and 56 encode→decode loopbacks with both engines running, at aclk 50 MHz and at 263 MHz against cclk 200 MHz).")

# ---------------- control
mod("regs", "ctrl/quadpix_apb_regs.sv", "Control path", "quadpix_apb_regs", "The APB4 slave: 13 registers, the rules for START and settings, status and the interrupt. Runs on pclk.",
    inside=["Writable: CTRL (EN bits + START/SRST pulses), ENC_MODE, ENC_SIZE, CLK_DIV, IRQ_EN, IRQ_STATUS (write 1 to clear).",
            "Read-only: ID, STATUS, ENC_OUT_BYTES, DEC_SIZE, DEC_MODE, ENC_CYCLES, DEC_CYCLES.",
            "<code>enc_start_pend</code> / <code>dec_start_pend</code>: a START was accepted but the engine has not shown BUSY yet.",
            "<code>cfg_ignored</code>: a setting or START was refused (sticky until the next accepted START or a W1C)."],
    steps=["<b>Zero wait states</b>: PREADY is always 1; a write takes effect in the ACCESS cycle (psel & penable).",
           "<b>PSLVERR</b> for an unmapped address, a misaligned address (paddr[1:0] ≠ 0), or a write to a read-only register.",
           "<b>PSTRB</b> is honoured byte by byte through the small <code>strb()</code> function.",
           "<b>START is accepted</b> only if, after this write, the engine is enabled, not busy (lock), not in ERROR, and the same write does not also request SRST. A refused START sets CFG_IGNORED and its interrupt bit.",
           "<b>Settings while busy are refused</b>: ENC_MODE/ENC_SIZE while the encoder is locked, CLK_DIV while either engine is locked.",
           "<b>STATUS</b>: BUSY = lock (so software sees BUSY the moment START is accepted); DONE is hidden while locked, so software never reads the previous frame's DONE; error codes only while ERR is set.",
           "<b>IRQ_STATUS</b> bits are set by DONE/ERR <i>events</i> (pulses from u_cdc) and cleared by writing 1. <code>irq</code> = OR of (IRQ_STATUS & IRQ_EN), registered."],
    why=["The events matter: a 1×1 image can finish so fast that the synchronized DONE level never looks like a new edge in pclk. Pulses carried by toggle_sync cannot be missed (RTL problem R7).",
         "The pending START (R4): between the write and BUSY arriving through two synchronizers, software could otherwise see 'not busy, done' from the old frame.",
         "res_* inputs (byte count, cycles, decoded size) cross clocks without synchronizers on purpose: they are stable whenever software is allowed to read them (DONE or ERR set)."],
    snips=[("ctrl/quadpix_apb_regs.sv", "wire en_enc_nx", 6,
            "<code>enc_go</code> is the whole START rule in one line. <code>bad_start</code> catches a START bit that was written but not accepted."),
           ("ctrl/quadpix_apb_regs.sv", "status[ST_ENC_BUSY]", 3, "BUSY and DONE as software sees them.")],
    tested="tb_top_smoke (reset values, PSTRB, PSLVERR); tb_ctrl T1–T9 (START refused when off, busy or in ERROR; tiny frames still interrupt; START right after SRST). tb_ctrl fails 14 checks on the code before these fixes.")

mod("cdc", "ctrl/quadpix_cdc.sv", "Control path", "quadpix_cdc", "Every signal that crosses between pclk and the core clock, in one file.",
    inside=["4 × toggle_sync, pclk → core: ENC/DEC START and SRST pulses.",
            "2 × sync_2ff, pclk → core: ENC_EN and DEC_EN levels.",
            "9 × sync_2ff, core → pclk: BUSY, DONE, ERR, GATED of each engine, and EXPANDED.",
            "4 × toggle_sync, core → pclk: the events 'done rose' and 'err rose' for each engine."],
    steps=["Pulses use toggle_sync (a pulse would be lost by a plain 2-FF if it is shorter than the destination period).",
           "Levels use sync_2ff.",
           "For the events, a register <code>lv_q</code> delays the four status bits by one core clock; <code>rise = lv & ~lv_q</code> is a one-clock pulse at each rising edge, which a toggle_sync then carries to pclk."],
    why=["MODE, SIZE and CLK_DIV are not synchronized: they are 'quasi-static'. The register file refuses changes while the engine is busy, and the engine samples them only at START, long after they settled."],
    snips=[("ctrl/quadpix_cdc.sv", "logic [3:0] lv_q;", 11, "Edge detect in the core clock, then one toggle_sync per event.")],
    tested="tb_ctrl in three builds: pclk 71 MHz with sync FIFOs, pclk 10 MHz with async FIFOs, and pclk 167 MHz with real clock gates.")

mod("clk", "ctrl/quadpix_clk_ctrl.sv", "Control path", "quadpix_clk_ctrl", "Turns the engines on and off, slows them down, resets them, and hands over START. Core clock.",
    inside=["<code>cnt</code>: throttle counter 0…CLK_DIV.", "<code>enc_srst_q / dec_srst_q</code>: the soft-reset pulses, registered.",
            "Two reset_sync for the engine resets.", "<code>enc_hold / dec_hold</code>: a START that arrived during a reset."],
    steps=["<b>Throttle</b>: <code>ce_thr</code> = 1 on one clock out of CLK_DIV + 1. Every engine register advances only when its ce is 1.",
           "<b>On/off</b>: <code>enc_ce = ce_thr & enc_en</code>. With <code>`define QPX_GATE_CLOCKS</code> a clock_gate also stops the engine clock (saves power on an ASIC); without it, the clock runs and ce does the job.",
           "<b>Soft reset</b>: the SRST pulse is registered (a glitch-free source), ANDed with the chip reset and fed to a reset_sync: the engine reset goes low at once and is released two clocks later.",
           "<b>START hand-over</b>: if START arrives while the engine is still in reset, <code>hold</code> keeps it and <code>enc_start</code> fires on the first clock after the release."],
    why=["ce is used in <i>every</i> build, even with gated clocks. The FIFOs run on the ungated clock; if only the clock were gated, a FIFO could keep pushing words to an engine that is off (R1, R8).",
         "The reset_sync runs on the ungated clock, so a soft reset completes even while the engine is switched off.",
         "Without the hold, 'SRST then START' in two quick writes lost the START (R4)."],
    snips=[("ctrl/quadpix_clk_ctrl.sv", "logic [3:0] cnt;", 11, "The whole throttle and on/off logic."),
           ("ctrl/quadpix_clk_ctrl.sv", "logic enc_hold, dec_hold;", 9, "START is held while the engine reset is low and released with it.")],
    tested="tb_ctrl: throttled FIFO writes (no word written twice), FIFOs drain with the engine off, START right after SRST, gated-clock build.")

# ---------------- common
mod("sync", "common/sync_2ff.sv", "Building blocks", "sync_2ff", "Two flip-flops in series: brings a slow single-bit level safely into another clock.",
    inside=["<code>meta</code> (may go metastable) and <code>sync</code> (has a full clock to settle)."],
    steps=["Every destination clock: sync ← meta ← d. The output is d, two clocks late."],
    why=["Only for single-bit levels that stay put for several destination clocks. Never for pulses, never bit by bit for a multi-bit value (the bits could arrive in different clocks).",
         "<code>(* ASYNC_REG = \"TRUE\" *)</code> tells FPGA tools to keep the two flops together."],
    snips=[("common/sync_2ff.sv", "(* ASYNC_REG", 7, "")],
    tested="Indirectly by every top-level test; tb_ctrl runs it at three clock ratios.")

mod("tgl", "common/toggle_sync.sv", "Building blocks", "toggle_sync", "Carries a one-clock pulse into another clock domain without losing it.",
    inside=["<code>tgl</code> in the source clock, a sync_2ff, and <code>tgl_d</code> in the destination clock."],
    steps=["Each source pulse flips <code>tgl</code>. A flip is a level change, which a sync_2ff can carry.",
           "In the destination, <code>dst_pulse = tgl_s ^ tgl_d</code>: one clock high after every flip."],
    why=["Pulses must be at least ~3 destination clocks apart; START, SRST and DONE events are at most one per frame."],
    snips=[("common/toggle_sync.sv", "logic tgl;", 13, "")],
    tested="tb_ctrl (START/SRST/events at 10, 71 and 167 MHz pclk against a 200 MHz core).")

mod("rst", "common/reset_sync.sv", "Building blocks", "reset_sync", "Reset that starts at once and ends on a clock edge.",
    inside=["Two flops, both reset asynchronously by the input."],
    steps=["Input low → output low immediately (no clock needed).", "Input high → ones shift in; the output goes high on the second clock edge."],
    why=["A reset released at a random moment could reach some flops just before a clock edge and others just after; then the design starts in a state that never existed. One reset_sync per clock prevents that."],
    snips=[("common/reset_sync.sv", "(* ASYNC_REG", 7, "")],
    tested="Every test starts from reset through it; tb_ctrl exercises soft resets mid-frame.")

mod("cg", "common/clock_gate.sv", "Building blocks", "clock_gate", "Stops a clock without glitches (latch + AND).",
    inside=["<code>en_lat</code>: a latch, transparent while the clock is low."],
    steps=["While clk is low the latch follows <code>en | test_en</code>; while clk is high it holds.", "gclk = clk & en_lat: the enable can only change while clk is low, so gclk never gets a short pulse."],
    why=["Wrapped in its own module so the ASIC library's integrated clock-gating cell (ICG) can replace it in one place; on an FPGA it becomes a plain wire and ce does the gating.",
         "<code>QPX_ASIC_ICG</code> is a placeholder that stops simulation on purpose until the cell name from the PDK is filled in."],
    snips=[("common/clock_gate.sv", "`ifdef QPX_FPGA", 11, "")],
    tested="tb_ctrl, build with -DQPX_GATE_CLOCKS.")

mod("fifo", "common/stream_fifo.sv", "Building blocks", "stream_fifo", "FIFO with valid/ready on both sides; one sits at every stream port. In the chip it runs with two clocks (aclk ↔ cclk): it is the AXI ↔ core crossing.",
    inside=["<code>mem</code>: DEPTH × WIDTH entries.",
            "ASYNC = 0: write and read addresses, <code>count</code>, and <code>live</code> (0 during reset).",
            "ASYNC = 1: binary and Gray pointers on each side with one extra wrap bit, the other side's Gray pointer through sync_2ff, and registered <code>full_r</code> / <code>empty_r</code>."],
    steps=["<b>One clock</b>: push = wr_valid & wr_ready, pop = rd_valid & rd_ready; count goes up and down; wr_ready = live & not full; rd_valid = count ≠ 0. First-word fall-through: rd_data is valid whenever rd_valid is 1.",
           "<b>Two clocks</b>: each side counts in binary, converts to Gray (b ^ b≫1), and sends the Gray pointer across through 2-FF synchronizers. Gray code changes one bit per step, so a pointer that is caught mid-change is either the old or the new value, never garbage.",
           "Empty: the next read pointer equals the synchronized write pointer. Full: the next write pointer equals the synchronized read pointer with its two top bits inverted (it has lapped the buffer once)."],
    why=["Both modes refuse writes during reset (<code>live</code> = 0, or <code>full_r</code> = 1 in reset): a beat offered during a soft reset is never 'accepted' and then lost.",
         "The two-clock flags are pessimistic: full or empty can stay set a few clocks too long (the pointer is late), never too short. Safe, slightly slower."],
    snips=[("common/stream_fifo.sv", "logic          live;", 14, "One-clock mode."),
           ("common/stream_fifo.sv", "full_r <= (wgray_n ==", 1, "The classic Cummings full test.")],
    tested="tb_stream_fifo: 4 × 4,000 random words, one clock and two clocks at three clock ratios; order and count checked.")

mod("rom", "mem/huff_rom.sv", "Building blocks", "huff_rom", "One Huffman table: 256 words, read with one clock of latency.",
    inside=["<code>rom[256]</code> of 24 bits, loaded from <code>matlab/accel/rom_*.hex</code>; <code>q</code>, the output register."],
    steps=["Each word: bits 19:16 = code length (1…15), bits 14:0 = the code, right-aligned.", "<code>en = 1</code> loads a new address; <code>en = 0</code> holds the output, which is exactly what a stalled pipeline stage needs."],
    why=["Synchronous read maps to block RAM on an FPGA or a ROM macro on an ASIC.",
         "Two ways to load the file: Icarus cannot join string parameters at compile time, Yosys can; the <code>`ifdef YOSYS</code> picks the right one."],
    snips=[("mem/huff_rom.sv", "logic [23:0] q;", 5, "")],
    tested="tb_enc_front: the code bytes of 56 cases equal MATLAB's.")

# ---------------- encoder
mod("enc", "enc/quadpix_enc.sv", "Encoder", "quadpix_enc", "The encoder engine: wires E0 → E1 → E2 → E3 → E4/E5 and enc_ctrl.",
    inside=["No logic of its own except one line: <code>m_valid = pk_valid & ce</code>."],
    steps=["enc_ctrl latches the settings at START and sends <code>frame_start</code>.",
           "E0 turns beats into pixels; E1 predicts and quantizes; E2 makes runs; E3 looks up codes; E4/E5 pack bits into words with a header.",
           "Each arrow is a valid/ready handshake, so a slow output stalls the whole pipe and nothing is lost."],
    why=["Why gate m_valid with ce: inside the engine ce is in every ready, but the FIFO is outside and takes a word on every clock where valid & ready. With the throttle on, the same word was written several times (20 words became 60: R1)."],
    snips=[("enc/quadpix_enc.sv", "wire pk_valid;", 2, "")],
    tested="tb_quadpix_enc (engine alone) and tb_top_enc (through the chip).")

mod("ectrl", "enc/enc_ctrl.sv", "Encoder", "enc_ctrl", "The encoder's state machine: IDLE → SETUP → RUN → DONE or ERROR.",
    inside=["<code>st</code>; the latched settings step_q, pred_q, width_q, height_q; <code>npix_q</code> = W·H; <code>err_code</code>; <code>cycles</code>."],
    steps=["IDLE/DONE + start: latch the settings, clear the code and the counter → SETUP.",
           "SETUP: npix = W·H. If W or H is 0 → ERROR (code 3). Otherwise send <code>frame_start</code> → RUN.",
           "RUN: no start-of-frame on the first beat → ERROR (2); wrong size → ERROR (1); the packer's done → DONE.",
           "ERROR stays until the engine reset; START is ignored there.",
           "<code>cycles</code> counts clocks with ce = 1 while busy."],
    why=["The FSM runs on every clock, not only when ce = 1, so the one-clock start pulse cannot fall between enabled clocks.",
         "ERROR is left only by reset because the pipeline still holds part of the bad frame (R9)."],
    snips=[("enc/enc_ctrl.sv", "unique case (st)", 22, "")],
    tested="tb_quadpix_enc: error codes 1–4, START in ERROR ignored, recovery after reset.")

mod("unpack", "enc/enc_unpack.sv", "Encoder", "enc_unpack (E0)", "32-bit beats in, one pixel per clock out; counts position; checks TUSER, TLAST and TKEEP.",
    inside=["The current beat (b_valid, b_data, b_keep, b_last) and <code>lane</code> (which byte is next).",
            "<code>col</code> (column), <code>cnt</code> (pixels sent), <code>active</code>, <code>first</code>, <code>stop</code>, <code>took_last</code>."],
    steps=["out_px = byte <code>lane</code> of the beat; byte 0 first.",
           "<code>lane_last</code>: lane 3, or the next byte is not kept (TKEEP). After the last lane the next beat is loaded in the same clock, so there is no bubble between beats.",
           "out_first_col = (col == 0) tells E1 to restart the prediction; out_last = (cnt == npix − 1).",
           "Errors: the first beat without TUSER (code 2; the beat is not used); a pixel where 'last of the beat stream' and 'last pixel' disagree (code 1: TLAST too early, too late, or extra bytes). Both stop E0 until the next frame."],
    snips=[("enc/enc_unpack.sv", "wire lane_last", 6, "The whole handshake. <code>took_last</code> stops E0 from reading beats of the next frame.")],
    tested="tb_quadpix_enc and tb_top_enc (partial last beats in the 56 cases; damaged frames for codes 1 and 2). Ignoring TKEEP on purpose gives 189 errors.")

mod("predq", "enc/enc_predq.sv", "Encoder", "enc_predq (E1)", "Closed-loop prediction and quantization: the first critical timing path.",
    inside=["<code>p_reg</code>: the previous rebuilt pixel x̂. Output register: sym, x̂, last."],
    steps=["p = previous x̂, or 0 at a row start, with the predictor off, or in raw mode.",
           "r = x − p (10 bits signed); q = quantize(r, step); x̂ = reconstruct(p, q, step).",
           "Output sym = q mod 256 (what the next stages code); p_reg ← x̂."],
    why=["The encoder predicts from x̂, not x: that is the value the decoder has, so both sides stay in step and the error never grows along a row.",
         "This loop (p_reg → subtract → ×171 → shift → multiply back → add → clip → p_reg) must finish in one clock and cannot be pipelined: the next pixel needs this x̂.",
         "Continuous assigns instead of always_comb: Icarus re-triggered an always_comb that reads and writes the same variable and hung."],
    snips=[("enc/enc_predq.sv", "wire [7:0]        p  =", 4, "The datapath of critical path 1.")],
    tested="tb_enc_front: x̂, run counts and payload bytes equal MATLAB in 56 cases.")

mod("rle", "enc/enc_rle.sv", "Encoder", "enc_rle (E2)", "Turns symbols into (value, length) pairs, runs of 1 to 256.",
    inside=["<code>run_val</code>, <code>run_len</code>, <code>have_run</code>, <code>flush_pend</code>; the output pair."],
    steps=["Same symbol and length < 256: length + 1.",
           "Different symbol, or length 256: send the old pair, start a new run.",
           "Last pixel: send what is open. If the last pixel differs from the run, two pairs are due: the old one now and, one clock later (<code>flush_pend</code>), the one-pixel run; the input waits meanwhile.",
           "Raw mode: every symbol is its own pair of length 1."],
    why=["Runs continue across row ends: only the prediction restarts per row, the run counter does not care."],
    snips=[("enc/enc_rle.sv", "end else if (in_sym == run_val", 12, "")],
    tested="tb_enc_front: run counts equal MATLAB's in all 56 cases.")

mod("huff", "enc/enc_huff.sv", "Encoder", "enc_huff (E3)", "Looks up the code words of a pair in four ROMs.",
    inside=["4 × huff_rom: value and length tables, for predictor off and on. <code>val_q</code>, <code>raw_q</code>."],
    steps=["All four ROMs read every accepted pair (value address = value, length address = length − 1).",
           "<code>pred</code> picks the set. Raw mode sends the byte itself as an 8-bit code and no length code."],
    why=["The ROM's output register is this stage's pipeline register, so a stall holds it with en = 0 and no extra register is needed."],
    snips=[("enc/enc_huff.sv", "always_comb begin", 14, "")],
    tested="tb_enc_front: payload bytes equal MATLAB in 56 cases.")

mod("pack", "enc/enc_pack.sv", "Encoder", "enc_pack (E4/E5)", "Writes the 8-byte header, packs codes of any length into 32-bit words, flushes the end, sets TKEEP and TLAST.",
    inside=["E4: <code>e4_bits</code> (the two codes joined, up to 30 bits) and <code>e4_n</code>.",
            "E5: <code>acc[63:0]</code> with the next stream bit in bit 63, <code>fill</code> (valid bits), <code>hdr_cnt</code>, <code>last_seen</code>, <code>fin</code>.",
            "Status: <code>out_bytes</code>, <code>expanded</code> (sticky), <code>done</code> (one-clock pulse)."],
    steps=["E4: bits = (codeV ≪ lenC) | codeC, n = lenV + lenC. Example: V = 101 (3 bits), C = 01 (2 bits) → 10101, n = 5.",
           "Header first: word 0 = 'Q' 'P' 2 W[15:8], word 1 = W[7:0] H[15:8] H[7:0] mode (byte 0 in the low lane).",
           "E5 appends the pair under the bits already there: acc |= bits ≪ (64 − fill − n).",
           "When fill ≥ 32, the top 32 bits leave as a word (byte-swapped so the first stream byte is in lane 0) and acc shifts left by 32.",
           "After the last pair, the remaining 1…32 bits leave as the TLAST word; TKEEP = one bit per byte used.",
           "A pair is taken only if it still fits after the word leaving this clock: fill never exceeds 61."],
    why=["Critical path 3: fill → fill' → 64-bit shifter → OR → acc.",
         "EXPANDED is sticky: it is set the moment the output is longer than the raw image plus header, and software then stores that image raw."],
    snips=[("enc/enc_pack.sv", "wire pop     =", 9, "Everything about when a word leaves and when a pair enters.")],
    tested="tb_enc_pack: every stream byte, TKEEP, TLAST, byte count, EXPANDED and one done pulse, 56 cases with random stalls. Mutations: breaking the fill &lt; 32 rule → 16 errors; shifting by a wrong amount → 9,960 errors.")

# ---------------- decoder
mod("dec", "dec/quadpix_dec.sv", "Decoder", "quadpix_dec", "The decoder engine: D0 → D1 → D2 → D3 → D4 and dec_ctrl.",
    inside=["Wiring only, plus <code>m_valid = pk_valid & ce</code> as in the encoder."],
    steps=["dec_ctrl sends frame_start; D0 reads the header and fills a bit window; D1 decodes codes into (value, length); D2 repeats values; D3 rebuilds pixels; D4 packs them into beats.",
           "Size and mode come from the stream header, so software only writes START."],
    snips=[("dec/quadpix_dec.sv", "wire pk_valid;", 2, "")],
    tested="tb_quadpix_dec and tb_top_dec.")

mod("dctrl", "dec/dec_ctrl.sv", "Decoder", "dec_ctrl", "Decoder state machine: IDLE → HEADER → DECODE → DONE or ERROR.",
    inside=["<code>st</code>; settings from the header (step_q, pred_q, npix_q, width); res_width/height/mode for DEC_SIZE and DEC_MODE; the first error code; cycles."],
    steps=["IDLE/DONE + start: send frame_start → HEADER.",
           "HEADER: when D0 reports a good header, latch W, H, mode, npix = W·H → DECODE.",
           "DECODE: <code>go</code> = 1 lets D1 decode. The output beat with TLAST → DONE.",
           "Any error from D0, D1 or D2 → ERROR, keeping the first code (D0 wins over D1 over D2 in the same clock)."],
    why=["<code>hdr_valid && !frame_start</code>: in the frame_start clock D0 still shows the previous frame's header; without this the second frame of a back-to-back run used the old size. This was the one real bug found when the decoder was first run."],
    snips=[("dec/dec_ctrl.sv", "S_HEADER:", 12, "")],
    tested="tb_quadpix_dec: 56 streams back to back; damaged streams for codes 8, 9, 10, 12, 13; recovery.")

mod("bitread", "dec/dec_bitread.sv", "Decoder", "dec_bitread (D0)", "Reads the header and keeps a 64-bit window of the next stream bits for D1.",
    inside=["<code>hdr_cnt</code>, the two header words <code>h0/h1</code>, <code>win[63:0]</code> (next bit in bit 63), <code>avail</code> (valid bits), active, stop, stream_end, hdr_valid."],
    steps=["Each word: unkept bytes zeroed, bytes swapped so the first stream byte is on top, bit count = 8 × kept bytes.",
           "Header (2 words): magic 'Q' 'P' (else code 8), version 2 (else 9), reserved mode bits 0 and W, H ≠ 0 (else 10). TLAST inside the header → 13.",
           "Payload: a word is taken only when avail ≤ 32, so it always fits. In the same clock D1 may consume n bits: win ← (win ≪ n) | (word ≪ (32 − avail')).",
           "<code>peek</code> = the top 15 bits for D1, <code>peek_bits</code> = how many are valid."],
    snips=[("dec/dec_bitread.sv", "assign in_ready = ce && active", 9, "")],
    tested="tb_quadpix_dec: all 56 streams, plus bad magic, version, mode, zero width and a header cut short.")

mod("dhuff", "dec/dec_huff.sv", "Decoder", "dec_huff (D1)", "Canonical Huffman decoder: one code word per clock. The second critical path.",
    inside=["Tables per set (predictor off/on × value/length): count[l], first[l], base[l] for l = 1…15, and the 256 symbols sorted by (length, value). Exported from the encoder ROMs by tools/export_dec_tables.py, which checks that all 1,024 codes decode back.",
            "<code>phase</code> (value or length next), <code>val</code>, <code>rem</code> (pixels still to cover), <code>loaded</code>, <code>stop</code>; the output pair."],
    steps=["In a canonical code, the codes of one length are consecutive numbers starting at first[l]. So for every l: k = (top l bits) − first[l]; it is a code of length l if 0 ≤ k < count[l]; the symbol is sym[base[l] + k].",
           "All 15 lengths are checked at once; the shortest match wins.",
           "Value phase: remember the value, consume l bits. Length phase: length = symbol + 1; if it is more than the pixels left → code 12; else send the pair and consume.",
           "Raw mode: 8 bits = one pixel.",
           "No match → code 11; not enough bits and the stream has ended → code 13."],
    why=["It decodes only while <code>rem ≠ 0</code>. The zero bits that pad the last byte also look like valid codes; without the stop, 48 of 56 good streams failed in the model, and the RTL test reports 217 errors when the stop is removed (R5)."],
    snips=[("dec/dec_huff.sv", "for (int l = 15; l >= 1; l--)", 9, "Fifteen comparators in parallel."),
           ("dec/dec_huff.sv", "wire run     =", 12, "When D1 acts, and on which error.")],
    tested="tb_quadpix_dec; the mutation test above.")

mod("runexp", "dec/dec_runexp.sv", "Decoder", "dec_runexp (D2)", "Repeats each value 'length' times: one symbol per clock.",
    inside=["<code>cur_val</code>, <code>left</code>, <code>col</code>, <code>cnt</code>, <code>err_overflow</code>."],
    steps=["A new pair is loaded when the current run is used up, or on its last symbol, so back-to-back runs keep one symbol per clock.",
           "Marks first pixel (→ TUSER), row start (→ predictor reset) and last pixel (→ TLAST).",
           "A run that would go past W·H pixels → overflow (code 12)."],
    snips=[("dec/dec_runexp.sv", "wire advance = ce", 5, "")],
    tested="tb_dec_back (encoder E1–E2 → D2–D3 loopback, 56 cases) and the decoder tests.")

mod("invpq", "dec/dec_invpq.sv", "Decoder", "dec_invpq (D3)", "Rebuilds the pixel: the mirror image of E1.",
    inside=["<code>p_reg</code>: the previous x̂."],
    steps=["p = previous x̂, or 0 at a row start / predictor off / raw.",
           "Step 3 or 4: x̂ = reconstruct(p, q, step), the same function as the encoder.",
           "Lossless and raw: x̂ = (p + sym) mod 256."],
    why=["Lossless cannot use reconstruct(): the encoder sent r mod 256, and adding mod 256 undoes that exactly, even when |r| is 255."],
    snips=[("dec/dec_invpq.sv", "function automatic logic [7:0] inv", 4, "")],
    tested="tb_dec_back and the decoder tests.")

mod("dpack", "dec/dec_pack.sv", "Decoder", "dec_pack (D4)", "Collects four pixels into a 32-bit beat with TUSER, TLAST and TKEEP.",
    inside=["<code>part</code> (up to 3 pixels), <code>n</code>, <code>has_first</code>; the output beat."],
    steps=["Pixel 0 of a beat goes in bits 7:0 (same order as the encoder reads).",
           "A beat is sent on its 4th pixel or on the last pixel of the frame: TKEEP = (1 ≪ pixels) − 1, TLAST = last, TUSER = it holds the first pixel."],
    snips=[("dec/dec_pack.sv", "wire [31:0] beat", 1, "Masks the unused part and drops the new pixel into lane n.")],
    tested="tb_quadpix_dec: TUSER on beat 0, TKEEP = 1111 except the last beat, TLAST once.")

GROUPS = ["Shared", "Top level", "Control path", "Building blocks", "Encoder", "Decoder"]

# ------------------------------------------------------------------ status (from the repository state)
STATUS = [("M1", "Golden model, tables, test vectors", "done"), ("M2", "Encoder RTL through the chip", "done"),
          ("M3", "Decoder RTL, loopback", "done"), ("M4", "System tests, assertions, 210 images", "next"),
          ("M5", "Synthesis: area, 200 MHz, power", "later")]


# ------------------------------------------------------------------ page
def mod_html(m):
    lines = len(src(m["path"]).split("\n"))
    ports = ""
    if m["ports"]:
        ports = ('<h4>Ports</h4><div class="scroll"><table class="stack"><thead><tr><th>Group</th><th>Signals</th></tr></thead><tbody>'
                 + "".join(f"<tr><td>{a}</td><td>{b}</td></tr>" for a, b in m["ports"]) + "</tbody></table></div>")
    why = ""
    if m["why"]:
        why = '<h4>Why it is written this way</h4><ul>' + "".join(f"<li>{w}</li>" for w in m["why"]) + "</ul>"
    snips = "".join(snippet(*s) for s in m["snips"])
    full = src(m["path"])
    return f"""
<section class="mod" id="{m['id']}">
  <header><h3>{html.escape(m['title'])}</h3><p class="file">rtl/{m['path']} · {lines} lines</p></header>
  <p class="role">{m['role']}</p>
  <div class="two">
    <div><h4>What it keeps</h4><ul>{''.join(f'<li>{x}</li>' for x in m['inside'])}</ul>{ports}</div>
    <div><h4>How it works</h4><ol>{''.join(f'<li>{x}</li>' for x in m['steps'])}</ol></div>
  </div>
  {why}
  {('<h4>Code to look at</h4>' + snips) if snips else ''}
  <p class="tested"><b>Tested by</b> {m['tested']}</p>
  <details><summary>Full source: {html.escape(m['path'])}</summary>
    <figure class="snip"><figcaption><span>rtl/{html.escape(m['path'])}</span><button class="copy" type="button">Copy</button></figcaption>
    <pre><code>{hl(full)}</code></pre></figure></details>
</section>"""


def tree_svg():
    # module map: clickable boxes; the picture at the top
    B = []
    def box(x, y, w, h, label, id, cls=""):
        B.append(f'<a href="#{id}"><rect class="b {cls}" x="{x}" y="{y}" width="{w}" height="{h}" rx="7"/>'
                 f'<text x="{x + w / 2}" y="{y + h / 2 + 5}" text-anchor="middle">{label}</text></a>')
    def ar(x1, y1, x2, y2):
        B.append(f'<line class="a" x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" marker-end="url(#h)"/>')
    B.append('<rect class="dom" x="10" y="14" width="300" height="118" rx="10"/><text class="dl" x="22" y="34">pclk</text>')
    B.append('<rect class="dom" x="330" y="14" width="620" height="118" rx="10"/><text class="dl" x="342" y="34">core clock</text>')
    B.append('<rect class="dom" x="10" y="150" width="940" height="236" rx="10"/><text class="dl" x="22" y="170">core clock cclk; stream pins on aclk, crossing in the 4 async FIFOs</text>')
    box(30, 50, 120, 60, "apb_regs", "regs", "c")
    box(170, 50, 120, 60, "cdc", "cdc", "c")
    box(350, 50, 140, 60, "clk_ctrl", "clk", "c")
    box(510, 50, 120, 60, "reset_sync ×7", "rst", "s")
    box(650, 50, 130, 60, "toggle / 2-FF", "tgl", "s")
    box(800, 50, 130, 60, "clock_gate", "cg", "s")
    ar(150, 80, 168, 80); ar(290, 80, 348, 80)
    # encoder row
    xs = [("FIFO", "fifo", "f"), ("E0", "unpack", "e"), ("E1", "predq", "e"), ("E2", "rle", "e"), ("E3", "huff", "e"), ("E4/5", "pack", "e"), ("FIFO", "fifo", "f")]
    x = 30
    for i, (l, id, c) in enumerate(xs):
        box(x, 190, 96, 46, l, id, c)
        if i < len(xs) - 1:
            ar(x + 96, 213, x + 124, 213)
        x += 124
    box(380, 248, 160, 34, "enc_ctrl", "ectrl", "e2")
    ys = [("FIFO", "fifo", "f"), ("D0", "bitread", "d"), ("D1", "dhuff", "d"), ("D2", "runexp", "d"), ("D3", "invpq", "d"), ("D4", "dpack", "d"), ("FIFO", "fifo", "f")]
    x = 30
    for i, (l, id, c) in enumerate(ys):
        box(x, 296, 96, 46, l, id, c)
        if i < len(ys) - 1:
            ar(x + 96, 319, x + 124, 319)
        x += 124
    box(380, 350, 160, 30, "dec_ctrl", "dctrl", "d2")
    return ('<svg viewBox="0 0 960 396" role="img" aria-label="Map of the QuadPix modules; click a block to read about it">'
            '<defs><marker id="h" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto">'
            '<path d="M0 0L10 5L0 10z" class="ah"/></marker></defs>' + "".join(B) + "</svg>")


def build():
    total = sum(len(src(m["path"]).split("\n")) for m in MODS)
    nav = "".join(f'<a href="#g-{g.split()[0].lower()}">{g}</a>' for g in GROUPS)
    body = []
    for g in GROUPS:
        ms = [m for m in MODS if m["group"] == g]
        body.append(f'<h2 id="g-{g.split()[0].lower()}">{g}</h2>' + "".join(mod_html(m) for m in ms))
    status = "".join(f'<li class="{s}"><b>{k}</b><span>{t}</span><em>{s}</em></li>' for k, t, s in STATUS)
    page = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>QuadPix RTL walkthrough</title>
<meta name="claude:search" content="A guided tour of the QuadPix image compression accelerator's SystemVerilog RTL, module by module. Each module has what it stores, how it works step by step, annotated code excerpts with the real source, and how it is tested. A clickable block map, a live calculator for the shared quantizer arithmetic, and a run-length demo sit at the top. Like a code review handbook or annotated source listing.">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Red+Hat+Display:wght@700&family=Red+Hat+Text:wght@400;500;700&family=Red+Hat+Mono:wght@400;500&display=swap" rel="stylesheet">
<style>
:root{{color-scheme:light dark;--bg:light-dark(#ffffff,#070f26);--ink:light-dark(#10172a,#e8ecf6);--mut:light-dark(#4f5a70,#a3adc4);
--band:#0b1f4b;--panel:light-dark(#f2f4f9,#0e1a3a);--line:light-dark(#d9deea,#22305a);--acc:#e0115f;--blue:light-dark(#1f4fbf,#8fb0ff);
--code:light-dark(#f6f7fb,#0a1430)}}
:root[data-theme=light]{{color-scheme:light}}:root[data-theme=dark]{{color-scheme:dark}}
*{{box-sizing:border-box;min-width:0}}
html{{scroll-padding-top:64px}}
body{{margin:0;background:var(--bg);color:var(--ink);font:16px/1.6 "Red Hat Text",system-ui,sans-serif;overflow-x:clip}}
.band{{padding-block:clamp(24px,4vw,56px);padding-inline:max(5vw,16px)}}
.wrap{{max-width:1240px;margin:0 auto}}
.top{{background:var(--band);color:#fff}}
h1,h2,h3{{font-family:"Red Hat Display",system-ui,sans-serif;line-height:1.08;margin:0}}
h1{{font-size:clamp(32px,5vw,50px)}}
.top p{{color:#c9d3ec;max-width:68ch}}
.lede{{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.5fr);gap:32px;align-items:center}}
@media(max-width:880px){{.lede{{grid-template-columns:minmax(0,1fr)}}}}
svg{{width:100%;height:auto;display:block}}
.map{{background:#fff;border-radius:14px;padding:10px}}
:root:not([data-theme=light]) .map{{background:light-dark(#fff,#0e1a3a)}}
.map .dom{{fill:none;stroke:#b8c2da;stroke-dasharray:5 4}} .map .dl{{font:600 13px "Red Hat Text";fill:#5a6580}}
.map .b{{stroke-width:1.5;fill:#e6ecfb;stroke:#1f4fbf}} .map .b.c{{fill:#fde7ef;stroke:#e0115f}} .map .b.s{{fill:#eef0f5;stroke:#7a849b}}
.map .b.f{{fill:#e3f4ea;stroke:#1e8a4c}} .map .b.e2,.map .b.d2{{fill:#fff;stroke:#1f4fbf;stroke-dasharray:4 3}}
.map .b.d{{fill:#e9e4fb;stroke:#5b3fc8}} .map text{{font:600 14px "Red Hat Text";fill:#10172a}} .map a:hover .b,.map a:focus .b{{stroke-width:3}}
.map .a{{stroke:#5a6580;stroke-width:1.5}} .map .ah{{fill:#5a6580}}
.status{{list-style:none;padding:0;margin:20px 0 0;display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:8px}}
@media(max-width:700px){{.status{{grid-template-columns:minmax(0,1fr)}}}}
.status li{{background:#12295e;border-radius:10px;padding:10px 12px;display:grid;gap:2px}}
.status li b{{font-family:"Red Hat Display";font-size:20px}} .status li span{{font-size:14px;color:#dbe3f6}}
.status li em{{font-style:normal;font-size:13px;font-weight:700;color:#9fb3e0}}
.status li.done em{{color:#7fe0a5}} .status li.next{{background:var(--acc)}} .status li.next em,.status li.next span{{color:#fff}}
nav.scroll{{position:sticky;top:0;z-index:5;background:var(--bg);border-bottom:1px solid var(--line);display:flex;gap:4px;padding:8px max(5vw,16px);white-space:nowrap}}
nav a{{color:var(--ink);text-decoration:none;font-weight:600;padding:10px 12px;border-radius:8px}} nav a:hover,nav a:focus-visible{{background:var(--panel)}}
h2{{font-size:clamp(28px,3.4vw,40px);margin:48px 0 8px;padding-top:8px;border-top:3px solid var(--ink)}}
.mod{{border-top:1px solid var(--line);padding:28px 0}}
.mod header{{display:flex;flex-wrap:wrap;align-items:baseline;gap:6px 16px}}
.mod h3{{font-size:28px}} .file{{margin:0;color:var(--mut);font-family:"Red Hat Mono",monospace;font-size:14px}}
.role{{font-size:19px;margin:8px 0 14px;max-width:70ch}}
.two{{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.3fr);gap:28px}}
@media(max-width:860px){{.two{{grid-template-columns:minmax(0,1fr)}}}}
h4{{font-family:"Red Hat Display";font-size:17px;margin:14px 0 6px;color:var(--blue)}}
ul,ol{{padding-left:1.2em;margin:0}} li{{margin:4px 0}}
code{{font-family:"Red Hat Mono",monospace;font-size:.92em;background:var(--code);padding:1px 4px;border-radius:4px;overflow-wrap:anywhere}}
.snip{{margin:12px 0;border:1px solid var(--line);border-radius:10px;overflow:hidden;background:var(--code)}}
.snip figcaption{{display:flex;justify-content:space-between;align-items:center;gap:8px;padding:4px 6px 4px 12px;font:500 13px "Red Hat Mono";color:var(--mut);border-bottom:1px solid var(--line)}}
.snip pre{{margin:0;padding:12px 14px;overflow-x:auto;font:14px/1.5 "Red Hat Mono",monospace}} .snip pre code{{background:none;padding:0}}
.note{{margin:0;padding:8px 14px 12px;font-size:15px;color:var(--ink);border-top:1px dashed var(--line)}} .note:empty{{display:none}}
i.c{{color:light-dark(#5c6f5a,#8fbf8a);font-style:normal}} i.s{{color:light-dark(#a03a00,#ffb27a);font-style:normal}} i.n{{color:light-dark(#b0105a,#ff7fb0);font-style:normal}}
i.d{{color:light-dark(#6a3fc8,#c2a8ff);font-style:normal}} b.k{{color:light-dark(#1f4fbf,#8fb0ff);font-weight:600}}
button{{font:600 14px "Red Hat Text";min-height:44px;padding:0 14px;border-radius:8px;border:1px solid var(--line);background:var(--bg);color:var(--ink);cursor:pointer}}
button:focus-visible,a:focus-visible,input:focus-visible,select:focus-visible{{outline:3px solid var(--acc);outline-offset:2px}}
.copy{{min-height:32px;font-size:13px}}
.tested{{background:var(--panel);border-radius:10px;padding:10px 14px;margin:14px 0 8px}}
details summary{{cursor:pointer;font-weight:600;color:var(--blue);padding:10px 0;min-height:44px}}
table{{border-collapse:collapse;width:100%;font-size:15px}} th,td{{text-align:left;padding:6px 10px;border-bottom:1px solid var(--line);vertical-align:top}}
.scroll{{overflow-x:auto}}
.lab{{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:28px}}
@media(max-width:860px){{.lab{{grid-template-columns:minmax(0,1fr)}}}}
.card{{background:var(--panel);border-radius:14px;padding:18px}}
label{{font-weight:600;display:block;margin:8px 0 4px}}
input,select{{font:16px "Red Hat Text";min-height:44px;width:100%;padding:8px 10px;border-radius:8px;border:1px solid var(--line);background:var(--bg);color:var(--ink)}}
.row{{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:12px}}
.out{{font-family:"Red Hat Mono",monospace;font-size:15px;margin-top:12px;display:grid;gap:4px}}
.out div{{display:flex;justify-content:space-between;gap:12px;border-bottom:1px dashed var(--line);padding:3px 0}}
.big{{font-family:"Red Hat Display";font-size:34px;color:var(--acc)}}
.trace{{overflow-x:auto}} .trace table{{font-family:"Red Hat Mono";font-size:14px}} .trace td,.trace th{{text-align:center;white-space:nowrap}}
.runs{{display:flex;flex-wrap:wrap;gap:6px;margin-top:10px}} .runs span{{background:var(--band);color:#fff;border-radius:6px;padding:4px 8px;font:500 14px "Red Hat Mono"}}
.conv{{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:20px}} @media(max-width:860px){{.conv{{grid-template-columns:minmax(0,1fr)}}}}
.conv h3{{font-size:21px;margin-bottom:6px}}
footer{{color:var(--mut);font-size:14px}}
@media(max-width:600px){{table{{font-size:13px}}.stack thead{{display:none}}.stack tr{{display:grid;padding-block:10px}}.stack td{{display:flow-root;border:0;padding:3px 0;padding-inline-start:8em;text-align:start}}.stack td::before{{content:attr(data-l);float:inline-start;width:7.5em;margin-inline-start:-8em;white-space:normal;font-weight:600}}.stack td:empty{{display:none}}}}
</style><script>new MutationObserver(()=>{{for(const c of document.querySelectorAll('.stack td:not([data-l])')){{let i=0,p=c;while(p=p.previousElementSibling)i+=p.colSpan;c.dataset.l=c.closest('table').rows[0].cells[i]?.textContent||''}}}}).observe(document,{{childList:true,subtree:true}})</script>
</head><body>
<div class="band top"><div class="wrap">
 <div class="lede">
  <div><h1>QuadPix RTL walkthrough</h1>
   <p>Every module of the accelerator: what it stores, how it works, the lines that matter and how it is tested. {len(MODS)} modules, {total:,} lines of SystemVerilog. Click a block to jump to it. Testbenches come in part 2.</p>
   <p><b style="color:#fff">Status:</b> encoder and decoder RTL complete, with three clock domains (APB, AXI, core); 14 of 14 automatic checks pass; 56 test images encode and decode through the whole chip byte-exact, also with both engines running at once and with the AXI clock slower or faster than the core.</p></div>
  <div class="map">{tree_svg()}</div>
 </div>
 <ul class="status">{status}</ul>
</div></div>
<nav class="scroll"><a href="#rules">Rules used everywhere</a><a href="#clocks">Clock domains</a><a href="#lab">Try the arithmetic</a>{nav}<a href="#open">Open points</a></nav>
<main class="band"><div class="wrap">

<h2 id="rules">Three rules used in every block</h2>
<div class="conv">
 <div><h3>Valid / ready</h3><p>Every arrow between stages is a handshake: the sender holds <code>valid</code> and its data until the receiver shows <code>ready</code>. A word moves on a clock where both are 1. So when the output is slow, the whole pipe waits and nothing is lost.</p></div>
 <div><h3>One line per stage</h3><p>Most stages use <code>advance = ce &amp;&amp; (!out_valid || out_ready)</code>: the output register may load when the chip lets the engine run (ce) and the register is empty or being emptied. <code>in_ready = advance</code>, so one item moves per clock with no bubbles.</p></div>
 <div><h3>ce, not a clock</h3><p><code>ce</code> (clock enable) slows or stops an engine. Every register that matters checks it. Control logic that must not miss a one-clock pulse (START, frame_start) runs on every clock instead.</p></div>
</div>

<h2 id="clocks">Three clock domains: where the AXI ↔ core crossing is</h2>
<p class="role">The chip has three clocks (spec v0.3.2, §8.7.4). <code>pclk</code> runs the APB registers, <code>aclk</code> the four AXI4-Stream ports, and <code>cclk</code> the core: both engines and their control. They may all be unrelated. Data crosses only in two kinds of places, and each has its own circuit.</p>
<div class="map" style="max-width:960px;margin:10px 0 18px">
<svg viewBox="0 0 960 320" role="img" aria-label="Three clock domains: APB registers on pclk, the CDC block between pclk and cclk, the engines on cclk, and four asynchronous FIFOs between cclk and the aclk stream ports">
 <rect class="dom" x="10" y="20" width="220" height="265" rx="10"/><text class="dl" x="22" y="42">pclk (APB)</text>
 <rect class="dom" x="250" y="20" width="460" height="265" rx="10"/><text class="dl" x="262" y="42">cclk (core)</text>
 <rect class="dom" x="730" y="20" width="220" height="265" rx="10"/><text class="dl" x="742" y="42">aclk (AXI streams)</text>
 <rect class="b" x="30" y="110" width="180" height="70" rx="7"/><text x="120" y="140" text-anchor="middle">apb_regs</text><text x="120" y="162" text-anchor="middle" style="font-size:12px">MODE, SIZE, STATUS, irq</text>
 <rect class="b c" x="190" y="200" width="120" height="60" rx="7"/><text x="250" y="226" text-anchor="middle">quadpix_cdc</text><text x="250" y="246" text-anchor="middle" style="font-size:12px">toggle · 2-FF</text>
 <rect class="b" x="350" y="70" width="140" height="60" rx="7"/><text x="420" y="105" text-anchor="middle">encoder</text>
 <rect class="b d" x="350" y="160" width="140" height="60" rx="7"/><text x="420" y="195" text-anchor="middle">decoder</text>
 <rect class="b s" x="350" y="235" width="170" height="36" rx="7"/><text x="435" y="258" text-anchor="middle" style="font-size:13px">clk_ctrl (ce, resets)</text>
 <rect class="b c" x="650" y="58" width="140" height="34" rx="7"/><text x="720" y="80" text-anchor="middle" style="font-size:12px">enc in FIFO</text>
 <rect class="b c" x="650" y="98" width="140" height="34" rx="7"/><text x="720" y="120" text-anchor="middle" style="font-size:12px">enc out FIFO</text>
 <rect class="b c" x="650" y="148" width="140" height="34" rx="7"/><text x="720" y="170" text-anchor="middle" style="font-size:12px">dec in FIFO</text>
 <rect class="b c" x="650" y="188" width="140" height="34" rx="7"/><text x="720" y="210" text-anchor="middle" style="font-size:12px">dec out FIFO</text>
 <text x="900" y="80" text-anchor="end" class="dl" style="font-size:12px">s_enc_axis</text><text x="900" y="120" text-anchor="end" class="dl" style="font-size:12px">m_enc_axis</text>
 <text x="900" y="170" text-anchor="end" class="dl" style="font-size:12px">s_dec_axis</text><text x="900" y="210" text-anchor="end" class="dl" style="font-size:12px">m_dec_axis</text>
 <line class="a" x1="490" y1="88" x2="648" y2="76"/><line class="a" x1="490" y1="112" x2="648" y2="116"/>
 <line class="a" x1="490" y1="180" x2="648" y2="166"/><line class="a" x1="490" y1="202" x2="648" y2="206"/>
 <line class="a" x1="790" y1="75" x2="830" y2="75"/><line class="a" x1="790" y1="115" x2="830" y2="115"/><line class="a" x1="790" y1="165" x2="830" y2="165"/><line class="a" x1="790" y1="205" x2="830" y2="205"/>
 <text class="dl" x="480" y="305" text-anchor="middle" style="font-size:12px">pink = a crossing: control through quadpix_cdc, image data through the four asynchronous FIFOs</text>
</svg></div>
<div><table class="stack"><thead><tr><th>Crossing</th><th>What crosses</th><th>Circuit</th><th>Module</th></tr></thead><tbody>
<tr><td>pclk → cclk</td><td>START, SRST (one-clock pulses)</td><td>toggle synchronizer: the pulse flips a bit, 3 flops, XOR makes one cclk pulse</td><td>quadpix_cdc, toggle_sync</td></tr>
<tr><td>pclk → cclk</td><td>EN bits (levels)</td><td>2-flop synchronizer</td><td>quadpix_cdc, sync_2ff</td></tr>
<tr><td>cclk → pclk</td><td>BUSY, DONE, ERR, GATED, EXPANDED</td><td>2-flop synchronizer; DONE and ERR become one-pclk events for the interrupt</td><td>quadpix_cdc</td></tr>
<tr><td>pclk ↔ cclk</td><td>MODE, SIZE, CLK_DIV; results (byte count, cycles, error code)</td><td>none needed: quasi-static, they only change while the other side is not reading them</td><td>—</td></tr>
<tr><td><b>aclk ↔ cclk</b></td><td><b>every stream beat</b> {{tuser, tlast, tkeep, tdata}}, 4 ports</td><td><b>asynchronous FIFO</b>, 64 deep: Gray-coded pointers through 2-flop synchronizers</td><td>stream_fifo with ASYNC = 1, in quadpix_top</td></tr>
</tbody></table></div>
<div class="conv" style="margin-top:18px">
 <div><h3>Why a FIFO, not synchronizers</h3><p>A 38-bit beat cannot go through flops one bit at a time: the bits could arrive in different clocks and mix two beats. The FIFO writes the whole beat into memory on aclk and passes only the pointer across. In Gray code a pointer changes one bit per step, so a pointer caught mid-change reads as the old or the new value, never as garbage.</p></div>
 <div><h3>Reset across the crossing</h3><p>No new reset pin: <code>aresetn</code> is synchronized into aclk and into cclk. A soft reset is made in cclk and also reaches the aclk side of that engine's FIFOs through <code>u_rs_ea / u_rs_da</code>. Both sides enter reset at the same moment and leave it on their own clock, so the side that wakes first sees the other pointer still at 0.</p></div>
 <div><h3>Speeds</h3><p>4 pixels per beat, 1 pixel per core clock: aclk may be as slow as cclk / 4 without slowing the engines, and may also be faster than the core. <code>ASYNC_AXI = 0</code> still builds the old one-clock version; then cclk must be tied to aclk.</p></div>
</div>
<p class="role"><b>Tested by:</b> tb_top_enc (aclk 135 MHz, cclk 200 MHz), tb_top_dec twice (aclk 50 MHz and 263 MHz against cclk 200 MHz, with encode → decode loopback), tb_ctrl with a separate 161 MHz core clock, and tb_stream_fifo at three clock ratios. With synchronous FIFOs put back between unrelated clocks, tb_top_enc never finishes, so these tests do depend on the crossing.</p>

<h2 id="lab">Try the arithmetic</h2>
<p class="role">The same rules as <code>quantize()</code>, <code>reconstruct()</code> and enc_rle, run in your browser. Change a value and watch the numbers the RTL would produce.</p>
<div class="lab">
 <div class="card"><h3>quantize(r) for one residual</h3>
  <div class="row"><div><label for="r">Residual r = x − p</label><input id="r" type="number" min="-255" max="255" value="5"></div>
  <div><label for="st">Step</label><select id="st"><option value="1">1 (lossless)</option><option value="3" selected>3 (error ≤ 1)</option><option value="4">4 (error ≤ 2)</option></select></div></div>
  <div class="out" id="qo"></div>
 </div>
 <div class="card"><h3>A row through E1 and E2</h3>
  <label for="px">Pixels (comma separated, 0–255)</label><input id="px" value="100,100,100,102,102,102,50,50,50,50,51,51">
  <div class="row"><div><label for="st2">Step</label><select id="st2"><option value="1" selected>1</option><option value="3">3</option><option value="4">4</option></select></div>
  <div><label for="w2">Row width</label><input id="w2" type="number" min="1" value="6"></div></div>
  <div class="trace" id="tr"></div><div class="runs" id="ru"></div>
 </div>
</div>

{''.join(body)}

<h2 id="open">Open points in the RTL</h2>
<ul>
 <li><b>clock_gate</b>: the ASIC branch still needs the real ICG cell name from the chosen library (waits on the ASIC/FPGA decision).</li>
 <li><b>quadpix_apb_regs</b>: APB protocol assertions not written yet; reset value of the EN bits to confirm.</li>
 <li><b>Decoder after an error</b>: it stops; it does not yet read the rest of the stream up to TLAST, so a DMA could wait (decision 31, proposal: drain).</li>
 <li><b>Timing</b>: E1 (quantize loop), D1 (15 comparators + shift) and E5 (64-bit shifter) are the paths to watch in synthesis; not measured yet.</li>
 <li>Header comments of quadpix_enc and quadpix_top still say "WIRED"; cosmetic.</li>
</ul>
<footer><p>Generated by tools/rtl_walkthrough.py from rtl/ (python3 tools/rtl_walkthrough.py); code excerpts are cut from the files at build time.</p></footer>
</div></main>
<script>
{{
const $=i=>document.getElementById(i);
const quant=(r,s)=>{{const a=Math.abs(r);let m=a;if(s===3)m=(a*171+256)>>9;else if(s===4)m=(a+1)>>2;return r<0?-m:m}};
const recon=(p,q,s)=>Math.min(255,Math.max(0,p+q*s));
function q1(){{
  let r=Math.max(-255,Math.min(255,parseInt($('r').value)||0)),s=+$('st').value,a=Math.abs(r),q=quant(r,s);
  const rows=[['|r|',a]];
  if(s===3)rows.push(['a·171 + 256',a*171+256],['≫ 9',(a*171+256)>>9],['exact r/3',(r/3).toFixed(3)]);
  if(s===4)rows.push(['(a + 1) ≫ 2',(a+1)>>2],['exact r/4',(r/4).toFixed(3)]);
  rows.push(['q',q],['q · step',q*s],['error r − q·step',r-q*s],['sym = q mod 256',((q%256)+256)%256]);
  $('qo').innerHTML='<div class="big">q = '+q+'</div>'+rows.map(([k,v])=>'<div><span>'+k+'</span><b>'+v+'</b></div>').join('');
}}
function q2(){{
  const s=+$('st2').value,w=Math.max(1,parseInt($('w2').value)||1);
  const x=$('px').value.split(/[ ,]+/).filter(Boolean).map(v=>Math.max(0,Math.min(255,parseInt(v)||0))).slice(0,32);
  let p=0,xh=[],sy=[],pp=[];
  x.forEach((v,i)=>{{const pr=(i%w===0)?0:p;const q=quant(v-pr,s);const h=s===1?v:recon(pr,q,s);pp.push(pr);sy.push(((q%256)+256)%256);xh.push(h);p=h;}});
  const runs=[];sy.forEach(v=>{{const l=runs[runs.length-1];if(l&&l[0]===v&&l[1]<256)l[1]++;else runs.push([v,1]);}});
  const hd='<tr><th></th>'+x.map((_,i)=>'<th>'+i+'</th>').join('')+'</tr>';
  const row=(n,a)=>'<tr><th>'+n+'</th>'+a.map(v=>'<td>'+v+'</td>').join('')+'</tr>';
  $('tr').innerHTML='<table>'+hd+row('x',x)+row('p',pp)+row('sym',sy)+row('x̂',xh)+row('|x − x̂|',x.map((v,i)=>Math.abs(v-xh[i])))+'</table>';
  $('ru').innerHTML='<b>'+runs.length+' runs:</b> '+runs.map(([v,l])=>'<span>'+v+' × '+l+'</span>').join('');
}}
['r','st'].forEach(i=>$(i).addEventListener('input',q1));['px','st2','w2'].forEach(i=>$(i).addEventListener('input',q2));
q1();q2();
document.addEventListener('click',async e=>{{const b=e.target.closest('.copy');if(!b)return;
  const t=b.closest('figure').querySelector('pre').innerText;try{{await navigator.clipboard.writeText(t);b.textContent='Copied';}}catch(_){{b.textContent='Select and copy';}}
  setTimeout(()=>b.textContent='Copy',1500);}});
}}
</script>
<script type="module">const h=self.claude?.hot,$=i=>document.getElementById(i),v=e=>/checkbox|radio/.test(e.type)?e.checked:e.value,was={{}},t={{}},L=new Promise(r=>addEventListener('DOMContentLoaded',r)).then(()=>document.querySelectorAll('input,textarea,select').forEach(e=>{{if(/^[cr]|-o/.test(e.type)||!/[^a-z](file|select-m.*|pass(wd|words?|code|phrase|port)?|pwd|[a-z]*(secret|token)|(api|private)[\\W_]*keys?|cc(n.*)?|(credit|debit)?card(n.*)?|cv[vc]|security[\\W_]*(code|num.*)|ssn|iban|pin(code)?|t?otp|(account|routing)[\\W_]*n(um(ber)?|o)|one-time)[^a-z]/i.test(['',e.type,e.id,e.name,e.autocomplete,e.ariaLabel,e.placeholder,e.labels?.[0]?.textContent,''].join().replace(/[A-Z]+/g,c=>' '+c)))was[e.id]=v(e)}}));let n=0;for(const x of['keydown','pointerdown'])addEventListener(x,e=>e.isTrusted&&(n=0),true);addEventListener('input',e=>{{t[e.target.id]=1;h?.snapshot(()=>({{_:Object.keys(t).filter(i=>i in was&&$(i)).map(i=>[i,was[i],v($(i))]),n:n+1}}))}},true);h?.ready(async d=>{{await L;if((n=d.n|0)<9)d._?.forEach(([i,a,b])=>{{const e=$(i),c=e&&v(e);if(e&&was[i]===a&&c!==b)if(b===!!b)e.click();else if(e.value=b,e.value!==b)e.value=c;else for(const x of['input','change'])e.dispatchEvent(new Event(x,{{bubbles:true}}))}})}})</script>
</body></html>"""
    open(OUT, "w", encoding="utf-8").write(page)
    print(f"wrote {OUT}: {len(MODS)} modules, {total} lines, {len(page) // 1024} KB")


build()
