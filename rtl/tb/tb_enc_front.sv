// ============================================================================
// tb_enc_front.sv - E1 -> E2 -> E3 (enc_predq, enc_rle, enc_huff) against the
// golden model's test vectors (rtl/tb/vectors, from matlab/tests/export_test_vectors.m)
// Run: make -C rtl test_front
// For every case in vectors/index.txt (all sizes, modes raw/1/3/4, pred 0/1):
//  1. reconstructed pixels x^ == <case>_dec.hex           (closed-loop arithmetic)
//  2. bits of all (codeV, codeC) packed MSB-first == payload of <case>_enc.hex
//     (bytes 8..end)                                      (RLE + ROM contents)
//  3. number of pairs == runs in index.txt (non-raw)
//  4. the 8-byte header in <case>_enc.hex is what the packer must write
// Random ce (throttle) and random back-pressure at the output.
// Drive/sample convention: everything on the FALLING edge (see tb_stream_fifo).
// ============================================================================
`timescale 1ns/1ps
module tb_enc_front;
  import quadpix_pkg::*;

  localparam int MAXPX = 4096, MAXB = 8192;

  logic clk = 0, rst_n = 0, ce = 0;
  always #5 clk = ~clk;

  step_e step; logic pred;
  logic       in_valid = 0, in_ready, in_first_col = 0, in_last = 0;
  logic [7:0] in_px = 0;
  logic       q_valid, q_ready, q_last; logic [7:0] q_sym, q_xhat;
  logic       r_valid, r_ready, r_last; logic [7:0] r_val; logic [8:0] r_len;
  logic       h_valid, h_ready = 0, h_last;
  logic [3:0] h_lenV, h_lenC; logic [14:0] h_codeV, h_codeC;
  wire raw = (step == STEP_RAW);

  enc_predq u_q (.clk, .rst_n, .ce, .step, .pred, .in_valid, .in_ready, .in_px, .in_first_col, .in_last,
                 .out_valid(q_valid), .out_ready(q_ready), .out_sym(q_sym), .out_xhat(q_xhat), .out_last(q_last));
  enc_rle   u_r (.clk, .rst_n, .ce, .raw, .in_valid(q_valid), .in_ready(q_ready), .in_sym(q_sym), .in_last(q_last),
                 .out_valid(r_valid), .out_ready(r_ready), .out_val(r_val), .out_len(r_len), .out_last(r_last));
  enc_huff  u_h (.clk, .rst_n, .ce, .pred, .raw, .in_valid(r_valid), .in_ready(r_ready), .in_val(r_val), .in_len(r_len),
                 .in_last(r_last), .out_valid(h_valid), .out_ready(h_ready), .out_lenV(h_lenV), .out_codeV(h_codeV),
                 .out_lenC(h_lenC), .out_codeC(h_codeC), .out_last(h_last));

  logic [7:0] pix [MAXPX], dec [MAXPX], enc [MAXB], got [MAXB];
  int errors = 0, cases = 0;

  // sampled copies (taken after #1 at the falling edge). Declared before
  // run_case uses them: IEEE 1800 requires declaration before use.
  logic [7:0] q_xhat_s; logic [3:0] h_lenV_s, h_lenC_s; logic [14:0] h_codeV_s, h_codeC_s; logic h_last_s;

  function automatic step_e to_step(input int s);
    case (s) 1: return STEP_LOSSLESS; 3: return STEP_3; 4: return STEP_4; default: return STEP_RAW; endcase
  endfunction

  task automatic check(input bit ok, input string what);
    if (!ok) begin errors++; if (errors <= 20) $display("  FAIL %s", what); end
  endtask

  task automatic run_case(input string name, input int w, input int h, input int s, input int p,
                          input int nbytes, input int nruns);
    int n = w * h, sent = 0, xi = 0, pairs = 0, bitpos = 0;
    bit push = 0, xtake = 0, htake = 0, done = 0;
    logic [7:0] hdr [8];
    $readmemh({"tb/vectors/", name, "_pix.hex"}, pix, 0, n - 1);
    $readmemh({"tb/vectors/", name, "_dec.hex"}, dec, 0, n - 1);
    $readmemh({"tb/vectors/", name, "_enc.hex"}, enc, 0, nbytes - 1);
    for (int i = 0; i < MAXB; i++) got[i] = 8'h00;
    step = to_step(s); pred = p[0];

    // 4. header format (reference for enc_pack)
    hdr[0] = 8'h51; hdr[1] = 8'h50; hdr[2] = 8'd2;
    hdr[3] = 8'(w >> 8); hdr[4] = 8'(w); hdr[5] = 8'(h >> 8); hdr[6] = 8'(h);
    hdr[7] = 8'(((s == 1) ? 0 : (s == 3) ? 1 : (s == 4) ? 2 : 3) + 4 * p);
    for (int i = 0; i < 8; i++) check(enc[i] == hdr[i], $sformatf("%s header byte %0d", name, i));

    rst_n = 0; repeat (2) @(negedge clk); rst_n = 1;
    while (!done) begin
      @(negedge clk);
      // transfers decided at the previous falling edge happened at the rising edge
      if (push)  sent++;
      if (xtake) begin
        check(q_xhat_s == dec[xi], $sformatf("%s x^ pixel %0d: %0d vs %0d", name, xi, q_xhat_s, dec[xi]));
        xi++;
      end
      if (htake) begin
        for (int b = h_lenV_s - 1; b >= 0; b--) begin got[bitpos >> 3][7 - (bitpos & 7)] = h_codeV_s[b]; bitpos++; end
        for (int b = h_lenC_s - 1; b >= 0; b--) begin got[bitpos >> 3][7 - (bitpos & 7)] = h_codeC_s[b]; bitpos++; end
        pairs++;
        if (h_last_s) done = 1;
      end
      // new random stimulus
      ce           = ($urandom % 5 != 0);
      in_valid     = (sent < n) && ($urandom % 4 != 0);
      in_px        = pix[sent];
      in_first_col = (sent % w == 0);
      in_last      = (sent == n - 1);
      h_ready      = ($urandom % 3 != 0);
      #1;
      push  = in_valid && in_ready;
      xtake = q_valid && q_ready;            // E1 -> E2 transfer: x^ of that pixel
      htake = h_valid && h_ready && ce;      // E3 output taken (consumer is throttled too)
      q_xhat_s = q_xhat; h_lenV_s = h_lenV; h_lenC_s = h_lenC;
      h_codeV_s = h_codeV; h_codeC_s = h_codeC; h_last_s = h_last;
      if (pairs > 2 * n + 4) begin check(0, $sformatf("%s: no last pair", name)); done = 1; end
    end
    // 1-3: totals and payload bytes
    check(xi == n, $sformatf("%s: %0d of %0d pixels reconstructed", name, xi, n));
    if (s != 0) check(pairs == nruns, $sformatf("%s: %0d pairs, expected %0d runs", name, pairs, nruns));
    check(8 + (bitpos + 7) / 8 == nbytes, $sformatf("%s: payload %0d bytes, expected %0d", name, (bitpos + 7) / 8, nbytes - 8));
    for (int i = 0; i < nbytes - 8; i++)
      check(got[i] == enc[8 + i], $sformatf("%s payload byte %0d: %02x vs %02x", name, i, got[i], enc[8 + i]));
    cases++;
  endtask

  initial begin
    int fd, w, h, s, p, nb, nr, e0;
    string name;
    reg [8*256-1:0] line;
    fd = $fopen("tb/vectors/index.txt", "r");
    if (fd == 0) $fatal(1, "cannot open tb/vectors/index.txt (run from rtl/)");
    void'($fgets(line, fd));                         // header comment
    while ($fscanf(fd, "%s %d %d %d %d %d %d\n", name, w, h, s, p, nb, nr) == 7) begin
      e0 = errors;
      run_case(name, w, h, s, p, nb, nr);
      if (errors != e0) $display("  case %s: %0d errors", name, errors - e0);
    end
    $fclose(fd);
    if (errors == 0) $display("PASS tb_enc_front: %0d cases, pixels, run counts and payload bytes match the golden model", cases);
    else             $display("FAIL tb_enc_front: %0d errors in %0d cases", errors, cases);
    $finish;
  end
endmodule
