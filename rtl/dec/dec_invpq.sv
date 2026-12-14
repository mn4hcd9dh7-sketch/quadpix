// ============================================================================
// dec_invpq.sv - stage D3: inverse predictor + de-quantizer
// Spec: arch_spec §5, §9.3.5; uarch Table 2 (D3)
//                                                       status: DONE, tested (tb_dec_back)
//   p = 0 at a row start, with the predictor off, or in raw mode; else the
//       previous x^ (same loop as enc_predq)
//   lossless / raw : x^ = (p + sym) mod 256      (the encoder sent r mod 256)
//   step 3 / 4     : q = sym as a signed byte (|q| <= 85), x^ = reconstruct(p, q, step)
// NOTE: lossless cannot use reconstruct(): |r| can reach 255, which does not
// fit a signed byte; the 8-bit wrap-around undoes the encoder's mod 256
// exactly (golden model quadpix_decode.m, line "x = (p + s) mod 256").
// ============================================================================
module dec_invpq
  import quadpix_pkg::*;
(
  input  logic       clk,
  input  logic       rst_n,
  input  logic       ce,
  input  step_e      step,             // from the header (quasi-static)
  input  logic       pred,
  input  logic       in_valid,
  output logic       in_ready,
  input  logic [7:0] in_sym,
  input  logic       in_first,
  input  logic       in_first_col,
  input  logic       in_last,
  output logic       out_valid,
  input  logic       out_ready,
  output logic [7:0] out_px,
  output logic       out_first,
  output logic       out_last
);
  logic [7:0] p_reg;
  wire use_pred = pred && (step != STEP_RAW);

  function automatic logic [7:0] inv(input logic [7:0] p, input logic [7:0] sym, input step_e st);
    if (st == STEP_3 || st == STEP_4) return reconstruct(p, $signed({sym[7], sym}), st);
    else                              return p + sym;          // mod 256
  endfunction

  // continuous assignments, not always_comb: Icarus re-triggers an always_comb
  // that writes and reads the same variable (p) and hangs at zero delay
  wire [7:0] p  = (use_pred && !in_first_col) ? p_reg : 8'd0;
  wire [7:0] xh = inv(p, in_sym, step);

  wire advance = ce && (!out_valid || out_ready);
  assign in_ready = advance;

  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin
      out_valid <= 1'b0; p_reg <= '0; out_px <= '0; out_first <= 1'b0; out_last <= 1'b0;
    end else if (advance) begin
      out_valid <= in_valid;
      if (in_valid) begin
        out_px <= xh; out_first <= in_first; out_last <= in_last; p_reg <= xh;
      end
    end
endmodule
