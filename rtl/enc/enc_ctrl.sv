// ============================================================================
// enc_ctrl.sv - encoder control FSM, configuration latch, errors, cycle counter
// Spec: arch_spec §7.1, §7.7, §7.9, §9.2.7 (Figure 36); decisions #5 (one image
//       per START), #9 (cycle counters); uarch_spec §3.6
//                                                       status: DONE, tested (tb_quadpix_enc)
// States
//   IDLE  : busy = done = err = 0.                      start -> SETUP
//   SETUP : busy = 1; config latched; npix = W * H.     W or H = 0 -> ERROR (code 3)
//                                                       else frame_start -> RUN
//   RUN   : busy = 1.                                   enc_pack done -> DONE
//                                                       err_no_sof -> ERROR (2), err_size -> ERROR (1)
//   DONE  : done = 1, results held.                     start -> SETUP
//   ERROR : err = 1, code held.                         only the engine reset leaves it
// The spec's HEADER, STREAM and FLUSH states are inside RUN (enc_pack's hdr_cnt and
// last_seen tell them apart). ERROR ignores START because the pipeline still holds
// part of the bad frame (uarch R9); the register file already rejects such a START.
// The FSM runs on every clock, not only when ce = 1, so the single-clock 'start'
// pulse is never missed (this plays the role of start_pend in uarch §3.6).
// cycles counts the enabled clocks (ce = 1) from START to DONE / ERROR.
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
  // status (levels, core clock)
  output logic        busy,
  output logic        done,
  output logic        err,
  output err_e        err_code,
  output logic [31:0] cycles
);
  typedef enum logic [2:0] {S_IDLE, S_SETUP, S_RUN, S_DONE, S_ERROR} state_e;
  state_e st;

  assign busy = (st == S_SETUP) || (st == S_RUN);
  assign done = (st == S_DONE);
  assign err  = (st == S_ERROR);

  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin
      st <= S_IDLE; step_q <= STEP_LOSSLESS; pred_q <= 1'b0; width_q <= '0; height_q <= '0;
      npix_q <= '0; frame_start <= 1'b0; err_code <= ERR_NONE; cycles <= '0;
    end else begin
      frame_start <= 1'b0;
      if (busy && ce) cycles <= cycles + 32'd1;
      unique case (st)
        S_IDLE, S_DONE:
          if (start) begin
            step_q <= cfg_step; pred_q <= cfg_pred; width_q <= cfg_width; height_q <= cfg_height;
            err_code <= ERR_NONE; cycles <= '0;
            st <= S_SETUP;
          end
        S_SETUP: begin
          npix_q <= width_q * height_q;
          if (width_q == 16'd0 || height_q == 16'd0) begin
            err_code <= ERR_ENC_BAD_CONFIG; st <= S_ERROR;
          end else begin
            frame_start <= 1'b1; st <= S_RUN;
          end
        end
        S_RUN:
          if (err_no_sof)     begin err_code <= ERR_ENC_NO_SOF;        st <= S_ERROR; end
          else if (err_size)  begin err_code <= ERR_ENC_SIZE_MISMATCH; st <= S_ERROR; end
          else if (pack_done) st <= S_DONE;
        default: ;                                   // S_ERROR: only the reset leaves it
      endcase
    end
endmodule
