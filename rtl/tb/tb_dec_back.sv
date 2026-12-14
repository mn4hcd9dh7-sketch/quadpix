// ============================================================================
// tb_dec_back.sv - loopback: enc_predq -> enc_rle -> dec_runexp -> dec_invpq
// Run: make -C rtl test_back
// Skips the Huffman coding (tested in tb_enc_front): the encoder's (value,
// length) pairs go straight into the decoder's back end. For every vector case
// the decoded pixels must equal <case>_dec.hex, with out_first on pixel 0,
// out_last on pixel W*H-1 and no overflow error. Random ce and back-pressure.
// ============================================================================
`timescale 1ns/1ps
module tb_dec_back;
  import quadpix_pkg::*;
  localparam int MAXPX = 4096;

  logic clk = 0, rst_n = 0, ce = 0, start = 0;
  always #5 clk = ~clk;

  step_e step; logic pred; logic [15:0] width; logic [31:0] npix;
  wire raw = (step == STEP_RAW);
  logic       in_valid = 0, in_ready, in_first_col = 0, in_last = 0; logic [7:0] in_px = 0;
  logic       q_valid, q_ready, q_last; logic [7:0] q_sym, q_xhat;
  logic       r_valid, r_ready, r_last; logic [7:0] r_val; logic [8:0] r_len;
  logic       x_valid, x_ready, x_first, x_first_col, x_last, x_err; logic [7:0] x_sym;
  logic       d_valid, d_ready = 0, d_first, d_last; logic [7:0] d_px;

  enc_predq  u_q (.clk, .rst_n, .ce, .step, .pred, .in_valid, .in_ready, .in_px, .in_first_col, .in_last,
                  .out_valid(q_valid), .out_ready(q_ready), .out_sym(q_sym), .out_xhat(q_xhat), .out_last(q_last));
  enc_rle    u_r (.clk, .rst_n, .ce, .raw, .in_valid(q_valid), .in_ready(q_ready), .in_sym(q_sym), .in_last(q_last),
                  .out_valid(r_valid), .out_ready(r_ready), .out_val(r_val), .out_len(r_len), .out_last(r_last));
  dec_runexp u_x (.clk, .rst_n, .ce, .start, .width, .npix, .in_valid(r_valid), .in_ready(r_ready), .in_val(r_val),
                  .in_len(r_len), .out_valid(x_valid), .out_ready(x_ready), .out_sym(x_sym), .out_first(x_first),
                  .out_first_col(x_first_col), .out_last(x_last), .err_overflow(x_err));
  dec_invpq  u_d (.clk, .rst_n, .ce, .step, .pred, .in_valid(x_valid), .in_ready(x_ready), .in_sym(x_sym),
                  .in_first(x_first), .in_first_col(x_first_col), .in_last(x_last),
                  .out_valid(d_valid), .out_ready(d_ready), .out_px(d_px), .out_first(d_first), .out_last(d_last));

  logic [7:0] pix [MAXPX], dec [MAXPX];
  int errors = 0, cases = 0;
  logic [7:0] px_s; logic first_s, last_s;

  task automatic check(input bit ok, input string what);
    if (!ok) begin errors++; if (errors <= 20) $display("  FAIL %s", what); end
  endtask

  task automatic run_case(input string name, input int w, input int h, input int s, input int p);
    int n = w * h, sent = 0, got = 0, guard = 0;
    bit push = 0, take = 0;
    $readmemh({"tb/vectors/", name, "_pix.hex"}, pix, 0, n - 1);
    $readmemh({"tb/vectors/", name, "_dec.hex"}, dec, 0, n - 1);
    case (s) 1: step = STEP_LOSSLESS; 3: step = STEP_3; 4: step = STEP_4; default: step = STEP_RAW; endcase
    pred = p[0]; width = 16'(w); npix = 32'(n);
    rst_n = 0; repeat (2) @(negedge clk); rst_n = 1;
    @(negedge clk) start = 1; @(negedge clk) start = 0;
    while (got < n && guard < 40 * n + 100) begin
      @(negedge clk); guard++;
      if (push) sent++;
      if (take) begin
        check(px_s == dec[got], $sformatf("%s pixel %0d: %0d vs %0d", name, got, px_s, dec[got]));
        check(first_s == (got == 0), $sformatf("%s pixel %0d: first flag", name, got));
        check(last_s == (got == n - 1), $sformatf("%s pixel %0d: last flag", name, got));
        got++;
      end
      ce = ($urandom % 5 != 0);
      in_valid = (sent < n) && ($urandom % 4 != 0);
      in_px = pix[sent]; in_first_col = (sent % w == 0); in_last = (sent == n - 1);
      d_ready = ($urandom % 3 != 0);
      #1;
      push = in_valid && in_ready;
      take = d_valid && d_ready && ce;
      px_s = d_px; first_s = d_first; last_s = d_last;
    end
    check(got == n, $sformatf("%s: decoded %0d of %0d pixels", name, got, n));
    check(!x_err, $sformatf("%s: overflow error raised", name));
    cases++;
  endtask

  initial begin
    int fd, w, h, s, p, nb, nr, e0;
    string name;
    reg [8*256-1:0] line;
    fd = $fopen("tb/vectors/index.txt", "r");
    if (fd == 0) $fatal(1, "cannot open tb/vectors/index.txt (run from rtl/)");
    void'($fgets(line, fd));
    while ($fscanf(fd, "%s %d %d %d %d %d %d\n", name, w, h, s, p, nb, nr) == 7) begin
      e0 = errors;
      run_case(name, w, h, s, p);
      if (errors != e0) $display("  case %s: %0d errors", name, errors - e0);
    end
    $fclose(fd);
    if (errors == 0) $display("PASS tb_dec_back: %0d cases, decoded pixels and frame flags match the golden model", cases);
    else             $display("FAIL tb_dec_back: %0d errors in %0d cases", errors, cases);
    $finish;
  end
endmodule
