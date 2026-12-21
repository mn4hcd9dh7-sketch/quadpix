// ============================================================================
// quadpix_pkg.sv - shared parameters, register map, codes and arithmetic
// QuadPix image compression accelerator (project 11093)
//
// Source of truth: docs/arch_spec.pdf, QuadPix-ARCH-001 v0.3.1 (21 Dec 2026),
// 34 pages. Every item below names the section and the PDF page that
// define it ("§6 p.9" = section 6, page 9 of arch_spec.pdf). Nothing here
// may be added or changed without a matching line in the spec.
// Package contents as listed in the spec: §9.4.1 p.32. RTL overview: rtl/README.md.
// ============================================================================
package quadpix_pkg;

  // ---------------- datapath parameters ----------------

  // Bits per pixel. 8-bit grayscale only in this version; the RTL is
  // parameterized by PIXEL_W so a deeper pixel is a later extension.
  // Spec: §1.1 p.3, decision 1 (AGREED) p.3.
  parameter int PIXEL_W    = 8;

  // Data width of all four AXI4-Stream ports (s_enc_axis, m_enc_axis,
  // s_dec_axis, m_dec_axis). Spec: decision 4 (AGREED) p.3; ports §4.1 p.5.
  parameter int AXIS_W     = 32;

  // Pixels carried by one 32-bit beat (= 4). Pixel 0 is in tdata[7:0].
  // Spec: §1.1 p.3; byte lanes Figure 18, §8.2.3 p.19.
  parameter int PIX_PER_BT = AXIS_W / PIXEL_W;

  // Longest Huffman code word, in bits. The decoder looks at the top 15 bits
  // of its bit window; no valid code within 15 bits = ERR_DEC_BAD_CODE.
  // Spec: code words §8.9 p.25; ROMs §9.4.2 p.32; error code 11 §7.7 p.13.
  parameter int MAX_CODE_W = 15;

  // Longest run, in pixels (runs are 1..256; the length table stores
  // symbol = length - 1). Spec: §5 step 3 p.8; enc_rle §9.2.3 p.28; §8.9 p.25.
  parameter int RUN_MAX    = 256;

  // Words (32-bit) in the FIFO at each of the four stream ports.
  // Spec: decision 6 (AGREED) p.3; sync_fifo §9.2.6 p.29; FIFO §8.5 p.21.
  // (Figure 21 on p.21 said "OPEN" up to v0.3; corrected in v0.3.1.)
  parameter int FIFO_DEPTH = 64;

  // 1 = asynchronous stream FIFOs: three clocks, pclk (APB), aclk (streams),
  //     cclk (core), aclk and cclk unrelated (default since spec v0.3.2).
  // 0 = synchronous FIFOs: cclk must be tied to aclk (the first RTL).
  // Spec: §8.7.4 p.23, §4.1 p.6; decision 13 (AGREED) p.3.
  parameter bit ASYNC_AXI  = 1'b1;

  // ---------------- stream header (format version 2) ----------------
  // 8-byte header at the start of every encoded frame:
  //   byte 0 'Q', byte 1 'P', byte 2 version, bytes 3-4 width (big-endian),
  //   bytes 5-6 height (big-endian), byte 7 mode.
  // Spec: §8.9 p.24-25, Figure 30 p.25; decision 7 (AGREED) p.3.

  parameter logic [7:0] HDR_MAGIC0  = 8'h51;  // byte 0, 'Q'. §8.9 Fig. 30 p.25. Wrong -> ERR_DEC_BAD_MAGIC
  parameter logic [7:0] HDR_MAGIC1  = 8'h50;  // byte 1, 'P'. §8.9 Fig. 30 p.25. Wrong -> ERR_DEC_BAD_MAGIC
  parameter logic [7:0] HDR_VERSION = 8'd2;   // byte 2, format version 2. §8.9 p.25. Wrong -> ERR_DEC_BAD_VERSION
  parameter int         HDR_BYTES   = 8;      // header length in bytes (2 beats). §8.9 p.24; §7.1 p.10

  // Step code: mode byte bits [1:0] in the header, and ENC_MODE[1:0].
  // Mode byte: [1:0] step code, [2] predictor enable, [7:3] reserved (0).
  // Spec: modes §5 p.8 (Table 6); mode byte §8.9 Fig. 30 p.25;
  //       ENC_MODE register §6 p.9.
  typedef enum logic [1:0] {
    STEP_LOSSLESS = 2'd0,   // step 1, max error 0. §5 p.8
    STEP_3        = 2'd1,   // step 3, max error 1 gray level. §5 p.8
    STEP_4        = 2'd2,   // step 4, max error 2 gray levels. §5 p.8
    STEP_RAW      = 2'd3    // raw / stored: pixels copied after the header. §7.8 p.14, §8.9 p.25
  } step_e;

  // ---------------- APB register offsets (byte addresses) ----------------
  // All registers 32-bit, APB4, word-aligned. Unmapped offsets -> PSLVERR.
  // RW* = writable only while the engine is idle; a write while busy is
  // ignored and sets STATUS.CFG_IGNORED.
  // Spec: §6 register map, Table 7, p.9.
  parameter logic [11:0] REG_ID            = 12'h000;  // RO   identification, see ID_VALUE. §6 p.9
  parameter logic [11:0] REG_CTRL          = 12'h004;  // RW   enables, START, soft reset (CTRL bits below). §6 p.9
  parameter logic [11:0] REG_ENC_MODE      = 12'h008;  // RW*  [1:0] STEP, [2] PRED_EN (reset 1). §6 p.9; §7.3 p.11
  parameter logic [11:0] REG_ENC_SIZE      = 12'h00C;  // RW*  [15:0] WIDTH, [31:16] HEIGHT, 1-65535. §6 p.9; decision 22 p.4
  parameter logic [11:0] REG_CLK_DIV       = 12'h010;  // RW*  [3:0] N: engines run 1 of N+1 aclk cycles. §6 p.9; §7.6 p.12; §8.8.2 p.24
  parameter logic [11:0] REG_STATUS        = 12'h014;  // RO   live state and results (STATUS bits below). §6 p.9; §7.4 p.11
  parameter logic [11:0] REG_ENC_OUT_BYTES = 12'h018;  // RO   bytes of the last encode, header included. §6 p.9; §7.8 p.14
  parameter logic [11:0] REG_DEC_SIZE      = 12'h01C;  // RO   [15:0] WIDTH, [31:16] HEIGHT from the last header. §6 p.9; §7.2 p.10
  parameter logic [11:0] REG_DEC_MODE      = 12'h020;  // RO   [7:0] mode byte from the last header. §6 p.9; §7.2 p.10
  parameter logic [11:0] REG_IRQ_EN        = 12'h024;  // RW   interrupt enables (IRQ bits below). §6 p.9; §8.3 p.19
  parameter logic [11:0] REG_IRQ_STATUS    = 12'h028;  // RW1C sticky events, write 1 to clear. §6 p.9; §7.4 p.12; §8.3 p.19
  parameter logic [11:0] REG_ENC_CYCLES    = 12'h02C;  // RO   enabled aclk cycles of the last encode. §6 p.9; §7.9 p.14
  parameter logic [11:0] REG_DEC_CYCLES    = 12'h030;  // RO   enabled aclk cycles of the last decode. §6 p.9; §7.9 p.14

  // ID register value: [31:16] 0x5150 ('QP'), [15:8] major = 0, [7:0] minor = 3.
  // Spec: §6 p.9.
  parameter logic [31:0] ID_VALUE = {16'h5150, 8'd0, 8'd3};

  // CTRL bits (REG_CTRL). Spec: §6 p.9.
  parameter int CTRL_ENC_EN    = 0;  // encoder clock on (clock gate enable). §6 p.9; §7.5 p.12; §8.8.1 p.24
  parameter int CTRL_DEC_EN    = 1;  // decoder clock on. §6 p.9; §7.5 p.12
  parameter int CTRL_ENC_START = 2;  // W1, self-clearing: encode one frame. §6 p.9; §7.1 p.10; decision 21 p.4
  parameter int CTRL_DEC_START = 3;  // W1, self-clearing: decode one stream. §6 p.9; §7.2 p.10
  parameter int CTRL_ENC_SRST  = 4;  // W1: soft reset of the encoder (leaves the register file). §6 p.9; §7.5 p.12; §7.7 p.13
  parameter int CTRL_DEC_SRST  = 5;  // W1: soft reset of the decoder. §6 p.9; §7.5 p.12; §7.7 p.13

  // STATUS bits (REG_STATUS). Spec: §6 p.9; meaning §7.4 p.11.
  parameter int ST_ENC_BUSY     = 0;  // encoder is working on a frame. §6 p.9; §7.1 p.10
  parameter int ST_ENC_DONE     = 1;  // last encode finished. §6 p.9; §7.1 p.10
  parameter int ST_ENC_ERR      = 2;  // encoder stopped on an error; code in [19:16]. §6 p.9; §7.7 p.13
  parameter int ST_ENC_GATED    = 3;  // encoder clock is off (CTRL.ENC_EN = 0). §6 p.9; §7.5 p.12
  parameter int ST_DEC_BUSY     = 4;  // decoder is working on a stream. §6 p.9; §7.2 p.10
  parameter int ST_DEC_DONE     = 5;  // last decode finished. §6 p.9; §7.2 p.10
  parameter int ST_DEC_ERR      = 6;  // decoder stopped on an error; code in [23:20]. §6 p.9; §7.7 p.13
  parameter int ST_DEC_GATED    = 7;  // decoder clock is off (CTRL.DEC_EN = 0). §6 p.9; §7.5 p.12
  parameter int ST_ENC_EXPANDED = 8;  // ENC_OUT_BYTES > W x H + 8: re-encode in raw. §6 p.9; §7.8 p.14; decision 19 p.4
  parameter int ST_CFG_IGNORED  = 9;  // a RW* write arrived while busy and was dropped. §6 p.9; §7.3 p.11
  // [19:16] ENC_ERR_CODE, [23:20] DEC_ERR_CODE: values of err_e below. §6 p.9; Table 8 p.13-14

  // IRQ_EN / IRQ_STATUS bits. irq = OR(IRQ_STATUS & IRQ_EN), level, active high,
  // pclk domain. Spec: §6 p.9; §7.4 p.11-12; §8.3 p.19.
  parameter int IRQ_ENC_DONE    = 0;  // encode finished. §6 p.9
  parameter int IRQ_ENC_ERR     = 1;  // encoder error. §6 p.9; §7.7 p.13
  parameter int IRQ_DEC_DONE    = 2;  // decode finished. §6 p.9
  parameter int IRQ_DEC_ERR     = 3;  // decoder error. §6 p.9; §7.7 p.13
  parameter int IRQ_CFG_IGNORED = 4;  // a configuration write was ignored. §6 p.9; §7.3 p.11

  // ---------------- error codes ----------------
  // Reported in STATUS.ENC_ERR_CODE [19:16] / STATUS.DEC_ERR_CODE [23:20].
  // On any error the engine goes to its ERROR state, drops TREADY, stops
  // output, sets STATUS.ERR and the IRQ; software reads the code and clears
  // the engine with a soft reset (SRST).
  // Spec: §7.7 p.13 (Figure 10), Table 8 p.13-14; decision 20 (AGREED) p.4.
  // Encoder FSM (Figure 36): §9.2.7 p.30. Decoder FSM (Figure 39): §9.3.7 p.32.
  typedef enum logic [3:0] {
    // No error. Table 8 p.13.
    ERR_NONE              = 4'd0,

    // Encoder: input TLAST came before or after WIDTH x HEIGHT pixels.
    // Checked in enc_unpack (stage E0). Table 8 p.13; §9.2.1 p.28;
    // STREAM -> ERROR in Figure 36 p.30.
    ERR_ENC_SIZE_MISMATCH = 4'd1,

    // Encoder: the first input beat had TUSER = 0 (no start of frame).
    // Checked in enc_unpack (stage E0). Table 8 p.13; §9.2.1 p.28;
    // TUSER rule §8.2.4 Table 11 p.19, decision 5 p.3;
    // STREAM -> ERROR in Figure 36 p.30.
    ERR_ENC_NO_SOF        = 4'd2,

    // Encoder: WIDTH or HEIGHT is 0, or reserved ENC_MODE bits are set,
    // at START. Table 8 p.13; IDLE -> ERROR in Figure 36 p.30.
    ERR_ENC_BAD_CONFIG    = 4'd3,

    // Codes 4-7: not used (reserved). Table 8 p.13.

    // Decoder: the header does not start with 'QP' (HDR_MAGIC0/1).
    // Table 8 p.13; header §8.9 p.25; HEADER -> ERROR in Figure 39 p.32.
    ERR_DEC_BAD_MAGIC     = 4'd8,

    // Decoder: header version byte is not 2 (HDR_VERSION).
    // Table 8 p.13; §8.9 p.25; HEADER -> ERROR in Figure 39 p.32.
    ERR_DEC_BAD_VERSION   = 4'd9,

    // Decoder: reserved bits [7:3] set in the header mode byte.
    // Table 8 p.13; mode byte §8.9 Fig. 30 p.25; HEADER -> ERROR in Figure 39 p.32.
    ERR_DEC_BAD_MODE      = 4'd10,

    // Decoder: no valid Huffman code word within 15 bits (MAX_CODE_W).
    // Table 8 p.13; DECODE -> ERROR in Figure 39 p.32.
    ERR_DEC_BAD_CODE      = 4'd11,

    // Decoder: the decoded runs add up to more than WIDTH x HEIGHT.
    // Table 8 p.13; Figure 39 p.32 (run < remaining).
    ERR_DEC_RUN_OVERFLOW  = 4'd12,

    // Decoder: input TLAST arrived before all pixels were decoded.
    // Table 8 p.14; DECODE -> ERROR in Figure 39 p.32.
    ERR_DEC_TRUNCATED     = 4'd13

    // Code 14 (stream CRC error) is only PROPOSED (decision 30, p.4) and is
    // deliberately not defined here until it is agreed.
  } err_e;

  // ---------------- shared arithmetic (encoder E1 and decoder D3) ----------------
  // Closed-loop quantizer of §5 p.8; encoder use in enc_predq §9.2.2 p.28,
  // decoder use in dec_invpq §9.3.5 p.32. Checked against the golden model
  // on 12,288 cases by rtl/tb/tb_pkg_arith.sv (§9.2.2 p.28).

  // round(r / step) for r in [-255, 255].
  //   step 3: sign(r) * ((|r| * 171 + 256) >> 9), exact for all 511 inputs,
  //           no ties. §9.2.2 p.28.
  //   step 4: sign(r) * ((|r| + 1) >> 2); a tie (|r| = 2, 6, ...) rounds toward
  //           zero, which avoids a +1/-1 limit cycle on flat areas.
  //           §5 p.8; §9.2.2 p.28; decision 29 (PROPOSED) p.4.
  //           (Figure 33 on p.28 showed "(|r|+2)>>2" up to v0.3; corrected
  //           to (|r|+1)>>2 in v0.3.1.)
  //   lossless / raw: pass r through. §9.2.2 p.28.
  function automatic logic signed [8:0] quantize(input logic signed [9:0] r, input step_e step);
    logic [9:0]  a, a1;
    logic [17:0] p3;
    logic [8:0]  mag;
    // explicit widths, no size casts (Yosys cannot elaborate the casts here)
    a   = r[9] ? -r : r;                                      // |r|, 0..255
    p3  = {8'd0, a} * 18'd171 + 18'd256;
    a1  = a + 10'd1;
    unique case (step)
      STEP_3:  mag = p3[17:9];                                // (|r|*171 + 256) >> 9
      STEP_4:  mag = {1'b0, a1[9:2]};                         // (|r| + 1) >> 2: tie (|r| = 2) toward zero
      default: mag = a[8:0];                                  // lossless / raw
    endcase
    quantize = r[9] ? -$signed({1'b0, mag[7:0]}) : $signed({1'b0, mag[7:0]});   // no 'return': Yosys reads this
  endfunction

  // x_hat = clip(p + q * step, 0, 255): the reconstructed pixel, which becomes
  // the next prediction p. Encoder and decoder call the same function, so they
  // agree bit for bit. §5 p.8; §9.2.2 p.28; §9.3.5 p.32.
  // (In lossless mode the decoder adds with 8-bit wrap-around instead of
  // clipping, §5 p.8 and §9.3.5 p.32; that is done in dec_invpq, not here.)
  function automatic logic [7:0] reconstruct(input logic [7:0] p, input logic signed [8:0] q, input step_e step);
    logic signed [11:0] v;
    unique case (step)
      STEP_3:  v = $signed({4'b0, p}) + 12'(q) * 12'sd3;
      STEP_4:  v = $signed({4'b0, p}) + (12'(q) <<< 2);
      default: v = $signed({4'b0, p}) + 12'(q);
    endcase
    if (v < 0)        reconstruct = 8'd0;
    else if (v > 255) reconstruct = 8'd255;
    else              reconstruct = v[7:0];
  endfunction

endpackage
