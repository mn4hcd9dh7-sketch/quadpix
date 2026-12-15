// ============================================================================
// quadpix_clk_ctrl.sv - on/off, speed throttle, soft resets, START hand-over
//                       (core clock domain)
// Spec: arch_spec §7.5-7.6, §8.8 (P8), §9.1.4; uarch_spec §5.3
//                                                       status: WRITTEN, tested (tb_ctrl)
// Throttle: counter 0..N (N = CLK_DIV), ce_thr = (cnt == 0): engines advance on
//           1 of every N+1 clocks. CLK_DIV only changes while idle.
// Enable  : enc_ce = ce_thr & enc_en in EVERY build. The stream FIFOs run on
//           the ungated core clock and hand data over only when ce = 1, so an
//           engine that is switched off can never pop or push a FIFO (uarch R8).
//           `define QPX_GATE_CLOCKS adds a real clock gate per engine (ASIC
//           power saving); the gate opens on the same edge as enc_en, so
//           enc_ce and the gated clock always agree.
// Soft reset: a pulse from CTRL.ENC_SRST asserts the engine reset at once
//           (async) and releases it 2 core clocks later (reset_sync on the
//           UNGATED clock, so the release also happens while the engine is off).
//           The register file is not reset.
// START hand-over: a START pulse that arrives while the engine is still in
//           (soft) reset is held and delivered on the first clock after the
//           release, instead of being lost (uarch R4).
// ============================================================================
module quadpix_clk_ctrl (
  input  logic       aclk,          // core clock (cclk in quadpix_top)
  input  logic       aresetn,       // already synchronized to aclk
  input  logic       test_en,       // scan: forces gated clocks on (tie 0)
  input  logic       enc_en,        // synchronized CTRL.ENC_EN
  input  logic       dec_en,
  input  logic [3:0] clk_div,       // quasi-static
  input  logic       enc_srst,      // pulses from quadpix_cdc
  input  logic       dec_srst,
  input  logic       enc_start_in,
  input  logic       dec_start_in,
  output logic       enc_start,     // START, delivered outside reset
  output logic       dec_start,
  output logic       enc_clk,       // engine clocks (= aclk unless QPX_GATE_CLOCKS)
  output logic       dec_clk,
  output logic       enc_ce,        // engine clock enables
  output logic       dec_ce,
  output logic       enc_rst_n,     // engine resets (also clear the engine's FIFOs)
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

  assign enc_ce    = ce_thr & enc_en;
  assign dec_ce    = ce_thr & dec_en;
  assign enc_gated = ~enc_en;
  assign dec_gated = ~dec_en;

  // ---------------- on / off ----------------
`ifdef QPX_GATE_CLOCKS
  clock_gate u_cg_enc (.clk(aclk), .en(enc_en), .test_en(test_en), .gclk(enc_clk));
  clock_gate u_cg_dec (.clk(aclk), .en(dec_en), .test_en(test_en), .gclk(dec_clk));
`else
  assign enc_clk = aclk;
  assign dec_clk = aclk;
  wire unused_te = test_en;
`endif

  // ---------------- soft resets ----------------
  logic enc_srst_q, dec_srst_q;                 // flop outputs: glitch-free reset sources
  always_ff @(posedge aclk or negedge aresetn)
    if (!aresetn) {enc_srst_q, dec_srst_q} <= 2'b00;
    else          {enc_srst_q, dec_srst_q} <= {enc_srst, dec_srst};

  reset_sync u_rs_enc (.clk(aclk), .rst_n_in(aresetn & ~enc_srst_q), .rst_n_out(enc_rst_n));
  reset_sync u_rs_dec (.clk(aclk), .rst_n_in(aresetn & ~dec_srst_q), .rst_n_out(dec_rst_n));

  // ---------------- START hand-over ----------------
  logic enc_hold, dec_hold;
  always_ff @(posedge aclk or negedge aresetn)
    if (!aresetn) {enc_hold, dec_hold} <= 2'b00;
    else begin
      enc_hold <= (enc_start_in | enc_hold) & ~enc_rst_n;
      dec_hold <= (dec_start_in | dec_hold) & ~dec_rst_n;
    end
  assign enc_start = (enc_start_in | enc_hold) & enc_rst_n;
  assign dec_start = (dec_start_in | dec_hold) & dec_rst_n;
endmodule
