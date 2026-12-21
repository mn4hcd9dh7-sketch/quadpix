// ============================================================================
// tb_ctrl.sv - control path of quadpix_top: START/SRST rules, interrupts,
//              FIFO reset, throttle at the FIFO, on/off (uarch_spec §6.1 R1-R4, R7, R8)
// Run: make -C rtl test_ctrl   (3 builds: fast pclk + sync FIFOs, slow pclk +
//      async FIFOs with a separate core clock, gated clocks)
// Clocks: aclk drives the stream ports, cclk the core. ASYNC = 0: cclk is
// aclk (both flipped in one process, so their edges coincide). ASYNC = 1:
// cclk is its own clock (CHALF), unrelated to aclk (spec §8.7.4). Core-side
// probes (engine model, ei_*, ce, pk_valid) run on cclk, stream pins on aclk.
// enc_ctrl is not written yet, so a small model stands in for it: it watches
// the START that reaches the encoder and drives busy / done / err (forced onto
// the nets between quadpix_enc and quadpix_cdc). Everything else is real RTL.
// `define OLD: names of commit 5186a13, to show the old RTL fails these checks.
// ============================================================================
`timescale 1ns/1ps
module tb_ctrl;
  import quadpix_pkg::*;
  parameter real PHALF = 7.0;          // pclk half period (ns); aclk = 200 MHz
  parameter bit  ASYNC = 0;
  parameter real CHALF = 3.1;          // cclk half period when ASYNC = 1 (~161 MHz)

  logic pclk = 0, aclk = 0, cclk = 0, rstn = 0;
  always #(PHALF) pclk = ~pclk;
  always #2.5 begin aclk = ~aclk; if (!ASYNC) cclk = aclk; end
  initial if (ASYNC) forever #(CHALF) cclk = ~cclk;

  logic [11:0] paddr = 0; logic psel = 0, penable = 0, pwrite = 0;
  logic [31:0] pwdata = 0, prdata; logic [3:0] pstrb = 4'hF; logic pready, pslverr, irq;
  logic [31:0] s_data = 0; logic s_valid = 0, s_ready, s_user = 0, s_last = 0;
  logic m_ready = 0, m_valid;
  int errors = 0;

`ifdef OLD
  quadpix_top dut (
`else
  quadpix_top #(.ASYNC(ASYNC)) dut (
`endif
    .pclk, .presetn(rstn), .aclk, .aresetn(rstn), .cclk, .test_en(1'b0),
    .paddr, .psel, .penable, .pwrite, .pwdata, .pstrb, .pprot(3'b0), .prdata, .pready, .pslverr, .irq,
    .s_enc_axis_tdata(s_data), .s_enc_axis_tkeep(4'hF), .s_enc_axis_tvalid(s_valid), .s_enc_axis_tready(s_ready),
    .s_enc_axis_tlast(s_last), .s_enc_axis_tuser(s_user),
    .m_enc_axis_tdata(), .m_enc_axis_tkeep(), .m_enc_axis_tvalid(m_valid), .m_enc_axis_tready(m_ready), .m_enc_axis_tlast(),
    .s_dec_axis_tdata('0), .s_dec_axis_tkeep('0), .s_dec_axis_tvalid(1'b0), .s_dec_axis_tready(), .s_dec_axis_tlast(1'b0),
    .m_dec_axis_tdata(), .m_dec_axis_tkeep(), .m_dec_axis_tvalid(), .m_dec_axis_tready(1'b1),
    .m_dec_axis_tlast(), .m_dec_axis_tuser());

`ifdef OLD
  wire eng_start = dut.c_enc_start;
  wire eng_rst_n = dut.enc_rst_n;
`else
  wire eng_start = dut.enc_start;
  wire eng_rst_n = dut.enc_rst_n;
`endif

  // ---------------- stand-in for enc_ctrl ----------------
  logic m_busy = 0, m_done = 0, m_err = 0, want_err = 0; int frame_len = 20, starts = 0;
  initial begin
    force dut.c_enc_busy = m_busy; force dut.c_enc_done = m_done; force dut.c_enc_err = m_err;
  end
  always @(posedge cclk or negedge eng_rst_n)
    if (!eng_rst_n) begin m_busy <= 0; m_done <= 0; m_err <= 0; end
    else if (eng_start && !m_busy && !m_err) begin
      starts <= starts + 1; m_busy <= 1; m_done <= 0;
      fork begin
        repeat (frame_len) @(posedge cclk);
        if (m_busy) begin m_busy <= 0; if (want_err) m_err <= 1; else m_done <= 1; end
      end join_none
    end

  // ---------------- APB ----------------
  task automatic apb(input bit wr, input [11:0] a, input [31:0] d, output [31:0] q);
    @(negedge pclk); psel = 1; penable = 0; pwrite = wr; paddr = a; pwdata = d;
    @(negedge pclk); penable = 1; #1 q = prdata;
    @(negedge pclk); psel = 0; penable = 0;
  endtask
  task automatic wr(input [11:0] a, input [31:0] d); logic [31:0] q; apb(1, a, d, q); endtask
  task automatic rd(input [11:0] a, output [31:0] q); apb(0, a, 0, q); endtask
  task automatic check(input bit ok, input string what);
    if (!ok) begin errors++; $display("  FAIL %s", what); end
  endtask
  task automatic wait_status(input [31:0] mask, input [31:0] val, input int tries, output bit ok);
    logic [31:0] q; int n = 0; ok = 0;
    while (!ok && n < tries) begin rd(REG_STATUS, q); ok = ((q & mask) == val); n++; end
  endtask

  // ---------------- core-side view of the encoder FIFOs ----------------
  logic [31:0] got [$];
  task automatic drain_in(input int cycles);             // let the "engine" take beats
    force dut.ei_ready = 1'b1;
    repeat (cycles) @(posedge cclk) if (dut.ei_valid) got.push_back(dut.ei_data);
    release dut.ei_ready;
  endtask

  initial begin
    logic [31:0] q; bit ok; int c0, pushes, ces;
    repeat (4) @(negedge pclk); rstn = 1; repeat (6) @(negedge pclk);
    wr(REG_IRQ_EN, 32'h1F);

    // T1 (R4) START while the encoder is off: rejected and flagged, nothing locked
    c0 = starts;
    wr(REG_CTRL, 32'h4); repeat (40) @(negedge aclk);
    rd(REG_STATUS, q);
    check(q[ST_CFG_IGNORED] && !q[ST_ENC_BUSY], "T1 START with EN=0 is flagged, not busy");
    wr(REG_ENC_MODE, 32'h2); rd(REG_ENC_MODE, q);
    check(q == 32'h2, "T1 MODE can still be written after a START with EN=0");
    check(starts == c0, "T1 the engine received no START");
    wr(REG_IRQ_STATUS, 32'h1F);

    // T2 normal frame: EN and START in one write, BUSY at once, MODE locked, DONE + irq
    frame_len = 60; c0 = starts;
    wr(REG_CTRL, 32'h5); rd(REG_STATUS, q);
    check(q[ST_ENC_BUSY] && !q[ST_ENC_DONE], "T2 STATUS.BUSY right after START");
    wr(REG_ENC_MODE, 32'h1); rd(REG_ENC_MODE, q);
    check(q == 32'h2, "T2 MODE write while busy ignored");
    wait_status(32'h3, 32'h2, 200, ok); check(ok, "T2 DONE after the frame");
    check(irq === 1'b1, "T2 irq raised at DONE");
    check(starts == c0 + 1, "T2 exactly one START reached the engine");
    wr(REG_IRQ_STATUS, 32'h1F);
    repeat (3) @(negedge pclk); check(irq === 1'b0, "T2 irq cleared by W1C");

    // T3 (R7) five tiny frames (3 core clocks): each one gives an interrupt and ends BUSY
    frame_len = 3;
    for (int i = 0; i < 5; i++) begin
      c0 = starts;
      wr(REG_CTRL, 32'h5);
      wait_status(32'h3, 32'h2, 100, ok);
      check(ok, $sformatf("T3 tiny frame %0d: STATUS ends in DONE", i));
      rd(REG_IRQ_STATUS, q); check(q[IRQ_ENC_DONE], $sformatf("T3 tiny frame %0d: IRQ_STATUS.ENC_DONE set", i));
      wr(REG_IRQ_STATUS, 32'h1F);
      check(starts == c0 + 1, $sformatf("T3 tiny frame %0d: one START", i));
    end

    // T4 START while busy: rejected and flagged; the engine starts only once
    frame_len = 200; c0 = starts;
    wr(REG_CTRL, 32'h5); wr(REG_CTRL, 32'h5); rd(REG_STATUS, q);
    check(q[ST_CFG_IGNORED], "T4 second START while busy is flagged");
    wait_status(32'h3, 32'h2, 400, ok); check(starts == c0 + 1, "T4 only one START reached the engine");
    wr(REG_IRQ_STATUS, 32'h1F);

    // T5 ERROR: START rejected; SRST, wait for ERR = 0, then START works
    frame_len = 10; want_err = 1;
    wr(REG_CTRL, 32'h5); wait_status(32'h4, 32'h4, 100, ok); check(ok, "T5 engine reports ERR");
    want_err = 0; c0 = starts;
    wr(REG_CTRL, 32'h5); rd(REG_STATUS, q);
    check(q[ST_ENC_ERR] && starts == c0, "T5 START while in ERROR rejected");
    wr(REG_CTRL, 32'h11); wait_status(32'h5, 32'h0, 100, ok); check(ok, "T5 SRST clears ERR");
    wr(REG_CTRL, 32'h5); wait_status(32'h3, 32'h2, 200, ok);
    check(ok && starts == c0 + 1, "T5 START after SRST runs one frame");
    wr(REG_IRQ_STATUS, 32'h1F);

    // T6 START written right after SRST (engine idle): delivered once, after the reset
    c0 = starts;
    wr(REG_CTRL, 32'h11); wr(REG_CTRL, 32'h5);
    wait_status(32'h3, 32'h2, 200, ok);
    check(ok && starts == c0 + 1, "T6 START right after SRST is not lost");
    wr(REG_IRQ_STATUS, 32'h1F);

    // T7 (R2, R3) SRST empties the input FIFO; new beats come out alone, in order
    for (int i = 1; i <= 5; i++) begin @(negedge aclk); s_valid = 1; s_data = 32'hA0 + i; end
    @(negedge aclk) s_valid = 0; repeat (20) @(negedge aclk);
    wr(REG_CTRL, 32'h11); repeat (20) @(negedge aclk);
    for (int i = 1; i <= 3; i++) begin @(negedge aclk); s_valid = 1; s_data = 32'hB0 + i; while (!s_ready) @(negedge aclk); end
    @(negedge aclk) s_valid = 0; repeat (20) @(negedge aclk);
    got.delete(); drain_in(40);
    check(got.size() == 3 && got[0] == 32'hB1 && got[2] == 32'hB3,
          $sformatf("T7 after SRST the FIFO holds only the 3 new beats (got %0d, first %0h)", got.size(), got.size() ? got[0] : 0));

    // T8 (R1) throttle 1 of 3: 30 clocks of a valid output word = 10 FIFO writes
    wr(REG_CTRL, 32'h11); repeat (20) @(negedge aclk);
    wr(REG_CLK_DIV, 32'h2); repeat (10) @(negedge aclk);
    // Force, sample and release on the FALLING edge only (file convention):
    // ce read at a falling edge is the value the FIFO uses at the next rising
    // edge. Releasing on a rising edge raced the FIFO's own sample of the same
    // edge (one word fewer under Xcelium, by luck not under Icarus).
    ces = 0; @(negedge cclk);
`ifdef OLD
    force dut.eo_valid = 1'b1;
`else
    force dut.u_enc.pk_valid = 1'b1;
`endif
    repeat (30) begin if (dut.enc_ce) ces++; @(negedge cclk); end
`ifdef OLD
    release dut.eo_valid;
`else
    release dut.u_enc.pk_valid;
`endif
    pushes = 0; m_ready = 1;
    repeat (100) @(posedge aclk) if (m_valid) pushes++;
    m_ready = 0;
    check(pushes == ces, $sformatf("T8 throttled writes: %0d words for %0d enabled clocks", pushes, ces));
    wr(REG_CLK_DIV, 32'h0);

    // T9 (R8) words already in the output FIFO still leave after the engine is switched off
    // 6 rising edges with a valid word, forced and released on falling edges (see T8)
    @(negedge cclk);
`ifdef OLD
    force dut.eo_valid = 1'b1; repeat (6) @(negedge cclk); release dut.eo_valid;
`else
    force dut.u_enc.pk_valid = 1'b1; repeat (6) @(negedge cclk); release dut.u_enc.pk_valid;
`endif
    wr(REG_CTRL, 32'h0); repeat (10) @(negedge aclk);
    pushes = 0; m_ready = 1;
    repeat (60) @(posedge aclk) if (m_valid) pushes++;
    check(pushes == 6, $sformatf("T9 output FIFO drains with the engine off: %0d of 6 words", pushes));

    if (errors == 0) $display("PASS tb_ctrl (pclk %0.0f MHz, ASYNC=%0d, cclk %0.0f MHz): START/SRST rules, interrupts, FIFO reset, throttle, on/off", 500.0 / PHALF, ASYNC, ASYNC ? 500.0 / CHALF : 200.0);
    else             $display("FAIL tb_ctrl (pclk %0.0f MHz, ASYNC=%0d): %0d errors", 500.0 / PHALF, ASYNC, errors);
    $finish;
  end
  initial begin #3_000_000; $display("FAIL tb_ctrl: timeout"); $finish; end
endmodule
