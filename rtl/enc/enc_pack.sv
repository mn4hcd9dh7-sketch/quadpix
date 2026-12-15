// ============================================================================
// enc_pack.sv - stages E4-E5: header, bit packer, flush, TKEEP/TLAST, byte count
// Spec: arch_spec §8.9 (stream format v2), §9.2.5, §7.8 (ENC_EXPANDED);
//       uarch_spec §3.5 (equations), §3.7 (cycle trace)
//                                                       status: DONE, tested (tb_enc_pack)
// E4 register : one pair, concatenated and right-aligned:
//                 bits = (codeV << lenC) | codeC, n = lenV + lenC (<= 30; raw: 8)
// E5 registers: acc[63:0] (next stream bit in acc[63]), fill[6:0] (valid bits),
//               hdr_cnt (0, 1: header word to send; 2: payload), last_seen,
//               fin (frame complete, nothing more to send), out_bytes, expanded
// Words out   : header word 0 = {W[15:8], 8'd2, 8'h50 'P', 8'h51 'Q'}
//               header word 1 = {mode, H[7:0], H[15:8], W[7:0]}, mode = {5'b0, pred, step}
//               payload       = acc[63:32], byte-swapped so the first stream byte
//                               is in lane 0 (tdata[7:0]); bits MSB first in a byte
//               last word     = after the pair with in_last, the remaining 1..32
//                               bits, zero-padded to a byte; TKEEP = (1 << bytes) - 1
// Rules       : a pair is added only when fill' <= 31 (after the word leaving in
//               the same clock), so fill never exceeds 61 and nothing overflows.
//               A word leaves when out_valid && out_ready && ce; the FIFO write is
//               gated with ce in quadpix_enc (uarch R1).
//               'start' (frame_start from enc_ctrl) is taken on any clock, ce or not.
// Status      : out_bytes = header + payload bytes sent; expanded is STICKY
//               (out_bytes > npix + 8 at any time; out_bytes may wrap past 2^32 on
//               the largest noisy images); done = 1-clock pulse with the TLAST word.
// Timing      : critical path 3: fill -> fill' -> 64-bit shifter -> OR -> acc.
// ============================================================================
module enc_pack (
  input  logic        clk,
  input  logic        rst_n,
  input  logic        ce,
  input  logic        start,          // new frame: write the header first
  input  logic [1:0]  step_code,      // latched config, for the mode byte
  input  logic        pred,
  input  logic [15:0] width,
  input  logic [15:0] height,
  input  logic [31:0] npix,           // width * height, from enc_ctrl (for ENC_EXPANDED)
  // code words from enc_huff
  input  logic        in_valid,
  output logic        in_ready,
  input  logic [3:0]  in_lenV,
  input  logic [14:0] in_codeV,
  input  logic [3:0]  in_lenC,
  input  logic [14:0] in_codeC,
  input  logic        in_last,
  // stream words to the output FIFO
  output logic        out_valid,
  input  logic        out_ready,
  output logic [31:0] out_data,
  output logic [3:0]  out_keep,
  output logic        out_last,
  // status to enc_ctrl / registers
  output logic [31:0] out_bytes,
  output logic        expanded,
  output logic        done
);
  // ------------------------------------------------------------ registers
  logic        e4_valid, e4_last;
  logic [29:0] e4_bits;
  logic [4:0]  e4_n;
  logic [63:0] acc;
  logic [6:0]  fill;
  logic [1:0]  hdr_cnt;
  logic        last_seen, fin;

  // ------------------------------------------------------------ word out (from registers only)
  wire payload   = (hdr_cnt == 2'd2);
  assign out_valid = !fin && (!payload || fill >= 7'd32 || (last_seen && fill != 7'd0));
  assign out_last  = payload && last_seen && fill <= 7'd32;
  wire [2:0] nbytes = out_last ? 3'((fill + 7'd7) >> 3) : 3'd4;
  assign out_keep  = 4'((5'd1 << nbytes) - 5'd1);

  wire [7:0]  mode   = {5'b0, pred, step_code};
  wire [31:0] hdr0   = {width[15:8], 8'd2, 8'h50, 8'h51};
  wire [31:0] hdr1   = {mode, height[7:0], height[15:8], width[7:0]};
  wire [31:0] pword  = {acc[39:32], acc[47:40], acc[55:48], acc[63:56]};
  assign out_data  = (hdr_cnt == 2'd0) ? hdr0 : (hdr_cnt == 2'd1) ? hdr1 : pword;

  // ------------------------------------------------------------ handshakes
  wire pop     = out_valid && out_ready && ce;
  wire e5_take = ce && payload && !fin && !last_seen && (fill < 7'd32 || out_ready);
  assign in_ready = ce && (!e4_valid || e5_take);

  wire [6:0]  fill_p = (pop && payload) ? ((fill >= 7'd32) ? fill - 7'd32 : 7'd0) : fill;
  wire [63:0] acc_p  = (pop && payload) ? (acc << 32) : acc;
  wire [6:0]  sh     = 7'd64 - fill_p - {2'b0, e4_n};          // >= 3: fill_p <= 31, n <= 30
  wire [63:0] acc_a  = acc_p | ({34'd0, e4_bits} << sh);

  // E4: concatenate (right-aligned, n bits valid)
  wire [29:0] cat = ({15'd0, in_codeV} << in_lenC) | {15'd0, in_codeC};

  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin
      e4_valid <= 1'b0; e4_last <= 1'b0; e4_bits <= '0; e4_n <= '0;
      acc <= '0; fill <= '0; hdr_cnt <= 2'd2; last_seen <= 1'b0; fin <= 1'b1;
      out_bytes <= '0; expanded <= 1'b0; done <= 1'b0;
    end else if (start) begin
      e4_valid <= 1'b0;
      acc <= '0; fill <= '0; hdr_cnt <= 2'd0; last_seen <= 1'b0; fin <= 1'b0;
      out_bytes <= '0; expanded <= 1'b0; done <= 1'b0;
    end else begin
      done <= 1'b0;
      if (ce) begin
        // E5
        if (pop) begin
          out_bytes <= out_bytes + {29'd0, nbytes};
          if (!payload) hdr_cnt <= hdr_cnt + 2'd1;
          if (out_last) begin fin <= 1'b1; done <= 1'b1; end
        end
        if (e4_valid && e5_take) begin
          acc  <= acc_a;
          fill <= fill_p + {2'b0, e4_n};
          last_seen <= e4_last;
        end else begin
          acc  <= acc_p;
          fill <= fill_p;
        end
        // E4
        if (in_ready) begin
          e4_valid <= in_valid;
          if (in_valid) begin
            e4_bits <= cat;
            e4_n    <= {1'b0, in_lenV} + {1'b0, in_lenC};
            e4_last <= in_last;
          end
        end
      end
      // sticky: set once the stream is longer than the raw image + header
      if ({1'b0, out_bytes} > {1'b0, npix} + 33'd8) expanded <= 1'b1;
    end
endmodule
