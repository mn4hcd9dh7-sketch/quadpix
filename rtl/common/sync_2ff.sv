// ============================================================================
// sync_2ff.sv - two-flip-flop synchronizer for single-bit LEVELS
// Spec: arch_spec §8.7.1 (P7)                                   status: DONE
//
// Use only for single-bit signals that stay stable for several destination
// cycles (BUSY, DONE, ERR, GATED, EN). Never for pulses (use toggle_sync) and
// never bit-by-bit for a multi-bit value (bits may arrive in different cycles).
//
// Synthesis notes:
//  - keep both flops next to each other (ASIC: dont_touch / FPGA: ASYNC_REG)
//  - constrain the input with set_max_delay / set_false_path (no timing on d)
// ============================================================================
module sync_2ff #(
  parameter bit RESET_VAL = 1'b0
) (
  input  logic clk,      // destination clock
  input  logic rst_n,    // destination reset (async assert)
  input  logic d,        // from the other clock domain
  output logic q         // synchronized, 2 cycles later
);
  (* ASYNC_REG = "TRUE" *) logic meta, sync;

  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) {sync, meta} <= {2{RESET_VAL}};
    else        {sync, meta} <= {meta, d};

  assign q = sync;
endmodule
