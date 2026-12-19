// ============================================================================
// dec_pack.sv - stage D4: pixels -> 32-bit beats with TUSER, TLAST, TKEEP
// Spec: arch_spec §8.2.3-8.2.4, §9.3.6; decision 13 (TKEEP on all ports); uarch_spec §4.5
//                                                       status: DONE, tested (tb_quadpix_dec)
// Registers : part[23:0] (pixels 0..2 of the beat being built), n (pixels in it),
//             has_first (the beat holds the frame's first pixel),
//             output beat: out_valid, out_data, out_keep, out_last, out_user
// Rule      : pixel 0 of a beat in tdata[7:0] (same order as enc_unpack reads it).
//             A beat is finished on its 4th pixel or on the pixel with in_last:
//             keep = (1 << pixels) - 1, last = in_last, user = it holds the first pixel.
//             in_ready = ce && (!out_valid || out_ready): one pixel per clock while the
//             output FIFO takes a beat every 4 clocks.
//             The FIFO write is gated with ce in quadpix_dec (uarch R1).
// ============================================================================
module dec_pack (
  input  logic        clk,
  input  logic        rst_n,
  input  logic        ce,
  input  logic        in_valid,
  output logic        in_ready,
  input  logic [7:0]  in_px,
  input  logic        in_first,
  input  logic        in_last,
  output logic        out_valid,
  input  logic        out_ready,
  output logic [31:0] out_data,
  output logic [3:0]  out_keep,
  output logic        out_last,
  output logic        out_user
);
  logic [23:0] part;
  logic [1:0]  n;
  logic        has_first;

  assign in_ready = ce && (!out_valid || out_ready);
  wire take   = in_valid && in_ready;
  wire finish = (n == 2'd3) || in_last;
  wire [31:0] beat = ({8'd0, part} & ~(32'hFF << (8 * n))) | ({24'd0, in_px} << (8 * n));

  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin
      part <= '0; n <= '0; has_first <= 1'b0;
      out_valid <= 1'b0; out_data <= '0; out_keep <= '0; out_last <= 1'b0; out_user <= 1'b0;
    end else if (ce) begin
      if (out_valid && out_ready) out_valid <= 1'b0;
      if (take) begin
        if (finish) begin
          out_valid <= 1'b1;
          out_data  <= beat;
          out_keep  <= 4'((5'd2 << n) - 5'd1);             // (1 << (n+1)) - 1
          out_last  <= in_last;
          out_user  <= has_first || in_first;
          part <= '0; n <= '0; has_first <= 1'b0;
        end else begin
          part <= beat[23:0];
          n <= n + 2'd1;
          if (in_first) has_first <= 1'b1;
        end
      end
    end
endmodule
