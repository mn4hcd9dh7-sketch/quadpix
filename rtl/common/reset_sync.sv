// ============================================================================
// reset_sync.sv - asynchronous assert, synchronous de-assert reset
// Spec: design rule 4 (rtl/README.md): one reset synchronizer per clock,
//       even while there is only one clock.                     status: DONE
//
// rst_n_in may come from any domain (pin, soft reset). The output goes low
// immediately and comes back high only on a clock edge of clk, 2 cycles after
// the input is released, so no flop sees a reset release near its clock edge.
// ============================================================================
module reset_sync (
  input  logic clk,
  input  logic rst_n_in,
  output logic rst_n_out
);
  (* ASYNC_REG = "TRUE" *) logic r1, r2;

  always_ff @(posedge clk or negedge rst_n_in)
    if (!rst_n_in) {r2, r1} <= 2'b00;
    else           {r2, r1} <= {r1, 1'b1};

  assign rst_n_out = r2;
endmodule
