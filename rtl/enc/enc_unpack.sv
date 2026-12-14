// ============================================================================
// enc_unpack.sv - stage E0: 32-bit beats -> one pixel per cycle, position, checks
// Spec: arch_spec §8.2.3-8.2.4 (TKEEP, TUSER, TLAST), §9.2.1; uarch Table 1 (E0);
//       errors §7.7 codes 1 and 2; decision 13 (TKEEP on all ports)
//                                                       status: SKELETON - to write
// ---------------------------------------------------------------------------
// WHAT TO WRITE HERE
//  1. Beat register: accept a beat (in_ready) only when the previous one is
//     used up; keep tdata, tkeep, tlast, tuser.
//  2. Lane counter 0..3: output pixel = tdata[8*lane +: 8] (byte 0 first,
//     uarch decision 8). Skip lanes with tkeep = 0 (only the last beat of a
//     frame may be partial). One pixel per enabled cycle (out_valid/out_ready).
//  3. Position: col (16 b), row (16 b), cnt (32 b). out_first_col = (col == 0),
//     out_last = (cnt == W*H - 1). Wrap col at W-1. Clear all at 'start'.
//  4. Checks (report to enc_ctrl as 1-cycle pulses, then stop accepting):
//     - err_no_sof:  first beat of the frame has tuser = 0          (code 2)
//     - err_size:    tlast on a beat that does not hold pixel W*H-1,
//                    or pixel W*H-1 reached on a beat without tlast (code 1)
//     Decide: what happens to the rest of a bad frame? (proposal: drain the
//     input to tlast so the DMA is not stuck - see Integration Guide §5.4)
//  5. Throughput: 1 pixel per cycle means TREADY high 1 cycle in 4. To keep
//     the pipeline full, accept the next beat in the same cycle the last lane
//     of the current one leaves (same trick as dec_runexp).
// HOW TO TEST (tb_enc_unpack.sv, to write)
//  - widths 1, 3, 4, 5, 33 (partial last beat, TKEEP 0001/0011/0111)
//  - random TVALID gaps and random out_ready; compare against <case>_pix.hex
//  - missing TUSER, TLAST one beat early / late -> correct error pulse
// ============================================================================
module enc_unpack (
  input  logic        clk,
  input  logic        rst_n,
  input  logic        ce,
  input  logic        start,          // new frame (from enc_ctrl)
  input  logic [15:0] width,          // latched config
  input  logic [31:0] npix,           // width * height
  // beats from the input stream FIFO
  input  logic        in_valid,
  output logic        in_ready,
  input  logic [31:0] in_data,
  input  logic [3:0]  in_keep,
  input  logic        in_last,
  input  logic        in_user,        // start of frame
  // pixels to enc_predq
  output logic        out_valid,
  input  logic        out_ready,
  output logic [7:0]  out_px,
  output logic        out_first_col,
  output logic        out_last,
  // errors to enc_ctrl (1-cycle pulses)
  output logic        err_no_sof,
  output logic        err_size
);
  // TODO: implement (see the notes above). Safe idle values for now.
  assign in_ready      = 1'b0;
  assign out_valid     = 1'b0;
  assign out_px        = '0;
  assign out_first_col = 1'b0;
  assign out_last      = 1'b0;
  assign err_no_sof    = 1'b0;
  assign err_size      = 1'b0;
  wire unused_ok = &{1'b0, clk, rst_n, ce, start, width, npix, in_valid, in_data, in_keep, in_last, in_user, out_ready};
endmodule
