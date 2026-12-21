// ============================================================================
// clock_gate.sv - glitch-free clock gate (latch + AND), replaceable cell
// Spec: arch_spec §8.8.1 (P8), decision 4 (target not decided: keep the
//       technology-specific cell in one small wrapper)           status: DONE
//
// Default (no define): behavioural latch + AND, fine for simulation and for
// an ASIC flow that maps it to the library ICG.
//   `define QPX_ASIC_ICG  -> TODO: instantiate the library ICG cell here
//                            (e.g. a CKLNQD* / ICGx cell; name from the PDK).
//   `define QPX_FPGA      -> clock passes through; the enable must then be
//                            used as a clock ENABLE instead (see clk_ctrl).
// test_en forces the clock on during scan test (tie to 0 if unused).
// ============================================================================
module clock_gate (
  input  logic clk,
  input  logic en,
  input  logic test_en,
  output logic gclk
);
`ifdef QPX_FPGA
  assign gclk = clk;                       // gating done with clock enables on FPGA
`elsif QPX_ASIC_ICG
  // TODO: replace with the PDK integrated clock-gating cell, e.g.
  //   <ICG_CELL> u_icg (.CP(clk), .E(en), .TE(test_en), .Q(gclk));
  initial $fatal(1, "clock_gate: QPX_ASIC_ICG selected but no ICG cell instantiated");
`else
  logic en_lat;
  always_latch
    if (!clk) en_lat = en | test_en;       // transparent while clk is low
  assign gclk = clk & en_lat;
`endif
endmodule
