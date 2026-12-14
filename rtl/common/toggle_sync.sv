// ============================================================================
// toggle_sync.sv - carries a one-cycle PULSE from one clock domain to another
// Spec: arch_spec §8.7.2 (P7)                                   status: DONE
//
// src_pulse flips a toggle flop (src domain); the toggle level crosses through
// 2 flops; XOR of two successive dst stages recreates exactly one dst pulse.
// Rule: pulses must be further apart than ~3 dst cycles (true for START/SRST,
// which software writes at most once per frame).
// Latency: 2-3 dst cycles.
// ============================================================================
module toggle_sync (
  input  logic src_clk,
  input  logic src_rst_n,
  input  logic src_pulse,   // 1-cycle pulse in src_clk
  input  logic dst_clk,
  input  logic dst_rst_n,
  output logic dst_pulse    // 1-cycle pulse in dst_clk
);
  logic tgl;
  always_ff @(posedge src_clk or negedge src_rst_n)
    if (!src_rst_n)     tgl <= 1'b0;
    else if (src_pulse) tgl <= ~tgl;

  logic tgl_s, tgl_d;
  sync_2ff u_sync (.clk(dst_clk), .rst_n(dst_rst_n), .d(tgl), .q(tgl_s));

  always_ff @(posedge dst_clk or negedge dst_rst_n)
    if (!dst_rst_n) tgl_d <= 1'b0;
    else            tgl_d <= tgl_s;

  assign dst_pulse = tgl_s ^ tgl_d;
endmodule
