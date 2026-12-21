// ============================================================================
// dec_bitread.sv - stage D0: header parser + bit window over the input stream
// Spec: arch_spec §8.9, §9.3.2; errors §7.7 codes 8-10, 13; uarch_spec §4.1
//                                                       status: DONE, tested (tb_quadpix_dec)
// Registers : hdr_cnt (header words received), h0/h1 (the two header words),
//             win[63:0] (next stream bit in win[63]), avail (valid bits),
//             active (frame open), stream_end (TLAST word taken), stop (after an error)
// Byte order: stream byte k arrives in tdata[8*(k mod 4) +: 8]; each word is
//             byte-swapped (be) so the first stream byte is on top; lanes with
//             TKEEP = 0 are zeroed and add no bits.
// Words in  : in_ready = ce && active && !stop && !stream_end && (hdr_cnt < 2 || avail <= 32)
// Window    : avail' = avail - n (n = consume_n when dec_huff consumes, in the same clock)
//             win   <= (win << n) | (load ? be << (32 - avail') : 0)
//             avail <= avail' + (load ? 8 * bytes kept : 0)
// Header    : after the second word: 'Q','P' else code 8; version 2 else 9;
//             mode[7:3] = 0, W != 0, H != 0 else 10 (as the golden model);
//             good -> hdr_valid (level, until the next frame_start).
//             TLAST inside the header -> code 13 (truncated).
// Errors are 1-clock pulses (err_valid + err_code); D0 then stops.
// 'start' (frame_start) is taken on any clock, ce or not.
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
  logic [1:0]  hdr_cnt;
  logic [31:0] h0, h1;                 // header words, byte-swapped (first byte on top)
  logic [63:0] win;
  logic [6:0]  avail;
  logic        active, stop;

  // header fields (bytes 0..7 of the stream)
  assign hdr_width  = {h0[7:0], h1[31:24]};            // bytes 3-4, big-endian
  assign hdr_height = h1[23:8];
  assign hdr_mode   = h1[7:0];

  // incoming word: zero unused lanes, swap bytes, count bits
  wire [31:0] masked = in_data & {{8{in_keep[3]}}, {8{in_keep[2]}}, {8{in_keep[1]}}, {8{in_keep[0]}}};
  wire [31:0] be     = {masked[7:0], masked[15:8], masked[23:16], masked[31:24]};
  wire [6:0]  nbits  = 7'd8 * ({6'd0, in_keep[0]} + {6'd0, in_keep[1]} + {6'd0, in_keep[2]} + {6'd0, in_keep[3]});

  assign in_ready = ce && active && !stop && !stream_end && (hdr_cnt < 2'd2 || avail <= 7'd32);
  wire load      = in_valid && in_ready;
  wire [3:0] n   = consume ? consume_n : 4'd0;
  wire [6:0] avail_p = avail - {3'd0, n};
  wire [63:0] win_p  = win << n;

  assign peek      = win[63:49];
  assign peek_bits = (avail >= 7'd15) ? 5'd15 : avail[4:0];

  // header check, on the second header word (h0 already stored, w1 = word arriving)
  logic [7:0] b0, b1, b2, b3, b4, b5, b6, b7;
  always_comb begin
    {b0, b1, b2, b3} = h0;
    {b4, b5, b6, b7} = be;
  end
  wire        hdr_load2 = load && (hdr_cnt == 2'd1);
  wire        bad_magic = (b0 != HDR_MAGIC0) || (b1 != HDR_MAGIC1);
  wire        bad_ver   = (b2 != HDR_VERSION);
  wire        bad_mode  = (b7[7:3] != 5'd0) || ({b3, b4} == 16'd0) || ({b5, b6} == 16'd0);

  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin
      hdr_cnt <= '0; h0 <= '0; h1 <= '0; win <= '0; avail <= '0;
      active <= 1'b0; stop <= 1'b0; stream_end <= 1'b0; hdr_valid <= 1'b0;
      err_valid <= 1'b0; err_code <= ERR_NONE;
    end else if (start) begin
      hdr_cnt <= '0; win <= '0; avail <= '0;
      active <= 1'b1; stop <= 1'b0; stream_end <= 1'b0; hdr_valid <= 1'b0;
      err_valid <= 1'b0; err_code <= ERR_NONE;
    end else begin
      err_valid <= 1'b0;
      if (ce) begin
        // header words
        if (load && hdr_cnt == 2'd0) begin
          h0 <= be; hdr_cnt <= 2'd1; stream_end <= in_last;
          if (in_last) begin err_valid <= 1'b1; err_code <= ERR_DEC_TRUNCATED; stop <= 1'b1; end
        end
        if (hdr_load2) begin
          h1 <= be; hdr_cnt <= 2'd2; stream_end <= in_last;
          if (bad_magic)     begin err_valid <= 1'b1; err_code <= ERR_DEC_BAD_MAGIC;   stop <= 1'b1; end
          else if (bad_ver)  begin err_valid <= 1'b1; err_code <= ERR_DEC_BAD_VERSION; stop <= 1'b1; end
          else if (bad_mode) begin err_valid <= 1'b1; err_code <= ERR_DEC_BAD_MODE;    stop <= 1'b1; end
          else hdr_valid <= 1'b1;
        end
        // payload window
        if (hdr_cnt == 2'd2) begin
          win   <= win_p | (load ? ({32'd0, be} << (7'd32 - avail_p)) : 64'd0);
          avail <= avail_p + (load ? nbits : 7'd0);
          if (load) stream_end <= in_last;
        end
      end
    end
endmodule
