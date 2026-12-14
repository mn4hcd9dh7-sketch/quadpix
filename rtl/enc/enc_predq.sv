// ============================================================================
// enc_predq.sv - stage E1: closed-loop predictor + quantizer
// Spec: arch_spec §5, §9.2.2; uarch Table 1 (E1); critical path 1
//                                                       status: DONE, tested (tb_enc_front)
//   p   = 0 if first column or predictor off, else x^ of the previous pixel
//   r   = x - p                       (10-bit signed, -255..255)
//   q   = quantize(r, step)           (quadpix_pkg, shared with the decoder)
//   x^  = reconstruct(p, q, step)     = clip(p + q*s, 0, 255)
//   sym = q mod 256                   (the value the RLE / Huffman stages code)
// Raw mode: predictor forced off and q = r = x, so sym = x (one byte/pixel).
//
// The p register is the 1-cycle feedback loop: it cannot be pipelined. If
// step 3 misses 200 MHz, see the options in explainers/quadpix_study.html C6.
// Handshake: valid/ready (spec §8.4), throttled by ce.
// ============================================================================
module enc_predq
  import quadpix_pkg::*;
(
  input  logic       clk,
  input  logic       rst_n,
  input  logic       ce,
  input  step_e      step,         // quasi-static for the frame
  input  logic       pred,
  // in: one pixel per transfer
  input  logic       in_valid,
  output logic       in_ready,
  input  logic [7:0] in_px,
  input  logic       in_first_col,
  input  logic       in_last,
  // out: one symbol per transfer
  output logic       out_valid,
  input  logic       out_ready,
  output logic [7:0] out_sym,
  output logic [7:0] out_xhat,     // reconstructed pixel (= what the decoder rebuilds)
  output logic       out_last
);
  logic [7:0] p_reg;
  wire use_pred = pred && (step != STEP_RAW);

  // combinational E1 datapath (critical path 1). Continuous assignments, not
  // always_comb: Icarus can re-trigger an always_comb that writes and reads
  // the same variable and hang at zero delay (seen in dec_invpq).
  wire [7:0]        p  = (use_pred && !in_first_col) ? p_reg : 8'd0;
  wire signed [9:0] r  = $signed({2'b00, in_px}) - $signed({2'b00, p});
  wire signed [8:0] q  = quantize(r, step);
  wire [7:0]        xh = reconstruct(p, q, step);

  wire advance = ce && (!out_valid || out_ready);
  assign in_ready = advance;

  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin
      out_valid <= 1'b0;
      p_reg     <= '0;
      out_sym   <= '0;
      out_xhat  <= '0;
      out_last  <= 1'b0;
    end else if (advance) begin
      out_valid <= in_valid;
      if (in_valid) begin
        out_sym  <= q[7:0];
        out_xhat <= xh;
        out_last <= in_last;
        p_reg    <= xh;            // next prediction (ignored on a first column)
      end
    end
endmodule
