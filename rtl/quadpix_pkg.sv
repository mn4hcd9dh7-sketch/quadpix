// ============================================================================
// quadpix_pkg.sv - shared parameters, register map, codes and arithmetic
// QuadPix image compression accelerator (project 11093)
// Source of truth: docs/arch_spec.html (QuadPix-ARCH-001 v0.3); see rtl/README.md
// ============================================================================
package quadpix_pkg;

  // ---------------- datapath parameters ----------------
  parameter int PIXEL_W    = 8;      // pixel depth (only 8 supported)
  parameter int AXIS_W     = 32;     // AXI4-Stream data width
  parameter int PIX_PER_BT = AXIS_W / PIXEL_W;
  parameter int MAX_CODE_W = 15;     // longest Huffman code word
  parameter int RUN_MAX    = 256;    // longest run
  parameter int FIFO_DEPTH = 64;     // one FIFO per stream port (spec v0.3, decision 6)
  parameter bit ASYNC_AXI  = 1'b0;   // 1 = asynchronous stream FIFOs, separate core clock (spec §8.7.4)

  // ---------------- stream header ----------------
  parameter logic [7:0] HDR_MAGIC0  = 8'h51;  // 'Q'
  parameter logic [7:0] HDR_MAGIC1  = 8'h50;  // 'P'
  parameter logic [7:0] HDR_VERSION = 8'd2;
  parameter int         HDR_BYTES   = 8;

  // mode byte: [1:0] step code, [2] predictor enable, [7:3] reserved
  typedef enum logic [1:0] {
    STEP_LOSSLESS = 2'd0,   // step 1, max error 0
    STEP_3        = 2'd1,   // max error 1
    STEP_4        = 2'd2,   // max error 2
    STEP_RAW      = 2'd3    // stored, no compression
  } step_e;

  // ---------------- APB register offsets (byte addresses) ----------------
  parameter logic [11:0] REG_ID            = 12'h000;
  parameter logic [11:0] REG_CTRL          = 12'h004;
  parameter logic [11:0] REG_ENC_MODE      = 12'h008;
  parameter logic [11:0] REG_ENC_SIZE      = 12'h00C;
  parameter logic [11:0] REG_CLK_DIV       = 12'h010;
  parameter logic [11:0] REG_STATUS        = 12'h014;
  parameter logic [11:0] REG_ENC_OUT_BYTES = 12'h018;
  parameter logic [11:0] REG_DEC_SIZE      = 12'h01C;
  parameter logic [11:0] REG_DEC_MODE      = 12'h020;
  parameter logic [11:0] REG_IRQ_EN        = 12'h024;
  parameter logic [11:0] REG_IRQ_STATUS    = 12'h028;
  parameter logic [11:0] REG_ENC_CYCLES    = 12'h02C;
  parameter logic [11:0] REG_DEC_CYCLES    = 12'h030;

  parameter logic [31:0] ID_VALUE = {16'h5150, 8'd0, 8'd3};   // 'QP', v0.3

  // CTRL bits
  parameter int CTRL_ENC_EN    = 0;
  parameter int CTRL_DEC_EN    = 1;
  parameter int CTRL_ENC_START = 2;
  parameter int CTRL_DEC_START = 3;
  parameter int CTRL_ENC_SRST  = 4;
  parameter int CTRL_DEC_SRST  = 5;

  // STATUS bits
  parameter int ST_ENC_BUSY     = 0;
  parameter int ST_ENC_DONE     = 1;
  parameter int ST_ENC_ERR      = 2;
  parameter int ST_ENC_GATED    = 3;
  parameter int ST_DEC_BUSY     = 4;
  parameter int ST_DEC_DONE     = 5;
  parameter int ST_DEC_ERR      = 6;
  parameter int ST_DEC_GATED    = 7;
  parameter int ST_ENC_EXPANDED = 8;
  parameter int ST_CFG_IGNORED  = 9;
  // [19:16] ENC_ERR_CODE, [23:20] DEC_ERR_CODE

  // IRQ_EN / IRQ_STATUS bits
  parameter int IRQ_ENC_DONE    = 0;
  parameter int IRQ_ENC_ERR     = 1;
  parameter int IRQ_DEC_DONE    = 2;
  parameter int IRQ_DEC_ERR     = 3;
  parameter int IRQ_CFG_IGNORED = 4;

  // ---------------- error codes ----------------
  typedef enum logic [3:0] {
    ERR_NONE              = 4'd0,
    ERR_ENC_SIZE_MISMATCH = 4'd1,
    ERR_ENC_NO_SOF        = 4'd2,
    ERR_ENC_BAD_CONFIG    = 4'd3,
    ERR_DEC_BAD_MAGIC     = 4'd8,
    ERR_DEC_BAD_VERSION   = 4'd9,
    ERR_DEC_BAD_MODE      = 4'd10,
    ERR_DEC_BAD_CODE      = 4'd11,
    ERR_DEC_RUN_OVERFLOW  = 4'd12,
    ERR_DEC_TRUNCATED     = 4'd13
  } err_e;

  // ---------------- shared arithmetic (encoder E1 and decoder D3) ----------------
  // round(r / step) for r in [-255, 255]. Step 3 has no ties; step 4 rounds a tie (|r| = 2, 6, ...) toward zero.
  // Step 3 uses an exact multiply-shift: verified for all 511 inputs.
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

  // x_hat = clip(p + q * step, 0, 255)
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
