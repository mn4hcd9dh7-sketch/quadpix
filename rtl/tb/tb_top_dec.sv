// ============================================================================
// tb_top_dec.sv - decoding through quadpix_top, and both engines at once
// Run: make -C rtl test_top_dec
//  Part A, per vector case: set CTRL.DEC_EN + DEC_START; a DMA streams
//    <case>_enc.hex into s_dec_axis and reads m_dec_axis (random gaps and
//    back-pressure); wait for irq; check every pixel, TUSER/TLAST, STATUS = DONE,
//    DEC_SIZE, DEC_MODE, DEC_CYCLES, IRQ_STATUS.
//  Part B, loopback with BOTH engines running together: pixels into s_enc_axis,
//    m_enc_axis wired straight into s_dec_axis, m_dec_axis compared with
//    <case>_dec.hex; both interrupts, ENC_OUT_BYTES.
// pclk, aclk and cclk unrelated (three clock domains, spec §8.7.4); the aclk
// period is the parameter AHALF, run slower and faster than the core.
// Drive/sample on the falling edge (see rtl/README.md).
// ============================================================================
`timescale 1ns/1ps
module tb_top_dec;
  import quadpix_pkg::*;
  localparam int MAXPX = 4096, MAXB = 8192;
  parameter real AHALF = 3.7;               // aclk half period (ns)
  logic pclk = 0, aclk = 0, cclk = 0, rstn = 0;
  always #6.5 pclk = ~pclk;
  always #(AHALF) aclk = ~aclk;              // AXI-Stream clock
  always #2.5 cclk = ~cclk;                  // core, 200 MHz
  logic [11:0] paddr = 0; logic psel = 0, penable = 0, pwrite = 0; logic [31:0] pwdata = 0, prdata;
  logic pready, pslverr, irq;
  // encoder side
  logic es_valid = 0, es_ready, es_last = 0, es_user = 0; logic [31:0] es_data = 0; logic [3:0] es_keep = 0;
  logic em_valid, em_last; logic [31:0] em_data; logic [3:0] em_keep;
  // decoder side: driven by the DMA model (part A) or by the encoder output (part B)
  logic loop = 0;
  logic ds_valid_a = 0, ds_last_a = 0; logic [31:0] ds_data_a = 0; logic [3:0] ds_keep_a = 0;
  wire  ds_valid = loop ? em_valid : ds_valid_a;
  wire  ds_last  = loop ? em_last  : ds_last_a;
  wire [31:0] ds_data = loop ? em_data : ds_data_a;
  wire [3:0]  ds_keep = loop ? em_keep : ds_keep_a;
  wire  ds_ready;
  logic dm_valid, dm_ready = 0, dm_last, dm_user; logic [31:0] dm_data; logic [3:0] dm_keep;

  quadpix_top dut (.pclk, .presetn(rstn), .aclk, .aresetn(rstn), .cclk, .test_en(1'b0),
    .paddr, .psel, .penable, .pwrite, .pwdata, .pstrb(4'hF), .pprot(3'b0), .prdata, .pready, .pslverr, .irq,
    .s_enc_axis_tdata(es_data), .s_enc_axis_tkeep(es_keep), .s_enc_axis_tvalid(es_valid), .s_enc_axis_tready(es_ready),
    .s_enc_axis_tlast(es_last), .s_enc_axis_tuser(es_user),
    .m_enc_axis_tdata(em_data), .m_enc_axis_tkeep(em_keep), .m_enc_axis_tvalid(em_valid), .m_enc_axis_tready(loop ? ds_ready : 1'b0),
    .m_enc_axis_tlast(em_last),
    .s_dec_axis_tdata(ds_data), .s_dec_axis_tkeep(ds_keep), .s_dec_axis_tvalid(ds_valid), .s_dec_axis_tready(ds_ready), .s_dec_axis_tlast(ds_last),
    .m_dec_axis_tdata(dm_data), .m_dec_axis_tkeep(dm_keep), .m_dec_axis_tvalid(dm_valid), .m_dec_axis_tready(dm_ready),
    .m_dec_axis_tlast(dm_last), .m_dec_axis_tuser(dm_user));

  task automatic apb(input bit wr, input [11:0] a, input [31:0] d, output [31:0] q);
    @(negedge pclk); psel = 1; penable = 0; pwrite = wr; paddr = a; pwdata = d;
    @(negedge pclk); penable = 1; #1 q = prdata;
    @(negedge pclk); psel = 0; penable = 0;
  endtask
  task automatic wr(input [11:0] a, input [31:0] d); logic [31:0] q; apb(1, a, d, q); endtask

  logic [7:0] pix [MAXPX], dec [MAXPX], enc [MAXB];
  int errors = 0, cases = 0;
  task automatic check(input bit ok, input string what);
    if (!ok) begin errors++; if (errors <= 25) $display("  FAIL %s", what); end
  endtask

  // DMA: memory (pix or enc) -> a slave port, one word per transfer
  task automatic send(input bit to_enc, input int nbytes, input int user);
    int nw = (nbytes + 3) / 4;
    for (int k = 0; k < nw; k++) begin
      bit taken; logic [31:0] d; logic [3:0] kp;
      @(negedge aclk);
      while ($urandom % 4 == 0) begin if (to_enc) es_valid = 0; else ds_valid_a = 0; @(negedge aclk); end
      kp = (k == nw - 1) ? 4'((1 << (nbytes - 4 * k)) - 1) : 4'hF;
      for (int b = 0; b < 4; b++) d[8*b +: 8] = (4 * k + b < nbytes) ? (to_enc ? pix[4 * k + b] : enc[4 * k + b]) : 8'h00;
      if (to_enc) begin es_valid = 1; es_data = d; es_keep = kp; es_last = (k == nw - 1); es_user = user && (k == 0); end
      else        begin ds_valid_a = 1; ds_data_a = d; ds_keep_a = kp; ds_last_a = (k == nw - 1); end
      #1; taken = to_enc ? es_ready : ds_ready;
      while (!taken) begin @(negedge aclk); #1; taken = to_enc ? es_ready : ds_ready; end
    end
    @(negedge aclk) begin es_valid = 0; ds_valid_a = 0; end
  endtask

  // DMA: m_dec_axis -> memory, compared with dec[]
  task automatic receive(input string name, input int npx);
    int got = 0, beats = 0; bit fin = 0;
    while (!fin) begin
      @(negedge aclk) dm_ready = ($urandom % 3 != 0);
      #1;
      if (dm_valid && dm_ready) begin
        check(dm_user == (beats == 0), $sformatf("%s beat %0d: TUSER %0d", name, beats, dm_user));
        for (int b = 0; b < 4; b++) if (dm_keep[b]) begin
          check(got < npx && dm_data[8*b +: 8] == dec[got], $sformatf("%s pixel %0d", name, got)); got++;
        end
        beats++; fin = dm_last;
      end
    end
    @(negedge aclk) dm_ready = 0;
    check(got == npx, $sformatf("%s: %0d of %0d pixels", name, got, npx));
  endtask

  task automatic wait_irq(input int limit_ns);
    int t; t = 0;
    while (!irq && t < limit_ns) begin #10; t += 10; end
  endtask

  task automatic part_a(input string name, input int w, input int h, input int nbytes);
    logic [31:0] q; int n = w * h;
    wr(REG_CTRL, 32'h0A);                                    // DEC_EN + DEC_START
    fork send(0, nbytes, 0); receive(name, n); join
    wait_irq(200 * n + 20000);
    check(irq, $sformatf("%s: no interrupt", name));
    apb(0, REG_STATUS, 0, q);     check(q[ST_DEC_DONE] && !q[ST_DEC_BUSY] && !q[ST_DEC_ERR], $sformatf("%s: STATUS %08h", name, q));
    apb(0, REG_DEC_SIZE, 0, q);   check(q == {16'(h), 16'(w)}, $sformatf("%s: DEC_SIZE %08h", name, q));
    apb(0, REG_DEC_MODE, 0, q);   check(q == {24'd0, enc[7]}, $sformatf("%s: DEC_MODE %08h", name, q));
    apb(0, REG_DEC_CYCLES, 0, q); check(q >= n && q < 60 * n + 200, $sformatf("%s: DEC_CYCLES %0d", name, q));
    apb(0, REG_IRQ_STATUS, 0, q); check(q == 32'h4, $sformatf("%s: IRQ_STATUS %08h", name, q));
    wr(REG_IRQ_STATUS, 32'h1F);
  endtask

  task automatic part_b(input string name, input int w, input int h, input int s, input int p, input int nbytes);
    logic [31:0] q; int n = w * h;
    wr(REG_ENC_MODE, {29'd0, p[0], (s == 1) ? 2'd0 : (s == 3) ? 2'd1 : (s == 4) ? 2'd2 : 2'd3});
    wr(REG_ENC_SIZE, {16'(h), 16'(w)});
    wr(REG_CTRL, 32'h0F);                                    // both engines on, both STARTs
    fork send(1, n, 1); receive({name, " loopback"}, n); join
    wait_irq(200 * n + 20000);
    repeat (40) @(negedge pclk);                             // let both events arrive
    apb(0, REG_IRQ_STATUS, 0, q); check(q == 32'h5, $sformatf("%s loopback: IRQ_STATUS %08h (want ENC_DONE + DEC_DONE)", name, q));
    apb(0, REG_ENC_OUT_BYTES, 0, q); check(q == 32'(nbytes), $sformatf("%s loopback: ENC_OUT_BYTES %0d vs %0d", name, q, nbytes));
    wr(REG_IRQ_STATUS, 32'h1F);
  endtask

  initial begin
    int fd, w, h, s, p, nb, nr, e0;
    string name; reg [8*256-1:0] line;
    repeat (4) @(negedge pclk); rstn = 1; repeat (6) @(negedge pclk);
    wr(REG_IRQ_EN, 32'h1F);
    fd = $fopen("tb/vectors/index.txt", "r");
    if (fd == 0) $fatal(1, "cannot open tb/vectors/index.txt (run from rtl/)");
    void'($fgets(line, fd));
    while ($fscanf(fd, "%s %d %d %d %d %d %d\n", name, w, h, s, p, nb, nr) == 7) begin
      e0 = errors;
      $readmemh({"tb/vectors/", name, "_pix.hex"}, pix, 0, w * h - 1);
      $readmemh({"tb/vectors/", name, "_dec.hex"}, dec, 0, w * h - 1);
      $readmemh({"tb/vectors/", name, "_enc.hex"}, enc, 0, nb - 1);
      loop = 0; part_a(name, w, h, nb);
      loop = 1; part_b(name, w, h, s, p, nb); loop = 0;
      if (errors != e0) $display("  case %s: %0d errors", name, errors - e0);
      cases++;
    end
    $fclose(fd);
    if (errors == 0) $display("PASS tb_top_dec (aclk %0.0f MHz, cclk 200 MHz): %0d streams decoded through quadpix_top, and %0d encode->decode loopbacks with both engines running together, exact", 500.0 / AHALF, cases, cases);
    else             $display("FAIL tb_top_dec (aclk %0.0f MHz): %0d errors in %0d cases", 500.0 / AHALF, errors, cases);
    $finish;
  end
  initial begin #400_000_000; $display("FAIL tb_top_dec (aclk %0.0f MHz): timeout", 500.0 / AHALF); $finish; end
endmodule
