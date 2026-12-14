// ============================================================================
// quadpix_cdc.sv - every pclk <-> aclk crossing, in one place
// Spec: arch_spec §8.7 (P7), §9.1.3; decisions 2026-12-05 #1 (two clocks now)
//                                                       status: WRITTEN, untested
// pclk -> aclk : toggle_sync for the four pulses, sync_2ff for EN levels
// aclk -> pclk : sync_2ff for every status level
// Not crossed (quasi-static, see spec §8.7.3): MODE, SIZE, CLK_DIV (stable
// while busy, sampled at START) and the res_* results (stable while DONE/ERR).
//
// Three-clock extension (spec §8.7.4): this block is unchanged; aclk is then
// the CORE clock. The AXI <-> core crossing lives in the four stream_fifo
// instances of quadpix_top (ASYNC_AXI = 1).
// TODO: if the supervisor picks ONE clock for everything, add a parameter
//       SINGLE_CLOCK that turns every synchronizer into a wire.
// ============================================================================
module quadpix_cdc (
  input  logic pclk,  input logic presetn,
  input  logic aclk,  input logic aresetn,
  // pclk -> aclk
  input  logic p_enc_start, p_dec_start, p_enc_srst, p_dec_srst,   // pulses
  input  logic p_enc_en,    p_dec_en,                               // levels
  output logic a_enc_start, a_dec_start, a_enc_srst, a_dec_srst,
  output logic a_enc_en,    a_dec_en,
  // aclk -> pclk (levels)
  input  logic a_enc_busy, a_enc_done, a_enc_err, a_enc_gated, a_enc_expanded,
  input  logic a_dec_busy, a_dec_done, a_dec_err, a_dec_gated,
  output logic p_enc_busy, p_enc_done, p_enc_err, p_enc_gated, p_enc_expanded,
  output logic p_dec_busy, p_dec_done, p_dec_err, p_dec_gated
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
endmodule
