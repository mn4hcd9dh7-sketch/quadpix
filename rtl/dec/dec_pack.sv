// ============================================================================
// dec_pack.sv - stage D4: pixels -> 32-bit beats with TUSER, TLAST, TKEEP
// Spec: arch_spec §8.2.3-8.2.4, §9.3.6; decision 13 (TKEEP on all ports)
//                                                       status: SKELETON - to write
// ---------------------------------------------------------------------------
// WHAT TO WRITE HERE
//  1. Fill a 32-bit beat one byte lane at a time, pixel 0 in tdata[7:0]
//     (same order as enc_unpack reads it).
//  2. Send the beat when 4 pixels are in, or when the pixel with in_last
//     arrives: then TKEEP = 0001 / 0011 / 0111 / 1111 and TLAST = 1.
//  3. TUSER = 1 on the beat that holds the frame's first pixel (in_first).
//  4. One pixel per cycle in, one beat per 4 cycles out: a single beat
//     register is enough if the next pixel can enter while the full beat
//     waits for out_ready (else add a second register / skid buffer).
// HOW TO TEST
//  - tb_dec_pack.sv: pixels from <case>_dec.hex with random gaps and random
//    out_ready; rebuild the image from the beats (honouring TKEEP) and check
//    TUSER/TLAST positions; widths 1, 3, 5, 33 for partial last beats.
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
  // TODO: implement (see the notes above). Safe idle values for now.
  assign in_ready  = 1'b0;
  assign out_valid = 1'b0;
  assign out_data  = '0;
  assign out_keep  = '0;
  assign out_last  = 1'b0;
  assign out_user  = 1'b0;
  wire unused_ok = &{1'b0, clk, rst_n, ce, in_valid, in_px, in_first, in_last, out_ready};
endmodule
