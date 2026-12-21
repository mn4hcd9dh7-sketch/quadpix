// ============================================================================
// quadpix_enc.sv - encoder engine: E0 unpack -> E1 predq -> E2 rle -> E3 huff
//                  -> E4/E5 pack, plus enc_ctrl
// Spec: arch_spec §9.2 (Figure 2 block diagram); uarch §2
//                                                       status: WIRED (stages: see each file)
// Runs on the engine clock with clock enable ce (throttle and on/off, see
// quadpix_clk_ctrl). The stream FIFOs are NOT inside: quadpix_top places one
// at each port (design rule 1, decision 2026-12-05 #1 / ASYNC_AXI).
// ============================================================================
module quadpix_enc
  import quadpix_pkg::*;
#(
  parameter ROM_DIR = "../matlab/accel/"
) (
  input  logic        clk,
  input  logic        rst_n,
  input  logic        ce,
  input  logic        start,             // aclk pulse (from quadpix_cdc)
  input  step_e       cfg_step,          // quasi-static, sampled at start
  input  logic        cfg_pred,
  input  logic [15:0] cfg_width,
  input  logic [15:0] cfg_height,
  // pixels in (from the input stream FIFO)
  input  logic        s_valid,
  output logic        s_ready,
  input  logic [31:0] s_data,
  input  logic [3:0]  s_keep,
  input  logic        s_last,
  input  logic        s_user,
  // stream out (to the output stream FIFO)
  output logic        m_valid,
  input  logic        m_ready,
  output logic [31:0] m_data,
  output logic [3:0]  m_keep,
  output logic        m_last,
  // status / results
  output logic        busy,
  output logic        done,
  output logic        err,
  output err_e        err_code,
  output logic        expanded,
  output logic [31:0] out_bytes,
  output logic [31:0] cycles
);
  step_e       step_q;
  logic        pred_q, frame_start, err_no_sof, err_size, pack_done;
  logic [15:0] width_q, height_q;
  logic [31:0] npix_q;
  wire         raw = (step_q == STEP_RAW);

  enc_ctrl u_ctrl (
    .clk, .rst_n, .ce, .start, .cfg_step, .cfg_pred, .cfg_width, .cfg_height,
    .step_q, .pred_q, .width_q, .height_q, .npix_q, .frame_start,
    .err_no_sof, .err_size, .pack_done, .busy, .done, .err, .err_code, .cycles);

  // E0 -> E1
  logic       px_valid, px_ready, px_first_col, px_last; logic [7:0] px;
  enc_unpack u_unpack (
    .clk, .rst_n, .ce, .start(frame_start), .width(width_q), .npix(npix_q),
    .in_valid(s_valid), .in_ready(s_ready), .in_data(s_data), .in_keep(s_keep),
    .in_last(s_last), .in_user(s_user),
    .out_valid(px_valid), .out_ready(px_ready), .out_px(px),
    .out_first_col(px_first_col), .out_last(px_last), .err_no_sof, .err_size);

  // E1 -> E2
  logic       q_valid, q_ready, q_last; logic [7:0] q_sym, q_xhat;
  enc_predq u_predq (
    .clk, .rst_n, .ce, .step(step_q), .pred(pred_q),
    .in_valid(px_valid), .in_ready(px_ready), .in_px(px), .in_first_col(px_first_col), .in_last(px_last),
    .out_valid(q_valid), .out_ready(q_ready), .out_sym(q_sym), .out_xhat(q_xhat), .out_last(q_last));

  // E2 -> E3
  logic       r_valid, r_ready, r_last; logic [7:0] r_val; logic [8:0] r_len;
  enc_rle u_rle (
    .clk, .rst_n, .ce, .raw,
    .in_valid(q_valid), .in_ready(q_ready), .in_sym(q_sym), .in_last(q_last),
    .out_valid(r_valid), .out_ready(r_ready), .out_val(r_val), .out_len(r_len), .out_last(r_last));

  // E3 -> E4/E5
  logic        h_valid, h_ready, h_last; logic [3:0] h_lenV, h_lenC; logic [14:0] h_codeV, h_codeC;
  enc_huff #(.ROM_DIR(ROM_DIR)) u_huff (
    .clk, .rst_n, .ce, .pred(pred_q), .raw,
    .in_valid(r_valid), .in_ready(r_ready), .in_val(r_val), .in_len(r_len), .in_last(r_last),
    .out_valid(h_valid), .out_ready(h_ready), .out_lenV(h_lenV), .out_codeV(h_codeV),
    .out_lenC(h_lenC), .out_codeC(h_codeC), .out_last(h_last));

  // The FIFO takes a word on every clock it sees valid & ready, so the write is
  // gated with ce here; inside the engine ce is already in every in_ready (uarch R1).
  wire pk_valid;
  assign m_valid = pk_valid & ce;

  enc_pack u_pack (
    .clk, .rst_n, .ce, .start(frame_start), .step_code(step_q), .pred(pred_q),
    .width(width_q), .height(height_q), .npix(npix_q),
    .in_valid(h_valid), .in_ready(h_ready), .in_lenV(h_lenV), .in_codeV(h_codeV),
    .in_lenC(h_lenC), .in_codeC(h_codeC), .in_last(h_last),
    .out_valid(pk_valid), .out_ready(m_ready), .out_data(m_data), .out_keep(m_keep), .out_last(m_last),
    .out_bytes, .expanded, .done(pack_done));

  wire unused_ok = &{1'b0, q_xhat};             // q_xhat: debug / trace only
endmodule
