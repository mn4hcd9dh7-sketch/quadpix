// ============================================================================
// quadpix_clk_ctrl.sv - on/off, speed throttle and soft resets  (aclk domain)
// Spec: arch_spec §7.5-7.6, §8.8 (P8), §9.1.4; decision 4 (technology-neutral)
//                                                       status: WRITTEN, untested
// Throttle: counter 0..N (N = CLK_DIV), ce_thr = (cnt == 0): engines advance on
//           1 of every N+1 aclk cycles. CLK_DIV only changes while idle.
// On/off  : default build = clock ENABLE (enc_ce = ce_thr & enc_en). This is
//           safe in simulation and on FPGA. `define QPX_GATE_CLOCKS for a real
//           ICG per engine (ASIC power saving): then enc_clk is the gated clock
//           and enc_ce = ce_thr.
//           Why not gate by default: a flop on a gated clock samples aclk-flop
//           outputs one delta later in simulation (race), and the FPGA flow
//           discourages logic clocks. Switch it on once the ASIC flow is chosen
//           and the CDC/STA checks are in place.
// Soft reset: a pulse from CTRL.ENC_SRST asserts the engine reset immediately
//           (async) and releases it 2 engine-clock cycles later (reset_sync).
//           The register file is not reset.
// ============================================================================
module quadpix_clk_ctrl (
  input  logic       aclk,
  input  logic       aresetn,       // already synchronized to aclk
  input  logic       test_en,       // scan: forces gated clocks on (tie 0)
  input  logic       enc_en,        // synchronized CTRL.ENC_EN
  input  logic       dec_en,
  input  logic [3:0] clk_div,       // quasi-static
  input  logic       enc_srst,      // aclk pulses
  input  logic       dec_srst,
  output logic       enc_clk,       // engine clocks (= aclk unless QPX_GATE_CLOCKS)
  output logic       dec_clk,
  output logic       enc_ce,        // engine clock enables
  output logic       dec_ce,
  output logic       enc_rst_n,
  output logic       dec_rst_n,
  output logic       enc_gated,     // status
  output logic       dec_gated
);
  // ---------------- throttle ----------------
  logic [3:0] cnt;
  always_ff @(posedge aclk or negedge aresetn)
    if (!aresetn)            cnt <= '0;
    else if (cnt >= clk_div) cnt <= '0;
    else                     cnt <= cnt + 1'b1;
  wire ce_thr = (cnt == 4'd0);

  // ---------------- on / off ----------------
`ifdef QPX_GATE_CLOCKS
  clock_gate u_cg_enc (.clk(aclk), .en(enc_en), .test_en(test_en), .gclk(enc_clk));
  clock_gate u_cg_dec (.clk(aclk), .en(dec_en), .test_en(test_en), .gclk(dec_clk));
  assign enc_ce = ce_thr;
  assign dec_ce = ce_thr;
`else
  assign enc_clk = aclk;
  assign dec_clk = aclk;
  assign enc_ce  = ce_thr & enc_en;
  assign dec_ce  = ce_thr & dec_en;
  wire unused_te = test_en;
`endif
  assign enc_gated = ~enc_en;
  assign dec_gated = ~dec_en;

  // ---------------- soft resets ----------------
  logic enc_srst_q, dec_srst_q;                 // flop outputs: glitch-free reset sources
  always_ff @(posedge aclk or negedge aresetn)
    if (!aresetn) {enc_srst_q, dec_srst_q} <= 2'b00;
    else          {enc_srst_q, dec_srst_q} <= {enc_srst, dec_srst};

  reset_sync u_rs_enc (.clk(enc_clk), .rst_n_in(aresetn & ~enc_srst_q), .rst_n_out(enc_rst_n));
  reset_sync u_rs_dec (.clk(dec_clk), .rst_n_in(aresetn & ~dec_srst_q), .rst_n_out(dec_rst_n));
endmodule
