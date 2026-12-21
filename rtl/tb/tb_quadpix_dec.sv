// ============================================================================
// tb_quadpix_dec.sv - the whole decoder engine (D0..D4 + dec_ctrl)
// Run: make -C rtl test_dec
//  Part 1, every vector case: <case>_enc.hex in as 32-bit words (TKEEP, TLAST on
//    the last), pixels out; every pixel equals <case>_dec.hex, TUSER on the first
//    beat, TLAST/TKEEP on the last; DONE; DEC_SIZE / DEC_MODE fields; random
//    throttle, gaps and back-pressure; frames back to back (START from DONE).
//  Part 2, speed without stalls.
//  Part 3, damaged streams: bad magic (8), version (9), reserved mode bit (10),
//    width 0 (10), header cut short (13), payload cut short (13), height too
//    small so the runs overflow (12); recovery after each engine reset.
// ============================================================================
`timescale 1ns/1ps
module tb_quadpix_dec;
  import quadpix_pkg::*;
  localparam int MAXPX = 4096, MAXB = 8192;

  logic clk = 0, rst_n = 0, ce = 0, start = 0;
  always #5 clk = ~clk;
  logic s_valid = 0, s_ready, s_last = 0; logic [31:0] s_data = 0; logic [3:0] s_keep = 0;
  logic m_valid, m_ready = 0, m_last, m_user; logic [31:0] m_data; logic [3:0] m_keep;
  logic busy, done, err; err_e err_code; logic [15:0] res_w, res_h; logic [7:0] res_mode; logic [31:0] cycles;

  quadpix_dec dut (.clk, .rst_n, .ce, .start,
    .s_valid, .s_ready, .s_data, .s_keep, .s_last,
    .m_valid, .m_ready, .m_data, .m_keep, .m_last, .m_user,
    .busy, .done, .err, .err_code, .res_width(res_w), .res_height(res_h), .res_mode, .cycles);

  logic [7:0] dec [MAXPX], enc [MAXB], str [MAXB];
  int errors = 0, cases = 0;
  task automatic check(input bit ok, input string what);
    if (!ok) begin errors++; if (errors <= 25) $display("  FAIL %s", what); end
  endtask

  // decode str[0 .. nbytes-1]; check against dec[] when exact = 1
  task automatic frame(input string name, input int nbytes, input int npx, input bit exact, input bit random, output int clocks);
    int nwords = (nbytes + 3) / 4, sent = 0, got = 0, beats = 0, t = 0;
    bit push = 0, take = 0, fin = 0;
    logic [31:0] d_s; logic [3:0] k_s; logic l_s, u_s;
    @(negedge clk) start = 1; @(negedge clk) start = 0;
    while (!fin && !err && t < 80 * npx + 2000) begin
      @(negedge clk); t++;
      if (push) sent++;
      if (take) begin
        if (exact) begin
          check(u_s == (beats == 0), $sformatf("%s beat %0d: TUSER %0d", name, beats, u_s));
          check(l_s || k_s == 4'hF, $sformatf("%s beat %0d: TKEEP %b before the last beat", name, beats, k_s));
        end
        for (int b = 0; b < 4; b++) if (k_s[b]) begin
          if (exact) check(got < npx && d_s[8*b +: 8] == dec[got], $sformatf("%s pixel %0d: %0d vs %0d", name, got, d_s[8*b +: 8], dec[got]));
          got++;
        end
        beats++;
        if (l_s) fin = 1;
      end
      ce      = random ? ($urandom % 5 != 0) : 1'b1;
      s_valid = (sent < nwords) && (random ? ($urandom % 4 != 0) : 1'b1);
      for (int b = 0; b < 4; b++) s_data[8*b +: 8] = (4 * sent + b < nbytes) ? str[4 * sent + b] : 8'h00;
      s_keep  = (sent == nwords - 1) ? 4'((1 << (nbytes - 4 * sent)) - 1) : 4'hF;
      s_last  = (sent == nwords - 1);
      m_ready = random ? ($urandom % 3 != 0) : 1'b1;
      #1;
      push = s_valid && s_ready; take = m_valid && m_ready && ce;
      d_s = m_data; k_s = m_keep; l_s = m_last; u_s = m_user;
    end
    s_valid = 0; ce = 1; m_ready = 1;
    repeat (3) @(negedge clk);
    clocks = cycles;
    if (exact) begin
      check(fin && got == npx, $sformatf("%s: %0d of %0d pixels, TLAST %0d", name, got, npx, fin));
      check(done && !busy && !err, $sformatf("%s: status busy %0d done %0d err %0d (code %0d)", name, busy, done, err, err_code));
    end
  endtask

  task automatic load(input string name, input int npx, input int nbytes);
    $readmemh({"tb/vectors/", name, "_dec.hex"}, dec, 0, npx - 1);
    $readmemh({"tb/vectors/", name, "_enc.hex"}, enc, 0, nbytes - 1);
    for (int i = 0; i < nbytes; i++) str[i] = enc[i];
  endtask
  task automatic engine_reset();
    @(negedge clk) rst_n = 0; ce = 0; repeat (2) @(negedge clk); rst_n = 1; @(negedge clk);
  endtask
  task automatic expect_err(input string what, input int nbytes, input err_e code);
    int c;
    frame(what, nbytes, 200, 0, 0, c);
    check(err && err_code == code, $sformatf("%s: err %0d code %0d, expected %0d", what, err, err_code, code));
    engine_reset();
  endtask

  initial begin
    int fd, w, h, s, p, nb, nr, e0, c;
    string name; reg [8*256-1:0] line;
    engine_reset();
    // ---------------- part 1: every case
    fd = $fopen("tb/vectors/index.txt", "r");
    if (fd == 0) $fatal(1, "cannot open tb/vectors/index.txt (run from rtl/)");
    void'($fgets(line, fd));
    while ($fscanf(fd, "%s %d %d %d %d %d %d\n", name, w, h, s, p, nb, nr) == 7) begin
      e0 = errors; load(name, w * h, nb);
      frame(name, nb, w * h, 1, 1, c);
      check(res_w == w && res_h == h, $sformatf("%s: DEC_SIZE %0d x %0d", name, res_w, res_h));
      check(res_mode == enc[7], $sformatf("%s: DEC_MODE %02x vs %02x", name, res_mode, enc[7]));
      if (errors != e0) $display("  case %s: %0d errors", name, errors - e0);
      cases++;
    end
    $fclose(fd);

    // ---------------- part 2: speed, no stalls (few long runs, and many short ones)
    load("photo48x32_s4_p0", 1536, 0);
    begin
      string n2; int w2, h2, s2, p2, nb2, nr2;
      fd = $fopen("tb/vectors/index.txt", "r"); void'($fgets(line, fd));
      while ($fscanf(fd, "%s %d %d %d %d %d %d\n", n2, w2, h2, s2, p2, nb2, nr2) == 7)
        if (n2 == "photo48x32_s4_p0" || n2 == "rand7x13_s1_p1") begin
          load(n2, w2 * h2, nb2); frame(n2, nb2, w2 * h2, 1, 0, c);
          $display("  speed: %s, %0d pixels, %0d runs: %0d enabled clocks", n2, w2 * h2, nr2, c);
          check(c <= ((w2 * h2 > 2 * nr2) ? w2 * h2 : 2 * nr2) + 3 * nr2 / 10 + 20, $sformatf("speed %s: %0d clocks", n2, c));
        end
      $fclose(fd);
    end

    // ---------------- part 3: damaged streams (ex6x2_s1_p1: 15 bytes; const33x5_s1_p1: 25 bytes)
    load("ex6x2_s1_p1", 12, 15);
    str[0] = 8'h52;                         expect_err("bad magic", 15, ERR_DEC_BAD_MAGIC);
    load("ex6x2_s1_p1", 12, 15); str[2] = 8'd3;           expect_err("bad version", 15, ERR_DEC_BAD_VERSION);
    load("ex6x2_s1_p1", 12, 15); str[7] = str[7] | 8'h80; expect_err("reserved mode bit", 15, ERR_DEC_BAD_MODE);
    load("ex6x2_s1_p1", 12, 15); str[3] = 0; str[4] = 0;  expect_err("width 0", 15, ERR_DEC_BAD_MODE);
    load("ex6x2_s1_p1", 12, 15);            expect_err("header cut short", 4, ERR_DEC_TRUNCATED);
    load("ex6x2_s1_p1", 12, 15);            expect_err("payload cut short", 10, ERR_DEC_TRUNCATED);
    // width 30 instead of 33: 150 pixels end inside a 32-pixel run (pixels 133..164) -> overflow
    load("const33x5_s1_p1", 165, 25); str[4] = 8'd30;     expect_err("width too small: a run overflows", 25, ERR_DEC_RUN_OVERFLOW);
    e0 = errors;
    load("ex6x2_s1_p1", 12, 15); frame("good frame after the errors", 15, 12, 1, 1, c);
    check(errors == e0, "a good frame after the errors is exact");

    if (errors == 0) $display("PASS tb_quadpix_dec: %0d streams decoded exactly back to back, error codes 8-10, 12, 13, recovery", cases);
    else             $display("FAIL tb_quadpix_dec: %0d errors", errors);
    $finish;
  end
  initial begin #80_000_000; $display("FAIL tb_quadpix_dec: timeout"); $finish; end
endmodule
