// ============================================================================
// dec_huff.sv - stage D1: canonical Huffman decoder, one code word per cycle
// Spec: arch_spec §9.3.3 (Figure: dec_huff); uarch Table 2 (D1), critical path 2;
//       error §7.7 code 11                              status: SKELETON - to write
// ---------------------------------------------------------------------------
// WHAT TO WRITE HERE
//  1. Tables (per table: V and C, predictor off/on), derived from the SAME
//     code lengths as the encoder ROMs (matlab/accel/rom_*.hex):
//        count[l]  = number of codes of length l, l = 1..15
//        first[l]  = first code of length l (canonical: first[l] = (first[l-1] + count[l-1]) << 1)
//        base[l]   = index of the first symbol of length l in the sorted list
//        sym[i]    = symbols sorted by (length, value)           (256 entries)
//     Proposal: generate them in MATLAB next to the ROMs (dec_<mode>_<V|C>.hex,
//     see canon() in quadpix_decode.m) and load with $readmemh - synthesis
//     then sees constants. TODO: add that export to accel_train_tables.m.
//  2. Decode (combinational, critical path 2): for every l, code_l = peek >> (15-l);
//     match_l = (code_l - first[l]) < count[l]; take the SHORTEST matching l
//     (priority encoder); symbol = sym[base[l] + code_l - first[l]].
//     No match in 15 bits -> ERR_DEC_BAD_CODE. Not enough bits yet
//     (peek_bits < l) -> wait (or ERR_DEC_TRUNCATED if stream_end).
//  3. Alternate: V word (run value), then C word (run length = symbol + 1);
//     output the pair (val, len) to dec_runexp. consume_n = l each time.
//     Raw mode: no Huffman - take 8 bits as the value, len = 1.
//  4. STOP after the last pixel: keep rem = npix - pixels already decoded;
//     decode only while go && rem != 0. The zero padding at the end of the
//     stream decodes as valid code words: without this stop 48 of the 56 good
//     test vectors end in an error (uarch R5, model 'nostop').
//     len > rem -> ERR_DEC_RUN_OVERFLOW (code 12).
//  5. More bits needed but stream_end -> ERR_DEC_TRUNCATED, in Huffman AND raw.
//  6. Throughput: 2 cycles per run today. Speed-up options: study guide C14.
//  Full equations: docs/uarch_spec.pdf §4.2; cycle trace §4.7.
// HOW TO TEST
//  - tb_dec_huff.sv: drive the bit window from <case>_enc.hex payload (or from
//    tb_enc_front's code words) and compare the pairs with the encoder's.
//  - exhaustive per table: every symbol's code (from rom_*.hex) decodes back
//    to that symbol with the right length.
// ============================================================================
module dec_huff
  import quadpix_pkg::*;
(
  input  logic        clk,
  input  logic        rst_n,
  input  logic        ce,
  input  logic        start,
  input  logic        go,             // from dec_ctrl: header parsed, settings latched
  input  logic [31:0] npix,           // width * height: decoding stops when it is covered
  input  logic        pred,           // table set (from the header)
  input  logic        raw,
  // bit window from dec_bitread
  input  logic [14:0] peek,
  input  logic [4:0]  peek_bits,
  input  logic        stream_end,
  output logic        consume,
  output logic [3:0]  consume_n,
  // pairs to dec_runexp
  output logic        out_valid,
  input  logic        out_ready,
  output logic [7:0]  out_val,
  output logic [8:0]  out_len,        // 1..256
  // errors (1-cycle pulses)
  output logic        err_valid,
  output err_e        err_code
);
  // TODO: implement (see the notes above). Safe idle values for now.
  assign consume   = 1'b0;
  assign consume_n = '0;
  assign out_valid = 1'b0;
  assign out_val   = '0;
  assign out_len   = '0;
  assign err_valid = 1'b0;
  assign err_code  = ERR_NONE;
  wire unused_ok = &{1'b0, clk, rst_n, ce, start, go, npix, pred, raw, peek, peek_bits, stream_end, out_ready};
endmodule
