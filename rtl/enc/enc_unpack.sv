// ============================================================================
// enc_unpack.sv - stage E0: 32-bit beats -> one pixel per clock, position, checks
// Spec: arch_spec §8.2.3-8.2.4 (TKEEP, TUSER, TLAST), §9.2.1; errors §7.7 codes 1, 2;
//       decision 13 (TKEEP on all ports); uarch_spec §3.1
//                                                       status: DONE, tested (tb_quadpix_enc)
// Registers : beat (b_valid, b_data, b_keep, b_last), lane, col, cnt,
//             active (frame open), first (no beat taken yet), stop (after an error)
// Pixel out : out_px = b_data[8*lane +: 8] (byte 0 first), out_valid = b_valid && !stop,
//             out_first_col = (col == 0), out_last = (cnt == npix - 1)
// Beat in   : in_ready = ce && active && !stop && !took_last
//                        && (!b_valid || (take && lane_last))   -> no bubble between beats
//             lane_last = (lane == 3) || !b_keep[lane + 1]     (only the last beat is partial)
// Checks    : err_no_sof - the first beat of the frame has tuser = 0 (code 2); it is not used
//             err_size   - a pixel leaves with (b_last && lane_last) != out_last (code 1):
//                          TLAST too early, too late, or extra bytes after the last pixel
//             Both are 1-clock pulses to enc_ctrl; E0 then stops (stop = 1) until the
//             next frame_start. Pixels never enter before frame_start (active = 0), so
//             early beats simply wait in the input FIFO.
// 'start' (frame_start) is taken on any clock, ce or not.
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
  logic        b_valid, b_last, active, first, stop, took_last;
  logic [31:0] b_data;
  logic [3:0]  b_keep;
  logic [1:0]  lane;
  logic [15:0] col;
  logic [31:0] cnt;

  assign out_valid     = b_valid && !stop;
  assign out_px        = b_data[8*lane +: 8];
  assign out_first_col = (col == 16'd0);
  assign out_last      = (cnt == npix - 32'd1);

  wire lane_last = (lane == 2'd3) || !b_keep[lane + 2'd1];
  wire take      = out_valid && out_ready;                  // out_ready already contains ce
  assign in_ready = ce && active && !stop && !took_last && (!b_valid || (take && lane_last));
  wire load      = in_valid && in_ready;
  wire bad_sof   = load && first && !in_user;
  wire bad_size  = take && ((b_last && lane_last) != out_last);

  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin
      b_valid <= 1'b0; b_last <= 1'b0; b_data <= '0; b_keep <= '0; lane <= '0;
      col <= '0; cnt <= '0; active <= 1'b0; first <= 1'b0; stop <= 1'b0; took_last <= 1'b0;
      err_no_sof <= 1'b0; err_size <= 1'b0;
    end else if (start) begin
      b_valid <= 1'b0; lane <= '0; col <= '0; cnt <= '0;
      active <= 1'b1; first <= 1'b1; stop <= 1'b0; took_last <= 1'b0;
      err_no_sof <= 1'b0; err_size <= 1'b0;
    end else begin
      err_no_sof <= bad_sof;
      err_size   <= bad_size;
      if (bad_sof || bad_size) stop <= 1'b1;
      if (take) begin
        cnt  <= cnt + 32'd1;
        col  <= (col == width - 16'd1) ? 16'd0 : col + 16'd1;
        lane <= lane + 2'd1;
        if (lane_last) begin b_valid <= 1'b0; lane <= 2'd0; end
      end
      if (load && !bad_sof) begin
        b_valid <= 1'b1; b_data <= in_data; b_keep <= in_keep; b_last <= in_last;
        first <= 1'b0; took_last <= in_last;
      end
    end
endmodule
