// ============================================================================
// tb_top_enc.sv - encoding through quadpix_top as software and a DMA would do it
// Run: make -C rtl test_top_enc
// Per vector case: write ENC_MODE, ENC_SIZE, IRQ_EN; set CTRL.ENC_EN + ENC_START;
// stream the pixels into s_enc_axis and read m_enc_axis (random gaps and
// back-pressure); wait for irq; check STATUS = DONE, ENC_OUT_BYTES, ENC_EXPANDED,
// ENC_CYCLES and every stream byte; clear IRQ_STATUS. pclk, aclk and cclk all
// unrelated (three clock domains, spec §8.7.4): aclk period set by AHALF.
// ============================================================================
`timescale 1ns/1ps
module tb_top_enc;
  import quadpix_pkg::*;
  localparam int MAXPX = 4096, MAXB = 8192;
  parameter real AHALF = 3.7;               // aclk half period (ns): ~135 MHz
  logic pclk = 0, aclk = 0, cclk = 0, rstn = 0;
  always #6.5 pclk = ~pclk;                  // ~77 MHz
  always #(AHALF) aclk = ~aclk;              // AXI-Stream clock
  always #2.5 cclk = ~cclk;                  // core, 200 MHz
  logic [11:0] paddr = 0; logic psel = 0, penable = 0, pwrite = 0; logic [31:0] pwdata = 0, prdata;
  logic pready, pslverr, irq;
  logic s_valid = 0, s_ready, s_last = 0, s_user = 0; logic [31:0] s_data = 0; logic [3:0] s_keep = 0;
  logic m_valid, m_ready = 0, m_last; logic [31:0] m_data; logic [3:0] m_keep;

  quadpix_top dut (.pclk, .presetn(rstn), .aclk, .aresetn(rstn), .cclk, .test_en(1'b0),
    .paddr, .psel, .penable, .pwrite, .pwdata, .pstrb(4'hF), .pprot(3'b0), .prdata, .pready, .pslverr, .irq,
    .s_enc_axis_tdata(s_data), .s_enc_axis_tkeep(s_keep), .s_enc_axis_tvalid(s_valid), .s_enc_axis_tready(s_ready),
    .s_enc_axis_tlast(s_last), .s_enc_axis_tuser(s_user),
    .m_enc_axis_tdata(m_data), .m_enc_axis_tkeep(m_keep), .m_enc_axis_tvalid(m_valid), .m_enc_axis_tready(m_ready),
    .m_enc_axis_tlast(m_last),
    .s_dec_axis_tdata('0), .s_dec_axis_tkeep('0), .s_dec_axis_tvalid(1'b0), .s_dec_axis_tready(), .s_dec_axis_tlast(1'b0),
    .m_dec_axis_tdata(), .m_dec_axis_tkeep(), .m_dec_axis_tvalid(), .m_dec_axis_tready(1'b1),
    .m_dec_axis_tlast(), .m_dec_axis_tuser());

  task automatic apb(input bit wr, input [11:0] a, input [31:0] d, output [31:0] q);
    @(negedge pclk); psel = 1; penable = 0; pwrite = wr; paddr = a; pwdata = d;
    @(negedge pclk); penable = 1; #1 q = prdata;
    @(negedge pclk); psel = 0; penable = 0;
  endtask
  task automatic wr(input [11:0] a, input [31:0] d); logic [31:0] q; apb(1, a, d, q); endtask

  logic [7:0] pix [MAXPX], enc [MAXB];
  int errors = 0, cases = 0;
  task automatic check(input bit ok, input string what);
    if (!ok) begin errors++; if (errors <= 25) $display("  FAIL %s", what); end
  endtask

  task automatic run_case(input string name, input int w, input int h, input int s, input int p, input int nbytes);
    int n = w * h, nbeats = (n + 3) / 4, nb = 0;
    logic [31:0] q;
    bit got_last = 0;
    $readmemh({"tb/vectors/", name, "_pix.hex"}, pix, 0, n - 1);
    $readmemh({"tb/vectors/", name, "_enc.hex"}, enc, 0, nbytes - 1);
    wr(REG_ENC_MODE, {29'd0, p[0], (s == 1) ? 2'd0 : (s == 3) ? 2'd1 : (s == 4) ? 2'd2 : 2'd3});
    wr(REG_ENC_SIZE, {16'(h), 16'(w)});
    wr(REG_CTRL, 32'h5);                                   // ENC_EN + ENC_START
    fork
      begin : dma_in                                       // memory -> s_enc_axis
        // drive and sample on the falling edge: TREADY seen there is the value the
        // next rising edge uses, so the beat counts as taken exactly then
        for (int k = 0; k < nbeats; k++) begin
          bit taken;
          @(negedge aclk);
          while ($urandom % 4 == 0) begin s_valid = 0; @(negedge aclk); end
          s_valid = 1; s_user = (k == 0); s_last = (k == nbeats - 1);
          s_keep = (k == nbeats - 1) ? 4'((1 << (n - 4 * k)) - 1) : 4'hF;
          for (int b = 0; b < 4; b++) s_data[8*b +: 8] = (4 * k + b < n) ? pix[4 * k + b] : 8'h00;
          #1; taken = s_ready;
          while (!taken) begin @(negedge aclk); #1; taken = s_ready; end
        end
        @(negedge aclk) s_valid = 0;
      end
      begin : dma_out                                      // m_enc_axis -> memory
        while (!got_last) begin
          @(negedge aclk) m_ready = ($urandom % 3 != 0);
          #1;
          if (m_valid && m_ready) begin                      // taken at the next rising edge
            for (int b = 0; b < 4; b++) if (m_keep[b]) begin
              check(nb < nbytes && m_data[8*b +: 8] == enc[nb], $sformatf("%s byte %0d", name, nb)); nb++;
            end
            got_last = m_last;
          end
        end
        @(negedge aclk) m_ready = 0;
      end
      begin : software                                     // wait for the interrupt (or time out)
        int t;
        t = 0;
        while (!irq && t < 200 * n + 20000) begin #10; t += 10; end
      end
    join
    check(irq, $sformatf("%s: no interrupt", name));
    apb(0, REG_STATUS, 0, q);
    check(q[ST_ENC_DONE] && !q[ST_ENC_BUSY] && !q[ST_ENC_ERR], $sformatf("%s: STATUS %08h", name, q));
    check(q[ST_ENC_EXPANDED] == (nbytes > n + 8), $sformatf("%s: ENC_EXPANDED %0d", name, q[ST_ENC_EXPANDED]));
    apb(0, REG_ENC_OUT_BYTES, 0, q);  check(q == 32'(nbytes), $sformatf("%s: ENC_OUT_BYTES %0d vs %0d", name, q, nbytes));
    apb(0, REG_ENC_CYCLES, 0, q);     check(q >= n && q < 40 * n + 100, $sformatf("%s: ENC_CYCLES %0d", name, q));
    apb(0, REG_IRQ_STATUS, 0, q);     check(q == 32'h1, $sformatf("%s: IRQ_STATUS %08h", name, q));
    wr(REG_IRQ_STATUS, 32'h1F);
    check(nb == nbytes, $sformatf("%s: %0d of %0d stream bytes", name, nb, nbytes));
    cases++;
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
      e0 = errors; run_case(name, w, h, s, p, nb);
      if (errors != e0) $display("  case %s: %0d errors", name, errors - e0);
    end
    $fclose(fd);
    if (errors == 0) $display("PASS tb_top_enc (aclk %0.0f MHz, cclk 200 MHz): %0d images encoded through quadpix_top (APB, DMA streams, irq, registers), byte-exact", 500.0 / AHALF, cases);
    else             $display("FAIL tb_top_enc: %0d errors in %0d cases", errors, cases);
    $finish;
  end
endmodule
