// ============================================================================
// tb_enc_pack.sv - E1 -> E2 -> E3 -> E4/E5 (enc_predq, enc_rle, enc_huff,
// enc_pack) against the golden streams, word by word
// Run: make -C rtl test_pack
// For every case in vectors/index.txt (sizes 1x1..600x2, raw/1/3/4, pred 0/1):
//  - the words, as kept bytes, equal <case>_enc.hex: header and payload
//  - TKEEP = 1111 on every word but the last; TLAST only on the last word
//  - out_bytes = stream length; expanded = (stream > W*H + 8); done pulses once
// Random ce (throttle) and random back-pressure; a word counts as written when
// out_valid && out_ready && ce, as in quadpix_enc (uarch R1).
// ============================================================================
`timescale 1ns/1ps
module tb_enc_pack;
  import quadpix_pkg::*;
  localparam int MAXPX = 4096, MAXB = 8192;

  logic clk = 0, rst_n = 0, ce = 0, start = 0;
  always #5 clk = ~clk;

  step_e step; logic pred; logic [15:0] width, height; logic [31:0] npix;
  wire raw = (step == STEP_RAW);
  logic       in_valid = 0, in_ready, in_first_col = 0, in_last = 0; logic [7:0] in_px = 0;
  logic       q_valid, q_ready, q_last; logic [7:0] q_sym, q_xhat;
  logic       r_valid, r_ready, r_last; logic [7:0] r_val; logic [8:0] r_len;
  logic       h_valid, h_ready, h_last; logic [3:0] h_lenV, h_lenC; logic [14:0] h_codeV, h_codeC;
  logic       w_valid, w_ready = 0, w_last, expanded, done; logic [31:0] w_data, out_bytes; logic [3:0] w_keep;

  enc_predq u_q (.clk, .rst_n, .ce, .step, .pred, .in_valid, .in_ready, .in_px, .in_first_col, .in_last,
                 .out_valid(q_valid), .out_ready(q_ready), .out_sym(q_sym), .out_xhat(q_xhat), .out_last(q_last));
  enc_rle   u_r (.clk, .rst_n, .ce, .raw, .in_valid(q_valid), .in_ready(q_ready), .in_sym(q_sym), .in_last(q_last),
                 .out_valid(r_valid), .out_ready(r_ready), .out_val(r_val), .out_len(r_len), .out_last(r_last));
  enc_huff  u_h (.clk, .rst_n, .ce, .pred, .raw, .in_valid(r_valid), .in_ready(r_ready), .in_val(r_val), .in_len(r_len),
                 .in_last(r_last), .out_valid(h_valid), .out_ready(h_ready), .out_lenV(h_lenV), .out_codeV(h_codeV),
                 .out_lenC(h_lenC), .out_codeC(h_codeC), .out_last(h_last));
  enc_pack  u_p (.clk, .rst_n, .ce, .start, .step_code(step), .pred, .width, .height, .npix,
                 .in_valid(h_valid), .in_ready(h_ready), .in_lenV(h_lenV), .in_codeV(h_codeV), .in_lenC(h_lenC),
                 .in_codeC(h_codeC), .in_last(h_last), .out_valid(w_valid), .out_ready(w_ready), .out_data(w_data),
                 .out_keep(w_keep), .out_last(w_last), .out_bytes, .expanded, .done);

  logic [7:0] pix [MAXPX], enc [MAXB];
  int errors = 0, cases = 0, dones = 0;
  logic [31:0] d_s; logic [3:0] k_s; logic l_s;
  always @(posedge clk) if (done) dones++;

  task automatic check(input bit ok, input string what);
    if (!ok) begin errors++; if (errors <= 20) $display("  FAIL %s", what); end
  endtask

  task automatic run_case(input string name, input int w, input int h, input int s, input int p, input int nbytes);
    int n = w * h, sent = 0, nb = 0, words = 0, guard = 0;
    bit push = 0, take = 0, fin = 0;
    $readmemh({"tb/vectors/", name, "_pix.hex"}, pix, 0, n - 1);
    $readmemh({"tb/vectors/", name, "_enc.hex"}, enc, 0, nbytes - 1);
    case (s) 1: step = STEP_LOSSLESS; 3: step = STEP_3; 4: step = STEP_4; default: step = STEP_RAW; endcase
    pred = p[0]; width = 16'(w); height = 16'(h); npix = 32'(n);
    ce = 0; in_valid = 0; w_ready = 0;                     // nothing may move before we watch
    rst_n = 0; repeat (2) @(negedge clk); rst_n = 1;
    @(negedge clk) start = 1; @(negedge clk) start = 0;
    dones = 0;
    while (!fin && guard < 60 * n + 400) begin
      @(negedge clk); guard++;
      if (push) sent++;
      if (take) begin
        for (int b = 0; b < 4; b++)
          if (k_s[b]) begin
            check(nb < nbytes && d_s[8*b +: 8] == enc[nb], $sformatf("%s byte %0d: %02x vs %02x", name, nb, d_s[8*b +: 8], enc[nb]));
            nb++;
          end
        check(l_s || k_s == 4'hF, $sformatf("%s word %0d: TKEEP %b before the last word", name, words, k_s));
        check(!l_s || nb == nbytes, $sformatf("%s: TLAST after %0d of %0d bytes", name, nb, nbytes));
        if (l_s) fin = 1;
        words++;
      end
      ce       = ($urandom % 5 != 0);
      in_valid = (sent < n) && ($urandom % 4 != 0);
      in_px = pix[sent]; in_first_col = (sent % w == 0); in_last = (sent == n - 1);
      w_ready  = ($urandom % 3 != 0);
      #1;
      push = in_valid && in_ready;
      take = w_valid && w_ready && ce;
      d_s = w_data; k_s = w_keep; l_s = w_last;
    end
    @(negedge clk);
    check(fin, $sformatf("%s: no TLAST word (%0d of %0d bytes)", name, nb, nbytes));
    check(out_bytes == 32'(nbytes), $sformatf("%s: out_bytes %0d, expected %0d", name, out_bytes, nbytes));
    check(expanded == (nbytes > n + 8), $sformatf("%s: expanded = %0d for %0d bytes and %0d pixels", name, expanded, nbytes, n));
    check(dones == 1, $sformatf("%s: done pulsed %0d times", name, dones));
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
      run_case(name, w, h, s, p, nb);
      if (errors != e0) $display("  case %s: %0d errors", name, errors - e0);
    end
    $fclose(fd);
    if (errors == 0) $display("PASS tb_enc_pack: %0d cases, every stream byte, TKEEP, TLAST, byte count and EXPANDED match the golden model", cases);
    else             $display("FAIL tb_enc_pack: %0d errors in %0d cases", errors, cases);
    $finish;
  end
endmodule
