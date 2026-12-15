// ============================================================================
// enc_ctrl.sv - encoder control FSM, configuration latch, errors, cycle counter
// Spec: arch_spec §7.1, §7.7, §7.9, §9.2.7 (Figure: enc_fsm); decisions #5
//       (one image per START), #9 (cycle counters)      status: SKELETON - to write
// ---------------------------------------------------------------------------
// WHAT TO WRITE HERE
//  States: IDLE -> HEADER -> STREAM -> FLUSH -> DONE, and ERROR from any
//  active state. (HEADER/FLUSH may be handled inside enc_pack; then the FSM
//  only waits for enc_pack's 'done'.)
//  1. IDLE: on 'start' (aclk pulse from quadpix_cdc) latch step, pred, width,
//     height into *_q (the APB values are quasi-static: safe to sample now).
//     Check config: width == 0, height == 0 -> ERROR with ERR_ENC_BAD_CONFIG.
//     Otherwise pulse 'frame_start' to the datapath (clears counters, makes
//     enc_pack write the header) and go busy.
//  2. STREAM: wait for enc_pack 'done' -> DONE. On err_no_sof / err_size from
//     enc_unpack -> ERROR with code 2 / 1.
//  3. DONE: busy = 0, done = 1; the next 'start' begins a new frame.
//     ERROR: err = 1, err_code held; left ONLY by the engine reset (soft
//     reset), never by 'start' (spec Figure 36): the pipeline still holds part
//     of the bad frame and would mix it into the next one (uarch R9). The
//     register file already rejects START while ERR is set.
//     'start' is a single pulse that ignores ce: store it in start_pend.
//  4. cycles: count enabled cycles (ce = 1) from start to done; hold after.
//  5. npix = width_q * height_q (32-bit), computed once at start (one
//     multiplier, or a few cycles of shift/add - it is off the critical path).
//  6. Soft reset is handled by the engine reset (quadpix_clk_ctrl), not here.
// Full state table: docs/uarch_spec.pdf §3.6 (states IDLE, SETUP, RUN, DONE, ERROR).
// HOW TO TEST
//  - inside tb_quadpix_enc.sv: start/done sequence, bad config, missing SOF,
//    early/late TLAST, a second frame after DONE and after ERROR.
// ============================================================================
module enc_ctrl
  import quadpix_pkg::*;
(
  input  logic        clk,
  input  logic        rst_n,
  input  logic        ce,
  input  logic        start,
  // configuration from the register file (quasi-static)
  input  step_e       cfg_step,
  input  logic        cfg_pred,
  input  logic [15:0] cfg_width,
  input  logic [15:0] cfg_height,
  // latched configuration to the datapath
  output step_e       step_q,
  output logic        pred_q,
  output logic [15:0] width_q,
  output logic [15:0] height_q,
  output logic [31:0] npix_q,
  output logic        frame_start,    // 1-cycle pulse: datapath clears, header first
  // events from the datapath
  input  logic        err_no_sof,
  input  logic        err_size,
  input  logic        pack_done,
  // status (levels, aclk)
  output logic        busy,
  output logic        done,
  output logic        err,
  output err_e        err_code,
  output logic [31:0] cycles
);
  // TODO: implement the FSM (see the notes above). Safe idle values for now.
  assign step_q      = STEP_LOSSLESS;
  assign pred_q      = 1'b0;
  assign width_q     = '0;
  assign height_q    = '0;
  assign npix_q      = '0;
  assign frame_start = 1'b0;
  assign busy        = 1'b0;
  assign done        = 1'b0;
  assign err         = 1'b0;
  assign err_code    = ERR_NONE;
  assign cycles      = '0;
  wire unused_ok = &{1'b0, clk, rst_n, ce, start, cfg_step, cfg_pred, cfg_width, cfg_height,
                     err_no_sof, err_size, pack_done};
endmodule
