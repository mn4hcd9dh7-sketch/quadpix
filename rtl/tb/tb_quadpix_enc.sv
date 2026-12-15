// ============================================================================
// tb_quadpix_enc.sv - the whole encoder engine (E0..E5 + enc_ctrl)
// Run: make -C rtl test_enc
//  Part 1, every vector case: pixels in as 32-bit beats (TUSER on the first,
//    TLAST and TKEEP on the last), stream out; every byte, TKEEP, TLAST equal
//    <case>_enc.hex; BUSY -> DONE, err = 0, out_bytes, expanded; random throttle,
//    gaps and back-pressure. Frames run back to back (START from DONE).
//  Part 2, speed: with ce = 1 and no stalls a frame takes W*H + a few clocks.
//  Part 3, errors: missing TUSER (2), TLAST early and late (1), zero size (3);
//    ERROR ignores START; after an engine reset the next frame is exact again.
// ============================================================================
`timescale 1ns/1ps
module tb_quadpix_enc;
  import quadpix_pkg::*;
  localparam int MAXPX = 4096, MAXB = 8192;

  logic clk = 0, rst_n = 0, ce = 0, start = 0;
  always #5 clk = ~clk;
  step_e cfg_step = STEP_LOSSLESS; logic cfg_pred = 0; logic [15:0] cfg_w = 0, cfg_h = 0;
  logic s_valid = 0, s_ready, s_last = 0, s_user = 0; logic [31:0] s_data = 0; logic [3:0] s_keep = 0;
  logic m_valid, m_ready = 0, m_last; logic [31:0] m_data; logic [3:0] m_keep;
  logic busy, done, err, expanded; err_e err_code; logic [31:0] out_bytes, cycles;

  quadpix_enc dut (.clk, .rst_n, .ce, .start, .cfg_step, .cfg_pred, .cfg_width(cfg_w), .cfg_height(cfg_h),
    .s_valid, .s_ready, .s_data, .s_keep, .s_last, .s_user,
    .m_valid, .m_ready, .m_data, .m_keep, .m_last,
    .busy, .done, .err, .err_code, .expanded, .out_bytes, .cycles);

  logic [7:0] pix [MAXPX], enc [MAXB];
  int errors = 0, cases = 0;
  task automatic check(input bit ok, input string what);
    if (!ok) begin errors++; if (errors <= 25) $display("  FAIL %s", what); end
  endtask

  // one frame. mode: 0 normal, 1 no TUSER, 2 TLAST one beat early, 3 TLAST missing,
  // 4 expected to fail before any data (zero size)
  // random: throttle, gaps, back-pressure. Returns cycles from START to DONE/ERR.
  task automatic frame(input string name, input int w, input int h, input int s, input int p, input int nbytes,
                       input int mode, input bit random, output int clocks);
    int n = w * h, nbeats = (w * h + 3) / 4, sent = 0, nb = 0, t = 0;
    bit push = 0, take = 0, fin = 0;
    logic [31:0] d_s; logic [3:0] k_s; logic l_s;
    case (s) 1: cfg_step = STEP_LOSSLESS; 3: cfg_step = STEP_3; 4: cfg_step = STEP_4; default: cfg_step = STEP_RAW; endcase
    cfg_pred = p[0]; cfg_w = 16'(w); cfg_h = 16'(h);
    @(negedge clk) start = 1; @(negedge clk) start = 0;
    while (!fin && !err && t < 60 * n + 400) begin
      @(negedge clk); t++;
      if (push) sent++;
      if (take) begin
        for (int b = 0; b < 4; b++) if (k_s[b]) begin
          if (mode == 0) check(nb < nbytes && d_s[8*b +: 8] == enc[nb], $sformatf("%s byte %0d: %02x vs %02x", name, nb, d_s[8*b +: 8], enc[nb]));
          nb++;
        end
        if (l_s) fin = 1;
      end
      ce      = random ? ($urandom % 5 != 0) : 1'b1;
      s_valid = (sent < nbeats) && (random ? ($urandom % 4 != 0) : 1'b1);
      for (int b = 0; b < 4; b++) s_data[8*b +: 8] = (4 * sent + b < n) ? pix[4 * sent + b] : 8'h00;
      s_keep  = (sent == nbeats - 1) ? 4'((1 << (n - 4 * sent)) - 1) : 4'hF;
      s_user  = (sent == 0) && (mode != 1);
      s_last  = (mode == 2) ? (sent == nbeats - 2 || nbeats == 1) : (mode == 3) ? 1'b0 : (sent == nbeats - 1);
      m_ready = random ? ($urandom % 3 != 0) : 1'b1;
      #1;
      push = s_valid && s_ready; take = m_valid && m_ready;
      d_s = m_data; k_s = m_keep; l_s = m_last;
    end
    s_valid = 0; ce = 1; m_ready = 1;
    repeat (2) @(negedge clk);
    clocks = cycles;
    if (mode == 0) begin
      check(fin && nb == nbytes, $sformatf("%s: %0d of %0d bytes, TLAST %0d", name, nb, nbytes, fin));
      check(done && !busy && !err, $sformatf("%s: status busy %0d done %0d err %0d", name, busy, done, err));
      check(out_bytes == 32'(nbytes), $sformatf("%s: out_bytes %0d vs %0d", name, out_bytes, nbytes));
      check(expanded == (nbytes > n + 8), $sformatf("%s: expanded %0d", name, expanded));
    end
  endtask

  task automatic load(input string name, input int n, input int nbytes);
    $readmemh({"tb/vectors/", name, "_pix.hex"}, pix, 0, n - 1);
    $readmemh({"tb/vectors/", name, "_enc.hex"}, enc, 0, nbytes - 1);
  endtask

  task automatic engine_reset();
    @(negedge clk) rst_n = 0; ce = 0; repeat (2) @(negedge clk); rst_n = 1; @(negedge clk);
  endtask

  initial begin
    int fd, w, h, s, p, nb, nr, e0, clk_n;
    string name; reg [8*256-1:0] line;
    engine_reset();
    // ---------------- part 1: every case, back to back, random stalls
    fd = $fopen("tb/vectors/index.txt", "r");
    if (fd == 0) $fatal(1, "cannot open tb/vectors/index.txt (run from rtl/)");
    void'($fgets(line, fd));
    while ($fscanf(fd, "%s %d %d %d %d %d %d\n", name, w, h, s, p, nb, nr) == 7) begin
      e0 = errors; load(name, w * h, nb);
      frame(name, w, h, s, p, nb, 0, 1, clk_n);
      if (errors != e0) $display("  case %s: %0d errors", name, errors - e0);
      cases++;
    end
    $fclose(fd);

    // ---------------- part 2: speed of the largest vector, no stalls
    begin
      bit found; string n2; int w2, h2, s2, p2, nb2, nr2;
      found = 0;
      fd = $fopen("tb/vectors/index.txt", "r"); void'($fgets(line, fd));
      while (!found && $fscanf(fd, "%s %d %d %d %d %d %d\n", n2, w2, h2, s2, p2, nb2, nr2) == 7)
        if (n2 == "photo48x32_s3_p1") begin found = 1; name = n2; w = w2; h = h2; s = s2; p = p2; nb = nb2; end
      $fclose(fd);
    end
    load(name, w * h, nb);
    frame(name, w, h, s, p, nb, 0, 0, clk_n);
    check(clk_n <= w * h + 12, $sformatf("speed: %0d clocks for %0d pixels", clk_n, w * h));
    $display("  speed: %s, %0d pixels in %0d enabled clocks", name, w * h, clk_n);

    // ---------------- part 3: errors and recovery (case ex6x2_s1_p1: 6 x 2, 3 beats)
    load("ex6x2_s1_p1", 12, 15);
    frame("no TUSER", 6, 2, 1, 1, 15, 1, 0, clk_n);
    check(err && err_code == ERR_ENC_NO_SOF, $sformatf("missing TUSER: err %0d code %0d", err, err_code));
    @(negedge clk) start = 1; @(negedge clk) start = 0; repeat (3) @(negedge clk);
    check(err && !busy, "START in ERROR is ignored");
    engine_reset();
    frame("TLAST early", 6, 2, 1, 1, 15, 2, 0, clk_n);
    check(err && err_code == ERR_ENC_SIZE_MISMATCH, $sformatf("TLAST early: err %0d code %0d", err, err_code));
    engine_reset();
    frame("TLAST missing", 6, 2, 1, 1, 15, 3, 0, clk_n);
    check(err && err_code == ERR_ENC_SIZE_MISMATCH, $sformatf("TLAST missing: err %0d code %0d", err, err_code));
    engine_reset();
    frame("zero width", 0, 2, 1, 1, 15, 4, 0, clk_n);
    check(err && err_code == ERR_ENC_BAD_CONFIG, $sformatf("zero width: err %0d code %0d", err, err_code));
    engine_reset();
    e0 = errors;
    frame("ex6x2_s1_p1 after errors", 6, 2, 1, 1, 15, 0, 1, clk_n);
    check(errors == e0, "a good frame after the errors is exact");

    if (errors == 0) $display("PASS tb_quadpix_enc: %0d cases byte-exact back to back, 1 pixel/clock, error codes 1-3, recovery", cases);
    else             $display("FAIL tb_quadpix_enc: %0d errors", errors);
    $finish;
  end
  initial begin #50_000_000; $display("FAIL tb_quadpix_enc: timeout"); $finish; end
endmodule
