// ============================================================================
// dec_ctrl.sv - decoder control FSM, header results, errors, cycle counter
// Spec: arch_spec §7.2, §7.7, §9.3.7 (Figure: dec_fsm); Integration Guide §5.4
//                                                       status: SKELETON - to write
// ---------------------------------------------------------------------------
// WHAT TO WRITE HERE
//  States: IDLE -> HEADER -> DECODE -> DONE, and ERROR.
//  1. IDLE: on 'start' pulse 'frame_start' (clears the datapath) -> HEADER.
//  2. HEADER: wait for dec_bitread hdr_valid; latch width, height, mode into
//     res_* (read by software through DEC_SIZE / DEC_MODE after DONE);
//     compute npix = W * H; decode the mode byte: step = mode[1:0],
//     pred = mode[2]. -> DECODE.
//  3. DECODE: wait for the output beat with TLAST to be accepted (from
//     dec_pack / the output FIFO side) -> DONE.
//  4. Any err_valid from dec_bitread / dec_huff, or dec_runexp err_overflow
//     -> ERROR, keep the FIRST error code.
//     OPEN (decisions 2026-12-05, "still open"): after an error, drain the
//     input to TLAST so the DMA is not left hanging? Proposal: yes.
//  5. busy/done/err levels and cycles exactly as in enc_ctrl. ERROR is left
//     only by the engine reset, never by 'start' (spec Figure 39, uarch R9).
//  6. go = 1 in DECODE only (dec_huff decodes nothing before the header is in).
//  Full description: docs/uarch_spec.pdf §4.6.
// HOW TO TEST
//  - inside tb_quadpix_dec.sv: every vector case end to end, then corrupted
//    streams: bad magic, bad version, reserved mode bits, a flipped payload
//    bit (bad code or run overflow), a stream cut short (truncated).
// ============================================================================
module dec_ctrl
  import quadpix_pkg::*;
(
  input  logic        clk,
  input  logic        rst_n,
  input  logic        ce,
  input  logic        start,
  output logic        frame_start,
  // header from dec_bitread
  input  logic        hdr_valid,
  input  logic [15:0] hdr_width,
  input  logic [15:0] hdr_height,
  input  logic [7:0]  hdr_mode,
  // decoded frame settings to the datapath
  output step_e       step_q,
  output logic        pred_q,
  output logic [15:0] width_q,
  output logic [31:0] npix_q,
  output logic        go,             // DECODE state: dec_huff may run
  // events
  input  logic        err_bitread,  input err_e err_bitread_code,
  input  logic        err_huff,     input err_e err_huff_code,
  input  logic        err_overflow,
  input  logic        last_out,       // output beat with TLAST accepted
  // status / results (aclk; res_* stable while done or err)
  output logic        busy,
  output logic        done,
  output logic        err,
  output err_e        err_code,
  output logic [15:0] res_width,
  output logic [15:0] res_height,
  output logic [7:0]  res_mode,
  output logic [31:0] cycles
);
  // TODO: implement the FSM (see the notes above). Safe idle values for now.
  assign frame_start = 1'b0;
  assign step_q      = STEP_LOSSLESS;
  assign pred_q      = 1'b0;
  assign width_q     = '0;
  assign npix_q      = '0;
  assign go          = 1'b0;
  assign busy        = 1'b0;
  assign done        = 1'b0;
  assign err         = 1'b0;
  assign err_code    = ERR_NONE;
  assign res_width   = '0;
  assign res_height  = '0;
  assign res_mode    = '0;
  assign cycles      = '0;
  wire unused_ok = &{1'b0, clk, rst_n, ce, start, hdr_valid, hdr_width, hdr_height, hdr_mode,
                     err_bitread, err_bitread_code, err_huff, err_huff_code, err_overflow, last_out};
endmodule
