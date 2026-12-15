// ============================================================================
// enc_pack.sv - stages E4-E5: header, bit packer, flush, TKEEP/TLAST, byte count
// Spec: arch_spec §8.9 (stream format v2), §9.2.5, §7.8 (ENC_EXPANDED);
//       uarch Table 1 (E4, E5)                          status: SKELETON - to write
// ---------------------------------------------------------------------------
// WHAT TO WRITE HERE
//  1. Header, written first, as two 32-bit words (byte k of the stream goes to
//     tdata[8*(k mod 4) +: 8]):
//        word 0 = { W[15:8], 8'd2, 8'h50 'P', 8'h51 'Q' }
//        word 1 = { mode, H[7:0], H[15:8], W[7:0] }
//        mode   = { 5'b0, pred, step_code }   (step_code: 0 lossless, 1 s3, 2 s4, 3 raw)
//     The expected header of every vector case is checked in tb_enc_front.
//  2. E4 concatenate: bits = {codeV[lenV-1:0], codeC[lenC-1:0]}, n = lenV+lenC
//     (<= 30; raw mode: 8 bits, lenC = 0).
//  3. E5 accumulator: acc[63:0] filled MSB-first, fill[6:0] = valid bits.
//     Append: acc |= bits << (64 - fill - n). When fill >= 32: emit acc[63:32],
//     shift acc left by 32, fill -= 32. Because n <= 30 < 32, one append and
//     one emit per cycle is enough to keep up (never falls behind).
//  4. Byte order: acc holds the stream MSB-first (first byte in acc[63:56]);
//     the AXI word puts the first byte in lane 0, so emit
//        tdata = {acc[39:32], acc[47:40], acc[55:48], acc[63:56]}.
//  5. Flush after the pair with in_last: pad to a whole byte with zeros, emit
//     the remaining 1-4 bytes with TKEEP = 0001 / 0011 / 0111 / 1111 and TLAST.
//  6. out_bytes = 8 + payload bytes; expanded |= (out_bytes > npix + 8),
//     STICKY: on the largest images out_bytes can wrap past 2^32 (uarch §3.5).
//     done = 1-cycle pulse when the TLAST word is accepted (to enc_ctrl).
//  7. All registers advance only when ce = 1. A word leaves when
//     out_valid && out_ready && ce; quadpix_enc already gates the FIFO write
//     with ce (m_valid = out_valid & ce), so out_valid itself needs no ce.
//  Full equations: docs/uarch_spec.pdf §3.5; cycle trace §3.7.
// HOW TO TEST
//  - tb_enc_pack.sv: feed the (lenV, codeV, lenC, codeC) pairs that the
//    already-tested enc_huff produces (reuse tb_enc_front's chain) and compare
//    the 32-bit words with <case>_enc.hex, including TKEEP on the last word.
//  - then tb_quadpix_enc.sv: full engine, pixels in, stream out, every case.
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
  // TODO: implement (see the notes above). Safe idle values for now.
  assign in_ready  = 1'b0;
  assign out_valid = 1'b0;
  assign out_data  = '0;
  assign out_keep  = '0;
  assign out_last  = 1'b0;
  assign out_bytes = '0;
  assign expanded  = 1'b0;
  assign done      = 1'b0;
  wire unused_ok = &{1'b0, clk, rst_n, ce, start, step_code, pred, width, height, npix, in_valid,
                     in_lenV, in_codeV, in_lenC, in_codeC, in_last, out_ready};
endmodule
