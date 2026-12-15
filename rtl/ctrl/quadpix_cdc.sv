// ============================================================================
// quadpix_cdc.sv - every pclk <-> core-clock crossing, in one place
// Spec: arch_spec §8.7 (P7), §9.1.3; uarch_spec §5.2; decisions 2026-12-05 #1
//                                                       status: WRITTEN, tested (tb_ctrl)
// pclk -> core : toggle_sync for the four pulses, sync_2ff for the EN levels
// core -> pclk : sync_2ff for every status LEVEL (what STATUS shows), plus
//                toggle_sync for the four EVENTS "done rose" / "err rose".
//                The events set IRQ_STATUS and end a pending START. A level
//                alone is not enough: a tiny frame can keep DONE low for less
//                than one pclk period, so its edge can be missed (uarch R7).
// Not crossed (quasi-static, spec §8.7.3): MODE, SIZE, CLK_DIV (stable while
// busy, sampled at START) and the res_* results (stable while DONE/ERR).
// Three-clock extension (spec §8.7.4): unchanged; aclk is then the core clock.
// ============================================================================
module quadpix_cdc (
  input  logic pclk,  input logic presetn,
  input  logic aclk,  input logic aresetn,         // core clock and reset
  // pclk -> core
  input  logic p_enc_start, p_dec_start, p_enc_srst, p_dec_srst,   // pulses
  input  logic p_enc_en,    p_dec_en,                               // levels
  output logic a_enc_start, a_dec_start, a_enc_srst, a_dec_srst,
  output logic a_enc_en,    a_dec_en,
  // core -> pclk: levels
  input  logic a_enc_busy, a_enc_done, a_enc_err, a_enc_gated, a_enc_expanded,
  input  logic a_dec_busy, a_dec_done, a_dec_err, a_dec_gated,
  output logic p_enc_busy, p_enc_done, p_enc_err, p_enc_gated, p_enc_expanded,
  output logic p_dec_busy, p_dec_done, p_dec_err, p_dec_gated,
  // core -> pclk: events (one pclk pulse per rising edge of done / err)
  output logic p_enc_done_ev, p_enc_err_ev, p_dec_done_ev, p_dec_err_ev
);
  toggle_sync u_enc_start (.src_clk(pclk), .src_rst_n(presetn), .src_pulse(p_enc_start), .dst_clk(aclk), .dst_rst_n(aresetn), .dst_pulse(a_enc_start));
  toggle_sync u_dec_start (.src_clk(pclk), .src_rst_n(presetn), .src_pulse(p_dec_start), .dst_clk(aclk), .dst_rst_n(aresetn), .dst_pulse(a_dec_start));
  toggle_sync u_enc_srst  (.src_clk(pclk), .src_rst_n(presetn), .src_pulse(p_enc_srst),  .dst_clk(aclk), .dst_rst_n(aresetn), .dst_pulse(a_enc_srst));
  toggle_sync u_dec_srst  (.src_clk(pclk), .src_rst_n(presetn), .src_pulse(p_dec_srst),  .dst_clk(aclk), .dst_rst_n(aresetn), .dst_pulse(a_dec_srst));

  sync_2ff u_enc_en (.clk(aclk), .rst_n(aresetn), .d(p_enc_en), .q(a_enc_en));
  sync_2ff u_dec_en (.clk(aclk), .rst_n(aresetn), .d(p_dec_en), .q(a_dec_en));

  sync_2ff u_s0 (.clk(pclk), .rst_n(presetn), .d(a_enc_busy),     .q(p_enc_busy));
  sync_2ff u_s1 (.clk(pclk), .rst_n(presetn), .d(a_enc_done),     .q(p_enc_done));
  sync_2ff u_s2 (.clk(pclk), .rst_n(presetn), .d(a_enc_err),      .q(p_enc_err));
  sync_2ff u_s3 (.clk(pclk), .rst_n(presetn), .d(a_enc_gated),    .q(p_enc_gated));
  sync_2ff u_s4 (.clk(pclk), .rst_n(presetn), .d(a_enc_expanded), .q(p_enc_expanded));
  sync_2ff u_s5 (.clk(pclk), .rst_n(presetn), .d(a_dec_busy),     .q(p_dec_busy));
  sync_2ff u_s6 (.clk(pclk), .rst_n(presetn), .d(a_dec_done),     .q(p_dec_done));
  sync_2ff u_s7 (.clk(pclk), .rst_n(presetn), .d(a_dec_err),      .q(p_dec_err));
  sync_2ff u_s8 (.clk(pclk), .rst_n(presetn), .d(a_dec_gated),    .q(p_dec_gated));

  // events: rising edges in the core clock, carried as toggles
  logic [3:0] lv_q;
  wire  [3:0] lv = {a_dec_err, a_dec_done, a_enc_err, a_enc_done};
  always_ff @(posedge aclk or negedge aresetn)
    if (!aresetn) lv_q <= '0;
    else          lv_q <= lv;
  wire  [3:0] rise = lv & ~lv_q;
  logic [3:0] ev;
  for (genvar i = 0; i < 4; i++) begin : g_ev
    toggle_sync u_ev (.src_clk(aclk), .src_rst_n(aresetn), .src_pulse(rise[i]), .dst_clk(pclk), .dst_rst_n(presetn), .dst_pulse(ev[i]));
  end
  assign {p_dec_err_ev, p_dec_done_ev, p_enc_err_ev, p_enc_done_ev} = ev;
endmodule
