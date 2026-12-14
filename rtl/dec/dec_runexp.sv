// ============================================================================
// dec_runexp.sv - stage D2: run expander, (value, length) -> one symbol/cycle
// Spec: arch_spec §9.3.4; uarch Table 2 (D2); errors §7.7 (code 12)
//                                                       status: DONE, tested (tb_dec_back)
// Loads a pair when the current run is used up (or on its last symbol, so
// back-to-back runs keep 1 symbol per cycle). Tracks the column (for the
// predictor reset) and the pixel count (for TLAST and the overflow check).
// err_overflow (sticky until start): a run would go past W x H pixels.
// Raw mode needs nothing special: every pair has length 1.
// Speed-up idea (study guide C15): emit up to 4 symbols per cycle in a run.
// ============================================================================
module dec_runexp (
  input  logic        clk,
  input  logic        rst_n,
  input  logic        ce,
  input  logic        start,          // new frame: clear counters and error
  input  logic [15:0] width,          // from the header (quasi-static)
  input  logic [31:0] npix,           // width * height
  input  logic        in_valid,
  output logic        in_ready,
  input  logic [7:0]  in_val,
  input  logic [8:0]  in_len,         // 1..256
  output logic        out_valid,
  input  logic        out_ready,
  output logic [7:0]  out_sym,
  output logic        out_first,      // first pixel of the frame (-> TUSER)
  output logic        out_first_col,  // predictor restarts here
  output logic        out_last,       // last pixel of the frame (-> TLAST)
  output logic        err_overflow
);
  logic [7:0]  cur_val;
  logic [8:0]  left;
  logic [15:0] col;
  logic [31:0] cnt;                   // pixels already emitted

  wire advance = ce && (!out_valid || out_ready);
  wire emit    = advance && (left != 0);
  assign in_ready = ce && !err_overflow && (left == 0 || (left == 9'd1 && emit));
  wire load    = in_valid && in_ready;
  wire [31:0] cnt_after = cnt + (emit ? 32'd1 : 32'd0);

  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin
      cur_val <= '0; left <= '0; col <= '0; cnt <= '0; err_overflow <= 1'b0;
      out_valid <= 1'b0; out_sym <= '0; out_first <= 1'b0; out_first_col <= 1'b0; out_last <= 1'b0;
    end else if (start) begin
      left <= '0; col <= '0; cnt <= '0; err_overflow <= 1'b0; out_valid <= 1'b0;
    end else if (ce) begin
      if (advance) begin
        out_valid <= (left != 0);
        if (left != 0) begin
          out_sym       <= cur_val;
          out_first     <= (cnt == 0);
          out_first_col <= (col == 0);
          out_last      <= (cnt == npix - 1);
          col           <= (col == width - 1) ? 16'd0 : col + 16'd1;
          cnt           <= cnt_after;
          left          <= left - 9'd1;
        end
      end
      if (load) begin
        if ({23'd0, in_len} > npix - cnt_after) err_overflow <= 1'b1;
        else begin cur_val <= in_val; left <= in_len; end
      end
    end
endmodule
