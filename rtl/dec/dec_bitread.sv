// ============================================================================
// dec_bitread.sv - stage D0: header parser + bit window over the input stream
// Spec: arch_spec §8.9, §9.3.2; uarch Table 2 (D0); errors §7.7 codes 8-10, 13
//                                                       status: SKELETON - to write
// ---------------------------------------------------------------------------
// WHAT TO WRITE HERE
//  1. Byte order: stream byte k arrives in tdata[8*(k mod 4) +: 8]. Reverse
//     each word into MSB-first order before it enters the window:
//        be = {d[7:0], d[15:8], d[23:16], d[31:24]}.
//  2. Header (first two words): magic 'Q','P' (else ERR_DEC_BAD_MAGIC),
//     version 2 (ERR_DEC_BAD_VERSION), mode bits [7:3] = 0 (ERR_DEC_BAD_MODE),
//     W and H big-endian, W, H != 0 (ERR_DEC_BAD_MODE too - check the spec /
//     golden model message 'bad mode byte or size'). Output hdr_valid + fields.
//  3. Window: win[63:0], avail[6:0] = number of valid bits, MSB-aligned
//     (next bit of the stream in win[63]). Refill: when avail <= 32 and a
//     word is available, place it at bits [63-avail -: 32]. TKEEP: a partial
//     last word adds 8 * (bytes kept) bits.
//  4. peek = win[63:49] (15 bits, enough for the longest code word);
//     peek_bits = min(avail, 15); the consumer (dec_huff) takes 'consume_n'
//     bits per cycle (1..15, or 8 in raw mode): win <<= n, avail -= n.
//  5. stream_end = TLAST word already in the window. If dec_huff needs more
//     bits than avail after stream_end -> ERR_DEC_TRUNCATED (code 13).
//  6. The zero padding at the end of the last byte is simply never consumed.
// HOW TO TEST
//  - tb_dec_bitread.sv: feed <case>_enc.hex as 32-bit words with random gaps;
//    consume random bit counts and compare against the same bits read in
//    the testbench; check header fields against index.txt; corrupt the magic,
//    version, mode byte -> right error.
// ============================================================================
module dec_bitread
  import quadpix_pkg::*;
(
  input  logic        clk,
  input  logic        rst_n,
  input  logic        ce,
  input  logic        start,
  // stream words from the input FIFO
  input  logic        in_valid,
  output logic        in_ready,
  input  logic [31:0] in_data,
  input  logic [3:0]  in_keep,
  input  logic        in_last,
  // header
  output logic        hdr_valid,      // level: header parsed and good
  output logic [15:0] hdr_width,
  output logic [15:0] hdr_height,
  output logic [7:0]  hdr_mode,
  // bit window to dec_huff
  output logic [14:0] peek,           // next 15 bits, MSB = next bit
  output logic [4:0]  peek_bits,      // how many of them are valid (0..15)
  input  logic        consume,        // take consume_n bits this cycle
  input  logic [3:0]  consume_n,
  output logic        stream_end,     // no more words will arrive
  // errors (1-cycle pulses)
  output logic        err_valid,
  output err_e        err_code
);
  // TODO: implement (see the notes above). Safe idle values for now.
  assign in_ready   = 1'b0;
  assign hdr_valid  = 1'b0;
  assign hdr_width  = '0;
  assign hdr_height = '0;
  assign hdr_mode   = '0;
  assign peek       = '0;
  assign peek_bits  = '0;
  assign stream_end = 1'b0;
  assign err_valid  = 1'b0;
  assign err_code   = ERR_NONE;
  wire unused_ok = &{1'b0, clk, rst_n, ce, start, in_valid, in_data, in_keep, in_last, consume, consume_n};
endmodule
